"""上传发行主体识别：只接受明确标识，缺失或冲突交给待确认流程。

不根据文件名、PDF 作者或正文提到的公司猜主体；报告币种和合并口径仍由
事实抽取器逐项裁决。本模块不访问数据库、外部服务或模型。
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Literal, cast

from app.ingest.esef import ifrs_namespace, looks_like_esef
from app.ingest.models import ParseResult, SourceKind
from app.ingest.parser import _decode_html

IDENTITY_VERSION = "upload-issuer-v2"
IdentityNamespace = Literal["sec-cik", "cn-sse", "cn-szse", "cn-bse", "lei"]


@dataclass(frozen=True)
class IssuerIdentity:
    namespace: IdentityNamespace
    value: str
    name: str | None


@dataclass(frozen=True)
class IssuerEvidence:
    kind: str
    value: str
    page: int | None = None


@dataclass(frozen=True)
class IssuerResolution:
    identity: IssuerIdentity | None
    reason: str
    evidence: tuple[IssuerEvidence, ...]
    version: str = IDENTITY_VERSION


def canonical_cik(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"[0-9]{1,10}", value) or int(value) == 0:
        raise ValueError("CIK 必须是非零的一至十位十进制标识")
    return str(int(value))


def canonical_lei(value: str) -> str:
    value = value.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{18}[0-9]{2}", value):
        raise ValueError("LEI 必须是二十位 ASCII 标识")
    digits = "".join(str(ord(c) - 55) if c.isalpha() else c for c in value)
    if int(digits) % 97 != 1:
        raise ValueError("LEI 校验码无效")
    return value


def _name_key(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


class IssuerCatalog:
    """固定摘要的本地 SEC 名录；正式名称和证券标识都匹配才返回唯一 CIK。

    名录没有交易所字段，因此不声称独立验证 PDF 的交易所声明。
    """

    def __init__(self, raw: bytes, expected_sha256: str) -> None:
        self.sha256 = hashlib.sha256(raw).hexdigest()
        if self.sha256 != expected_sha256:
            raise ValueError("主体名录摘要不匹配")
        self.entries: dict[str, list[tuple[str, str, str]]] = {}
        payload = json.loads(raw)
        for row in payload.values():
            cik = canonical_cik(str(row["cik_str"]))
            name, ticker = row["title"], row["ticker"]
            if not isinstance(name, str) or not isinstance(ticker, str) or not name or not ticker:
                raise ValueError("主体名录字段无效")
            self.entries.setdefault(_name_key(name), []).append((cik, name, ticker))

    def match(self, name: str, securities: str) -> IssuerIdentity | None:
        rows = [
            row
            for row in self.entries.get(_name_key(name), [])
            if re.search(rf"(?<![A-Za-z0-9]){re.escape(row[2])}(?![A-Za-z0-9])", securities, re.I)
        ]
        ciks = {row[0] for row in rows}
        if len(ciks) > 1:
            raise ValueError("主体名录命中多个 CIK")
        return IssuerIdentity("sec-cik", rows[0][0], name) if rows else None


def _catalog_cover(
    text: str, catalog: IssuerCatalog | None
) -> tuple[str, IssuerIdentity | None] | None:
    if not re.search(r"FORM\s+10[-‐‑–]K\b", text, re.I):
        return None
    name = re.search(
        r"([^\n\r]+)\s*\n\s*\(Exact\s+name\s+of\s+registrant\s+as\s+specified\s+in\s+its\s+charter\)",
        text,
        re.I,
    )
    if name is None:
        # 正式解析器会折叠页内换行；从 Commission File Number 到明确发行人声明定位。
        name = re.search(
            r"Commission\s+file\s+number\s*:?\s*[0-9-]+\s*[_\s]*"
            r"([^()]{2,256}?)\s*\(Exact\s+name\s+of\s+registrant\s+as\s+specified\s+in\s+its\s+charter\)",
            text,
            re.I,
        )
    start = re.search(r"Trading\s+symbol(?:\(s\))?", text, re.I)
    if name is None or start is None:
        return None
    securities = re.split(
        r"Securities\s+registered\s+pursuant\s+to\s+Section\s+12\(g\)|Indicate\s+by",
        text[start.end() :],
        maxsplit=1,
        flags=re.I,
    )[0]
    return name[1].strip(), catalog.match(name[1].strip(), securities) if catalog else None


class _InlineIssuer(HTMLParser):
    def __init__(self, *, esef: bool = False) -> None:
        super().__init__(convert_charrefs=True)
        self.names: set[str] = set()
        self.ciks: set[str] = set()
        self.leis: set[str] = set()
        self.ifrs_names: set[str] = set()
        self.invalid = False
        self.namespaces: dict[str, str] = {}
        self.active: list[tuple[str, str, list[str]]] = []
        self.skip = 0
        self.esef = esef

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag in {"script", "style"}:
            self.skip += 1
        if self.skip:
            return
        for key, value in attrs:
            if key.startswith("xmlns:") and value:
                self.namespaces[key[6:]] = value
        name = attributes.get("name") or ""
        prefix, _, local = name.partition(":")
        dei = self.namespaces.get(prefix.lower(), "")
        kind = None
        tag_namespace = self.namespaces.get(tag.partition(":")[0], "")
        if (
            tag.endswith(":nonnumeric")
            and tag_namespace
            in {"http://www.xbrl.org/2013/inlineXBRL", "http://www.xbrl.org/2008/inlineXBRL"}
            and re.match(r"https?://xbrl.sec.gov/dei/", dei)
        ):
            kind = {"entitycentralindexkey": "cik", "entityregistrantname": "name"}.get(
                local.lower()
            )
        if (
            tag.endswith(":identifier")
            and tag_namespace == "http://www.xbrl.org/2003/instance"
            and attributes.get("scheme")
            in {
                "http://www.sec.gov/CIK",
                "https://www.sec.gov/CIK",
            }
        ):
            kind = "cik"
        if (
            tag.endswith(":identifier")
            and tag_namespace == "http://www.xbrl.org/2003/instance"
            and attributes.get("scheme") == "http://standards.iso.org/iso/17442"
        ):
            kind = "lei"
        if (
            tag.endswith(":nonnumeric")
            and tag_namespace == "http://www.xbrl.org/2013/inlineXBRL"
            and (
                dei == "https://xbrl.ifrs.org/taxonomy/2022-03-24/ifrs-full"
                or (self.esef and ifrs_namespace(dei))
            )
            and local == "NameOfReportingEntityOrOtherMeansOfIdentification"
        ):
            kind = "ifrs-name"
        if kind:
            self.active.append((tag, kind, []))

    def handle_data(self, data: str) -> None:
        if not self.skip:
            for _, _, parts in self.active:
                parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or not self.active or self.active[-1][0] != tag:
            return
        _, kind, parts = self.active.pop()
        value = " ".join("".join(parts).split())
        if kind == "name":
            if value:
                self.names.add(value)
        elif kind == "ifrs-name":
            if value:
                self.ifrs_names.add(value)
        elif kind == "lei":
            try:
                self.leis.add(canonical_lei(value))
            except ValueError:
                self.invalid = True
        else:
            try:
                self.ciks.add(canonical_cik(value))
            except ValueError:
                self.invalid = True


def _sec_identity(raw: bytes) -> IssuerResolution:
    html, warnings = _decode_html(raw)
    if warnings:
        return IssuerResolution(None, "issuer_encoding_uncertain", ())
    parser = _InlineIssuer(esef=looks_like_esef(raw))
    parser.feed(html)
    parser.close()
    if parser.leis:
        evidence = tuple(IssuerEvidence("lei", lei) for lei in sorted(parser.leis)) + tuple(
            IssuerEvidence("ifrs-entity-name", name) for name in sorted(parser.ifrs_names)
        )
        if (
            parser.invalid
            or parser.active
            or parser.ciks
            or len(parser.leis) != 1
            or len(parser.ifrs_names) != 1
        ):
            return IssuerResolution(None, "issuer_conflict", evidence)
        return IssuerResolution(
            IssuerIdentity("lei", next(iter(parser.leis)), next(iter(parser.ifrs_names))),
            "explicit_identifier",
            evidence,
        )
    evidence = tuple(IssuerEvidence("sec-cik", cik) for cik in sorted(parser.ciks)) + tuple(
        IssuerEvidence("registrant-name", name) for name in sorted(parser.names)
    )
    if parser.invalid or parser.active or len(parser.ciks) > 1 or len(parser.names) > 1:
        return IssuerResolution(None, "issuer_conflict", evidence)
    if not parser.ciks:
        return IssuerResolution(None, "issuer_identifier_missing", evidence)
    return IssuerResolution(
        IssuerIdentity("sec-cik", next(iter(parser.ciks)), next(iter(parser.names), None)),
        "explicit_identifier",
        evidence,
    )


def _pdf_identity(parsed: ParseResult, catalog: IssuerCatalog | None) -> IssuerResolution:
    # 只看发行人封面／公司信息区；附注、同业表和投资组合中的标识不是发行人声明。
    pages = sorted(parsed.pages, key=lambda page: page.page_no)[:5]
    evidence: list[IssuerEvidence] = []
    identifiers: set[tuple[str, str]] = set()
    names: set[str] = set()
    catalog_names: set[str] = set()
    catalog_ciks: set[str] = set()
    # 合订本的年报封面可能在第88页；按发行人声明定位，不扩大为任意正文名称匹配。
    for page in parsed.pages:
        text = page.text or "\n".join(block.text for block in page.blocks)
        try:
            cover = _catalog_cover(text, catalog)
        except ValueError:
            return IssuerResolution(None, "issuer_conflict", tuple(evidence))
        if cover:
            name, match = cover
            catalog_names.add(name)
            evidence.append(IssuerEvidence("registrant-name", name, page.page_no))
            if match:
                catalog_ciks.add(match.value)
                evidence.append(IssuerEvidence("catalog-cik", match.value, page.page_no))
    if catalog_names and catalog is not None:
        evidence.append(IssuerEvidence("catalog-sha256", catalog.sha256))
    exchanges = {
        "上海证券交易所": "cn-sse",
        "深圳证券交易所": "cn-szse",
        "北京证券交易所": "cn-bse",
    }
    for page in pages:
        text = page.text or "\n".join(block.text for block in page.blocks)
        for cik in re.findall(
            r"^\s*(?:CENTRAL INDEX KEY|CIK)\s*[:：]\s*([0-9]{1,10})(?![0-9])", text, re.I | re.M
        ):
            try:
                value = canonical_cik(cik)
            except ValueError:
                return IssuerResolution(None, "issuer_identifier_invalid", tuple(evidence))
            evidence.append(IssuerEvidence("sec-cik", value, page.page_no))
        page_codes = re.findall(r"(?:股票|证券)代码\s*[：:]?\s*([0-9]{6})(?![0-9])", text)
        markets = {
            namespace
            for exchange, namespace in exchanges.items()
            if re.search(
                rf"(?:股票上市(?:的)?(?:证券)?交易所|上市(?:证券)?交易所|股票上市地点)\s*[：:]?\s*{exchange}",
                text,
            )
        }
        # 名称必须来自公司信息字段，不取 PDF title 或正文的第一个公司名。
        for name in re.findall(
            r"(?:公司(?:的)?中文名称|中文名称)\s*[：:]?\s*([^\n\r]{2,256})", text
        ):
            names.add(name.strip())
        for code in page_codes:
            evidence.append(IssuerEvidence("cn-security-code", code, page.page_no))
        for market in markets:
            evidence.append(IssuerEvidence("cn-exchange", market, page.page_no))
        # 两项可以分布在不同公司信息页，稍后按全封面区域唯一集合组合。
    codes = {e.value for e in evidence if e.kind == "cn-security-code"}
    markets = {e.value for e in evidence if e.kind == "cn-exchange"}
    ciks = {e.value for e in evidence if e.kind == "sec-cik"}
    ciks |= catalog_ciks
    if len(catalog_names) > 1 and len({_name_key(n) for n in catalog_names}) > 1:
        return IssuerResolution(None, "issuer_conflict", tuple(evidence))
    if ciks:
        if len(ciks) != 1 or codes or markets:
            return IssuerResolution(None, "issuer_conflict", tuple(evidence))
        return IssuerResolution(
            IssuerIdentity("sec-cik", next(iter(ciks)), next(iter(catalog_names), None)),
            "catalog_name_and_security" if catalog_ciks else "explicit_identifier",
            tuple(evidence),
        )
    if "000000" in codes:
        return IssuerResolution(None, "issuer_identifier_invalid", tuple(evidence))
    if len(codes) == 1 and len(markets) == 1:
        identifiers.add((next(iter(markets)), next(iter(codes))))
    if len(codes) > 1 or len(markets) > 1 or len(names) > 1:
        return IssuerResolution(None, "issuer_conflict", tuple(evidence))
    if not identifiers:
        return IssuerResolution(None, "issuer_identifier_missing", tuple(evidence))
    namespace, code = next(iter(identifiers))
    identity = IssuerIdentity(cast(IdentityNamespace, namespace), code, next(iter(names), None))
    return IssuerResolution(identity, "explicit_identifier", tuple(evidence))


def identify_issuer(
    raw: bytes, parsed: ParseResult, *, catalog: IssuerCatalog | None = None
) -> IssuerResolution:
    if parsed.source_kind is SourceKind.HTML_FILING:
        return _sec_identity(raw)
    if parsed.source_kind in {SourceKind.NATIVE_PDF, SourceKind.SCANNED_PDF}:
        return _pdf_identity(parsed, catalog)
    return IssuerResolution(None, "issuer_source_unsupported", ())


def source_registrant_name(raw: bytes, source_kind: SourceKind) -> tuple[str, str] | None:
    """从冻结文件本身返回唯一注册人名称及依据；歧义或缺失时不返回。

    支持 HTML 申报文件的 SEC 封面和 IFRS 主体字段；这里不重新解析 PDF，PDF 报告
    宁可不显示名称，也不使用可变的公司档案或文件名补写。
    """
    if source_kind is not SourceKind.HTML_FILING:
        return None
    resolution = _sec_identity(raw)
    if resolution.identity is None or not resolution.identity.name:
        return None
    name = " ".join(resolution.identity.name.split())
    if not name:
        return None
    return name, (
        "ifrs-entity-name" if resolution.identity.namespace == "lei" else "sec-registrant-name"
    )
