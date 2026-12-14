"""文本与数值归一化。

这一层存在的理由是**实测踩到的具体坑**，不是"代码整洁"：

1. **弯引号**：财报里是 `’`（U+2019）而不是 ASCII `'`。实测 `stockholders' equity`
   这类锚点直接匹配不上 —— 而且失败形态是"表在，但定位不到"，很容易被误判成
   抽取器不行。同理还有 `“”`（U+201C/D）、`–—`（U+2013/14）、`\u00a0`（不换行空格）。
2. **括号负数与破折号**：`(1,234)` 是 -1234，`—` / `–` / `-` 单独出现表示 0 或"无"。
   这两种写法在财务表里出现频率极高，不处理则数字列会混入字符串。
3. **全角与千分位**：`１，２３４` 与 `1,234` 都要能解析。
4. **单位与数量级**：`单位：人民币千元` 表示数值要 ×1000。漏掉这一步的后果是
   全部数字差三个数量级，而且**看起来完全正常**（都是一串合理的数字）。

只做归一化与解析，**不判断业务含义**（"这个数字是营收还是成本"不属于本层）。
"""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation
from typing import Literal

# 排版字符 → 语义等价字符。表是显式的：新增一条就意味着"这类字符在财报里
# 与目标字符等价"，必须能说出理由（否则会把有意义的差异抹平）。
_PUNCTUATION_MAP: dict[str, str] = {
    "\u2018": "'",  # ‘ 左单引号
    "\u2019": "'",  # ’ 右单引号 —— 实测导致 stockholders' equity 匹配失败
    "\u201c": '"',  # “
    "\u201d": '"',  # ”
    "\u2013": "-",  # – en dash（财务表里也表示"无"）
    "\u2014": "-",  # — em dash
    "\u2212": "-",  # − 数学减号
    "\u00a0": " ",  # 不换行空格
    "\u2007": " ",  # 数字空格
    "\u202f": " ",  # 窄不换行空格
    "\ufeff": "",  # BOM
    "\u3000": " ",  # 全角空格
}

_PUNCTUATION_RE = re.compile("|".join(re.escape(k) for k in _PUNCTUATION_MAP))
_WHITESPACE_RE = re.compile(r"\s+")

# 表示"零/无"的独立符号。注意：只在**整格**是这些符号时才当空值，
# 不能把它们从数字中删掉（否则 1-2 会被解析成 12）。
NULL_TOKENS: frozenset[str] = frozenset({"-", "--", "—", "–", "n/a", "na", "nil", "/"})

# 允许出现在数值里的字符（解析前先剥掉货币符号与空白）
_NUMBER_STRIP_RE = re.compile(r"[\s$€£¥￥]")
_PAREN_RE = re.compile(r"^\((.*)\)$")
_PERCENT_RE = re.compile(r"^(.*)%\s*$")
# 未闭合括号负数：iXBRL/排版会把负数跨格拆开——'(133' 与 ')' 各占一格
# （实测 JD 20-F F-page）。按括号负数语义处理，否则整个数值列被判成文字，
# 数据行进而被表头探测误吸（ADR-0016 第五轮）。
_LOOSE_PAREN_LEFT_RE = re.compile(r"\((\d[\d,]*(?:\.\d+)?)")
_LOOSE_PAREN_RIGHT_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\)")

# 单位与数量级识别。顺序有意义：先匹配更具体的（"万元"必须先于"元"）
#
# 2026-09-22 修：`\bbillions\b` 的 scale 原先是 1_000_000（百万），与标签 billion 不配套，
# **差 1000 倍**。实测 10 份真实申报里有 88 张表命中这一条（GS/AMZN/JPM 的 "in billions"
# 段），全部被静默少算三个数量级。label 与 scale 的配套由
# `tests/test_ingest_normalize.py::test_unit_labels_and_scales_are_paired` 钉住。
_UNIT_PATTERNS: tuple[tuple[re.Pattern[str], str, int], ...] = (
    (re.compile(r"百万元|百萬[元圆]"), "百万", 1_000_000),
    (re.compile(r"千万元|千萬[元圆]"), "千万", 10_000_000),
    (re.compile(r"亿元|億元[元圆]"), "亿", 100_000_000),
    (re.compile(r"万元|萬[元圆]"), "万", 10_000),
    (re.compile(r"千元|仟[元圆]"), "千", 1_000),
    (re.compile(r"(?<!\w)(?:EUR|€)\s*thousands?\b", re.I), "thousand", 1_000),
    (re.compile(r"\bthousands\b", re.I), "thousand", 1_000),
    (re.compile(r"\$m\b", re.I), "million", 1_000_000),
    (re.compile(r"\bmillions?\b", re.I), "million", 1_000_000),
    (re.compile(r"\bbillions?\b", re.I), "billion", 1_000_000_000),
    # Chinese PDF fields can be adjacent: 元币种：人民币 still ends the unit.
    (
        re.compile(
            r"(?<![千百亿萬万美])\b元(?=\b|币种\s*[:：])|元整|(?<=人民币)元(?=\b|币种\s*[:：])"
        ),
        "元",
        1,
    ),
)
_MONETARY_SCALE = re.compile(r"\bdollars\s+in\s+(thousands|millions|billions)\b", re.I)
_UNSCALED_RENMINBI = re.compile(
    r'\(?Amounts in Renminbi(?: \("RMB"\))?'
    r'(?: and U\.S\. dollars(?: \("US\$"\))?)?'
    r"(?:, except for (?:number of )?shares and per share (?:data|amounts))?\)?",
    re.I,
)
_ENGLISH_SCALES = {
    "thousands": ("thousand", 1_000),
    "millions": ("million", 1_000_000),
    "billions": ("billion", 1_000_000_000),
}


def is_amount_unit_scale(unit: str, scale: int) -> bool:
    """Recognize the monetary unit and scale pairs emitted by ingestion."""
    return any(unit == label and scale == factor for _, label, factor in _UNIT_PATTERNS)


# 单位**声明**的引导词：单位词前面必须紧跟这些词，整段才算"在声明单位"，
# 否则是正文叙述。实测形态（`docs/reviews/2026-09-22-unit-inherit-rule-decision.md` §2）：
#   ✓ (in millions) / dollars in millions / $ in millions / per share in thousands
#   ✗ Microsoft is expanding how billions of people globally access...
#   ✗ Our products contain thousands of parts purchased globally...
# 中文引导词（`单位：` / 币种名）是**为 A 股补的**，尚未在真实 A 股样本上验证
# （TODO 5.1 的复测要连它一起复核）：没有它们，`单位：人民币千元` 会被判成 prose，
# 中文段落的继承整体失效。加上不会改变已实测的 10 份英文样本上的任何数字。
_UNIT_DECLARATION_GUIDE_RE = re.compile(
    r"(?:\bin|\bdollars\s+in|\bper|\busd|\brmb|\$|单位\s*[:：]|人民币|美元|港元)\s*$", re.I
)
_UNIT_DECLARATION_LOOKBACK = 24
_CN_STATEMENT_SECTION_UNIT = re.compile(
    r"财务附注中报表的单位为[:：]\s*(?P<unit>亿元|万元|千元|元)[。]?"
)
CN_INDEXED_NOTE_REFERENCE = re.compile(
    r"(?:附注[一二三四五六七八九十百]+、[0-9]+|注释[1-9][0-9]{0,2})"
)
CN_ANNUAL_REPORT_PERIOD = re.compile(
    r"报告期(?:内)?(?:[、,，](?:本报告期|本期|本年))*\s*指\s*"
    r"(?P<year>(?:19|20)\d{2})\s*年\s*0?1\s*月\s*0?1\s*日\s*(?:至|到|-{1,2}|[—–]{1,2})\s*"
    r"(?:(?P=year)\s*年\s*)?12\s*月\s*31\s*日"
)
CN_ACCOUNTING_YEAR = re.compile(
    r"^\s*(?:本集团|本公司及本集团)会计年度(?:采用|为)公历年度\s*[，,]\s*即每年(?:自)?\s*"
    r"(?P<start_month>\d{1,2})\s*月\s*(?P<start_day>\d{1,2})\s*日\s*起\s*至\s*"
    r"(?P<end_month>\d{1,2})\s*月\s*(?P<end_day>\d{1,2})\s*日\s*止\s*。?",
    re.MULTILINE,
)

UnitDeclarationKind = Literal["none", "declaration", "prose"]

_CURRENCY_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"人民币|RMB|\bRenminbi\b|CNY|￥", re.I), "CNY"),
    (re.compile(r"港元|港币|HKD|HK\$|Hong\s+Kong\s+dollars?", re.I), "HKD"),
    (re.compile(r"美元|USD|US\$|U\.?S\.?\s+dollars?|United States dollars?", re.I), "USD"),
    (re.compile(r"欧元|\bEUR\b|€", re.I), "EUR"),
    (re.compile(r"\bBRL\b|\bBrazilian reais\b|\bR\$", re.I), "BRL"),
    (re.compile(r"\bCLP\b|\b(?:M)?Ch\$|\bChilean pesos?\b", re.I), "CLP"),
    (re.compile(r"\bAUD\b|\bA\$|\bAustralian dollars?\b", re.I), "AUD"),
    # A bare dollar sign remains a USD fallback for existing statements whose
    # currency is shown only as "$". Explicit HKD/US dollar wording takes priority.
    (re.compile(r"\$"), "USD"),
)
_EXPLICIT_CURRENCY_PATTERNS = _CURRENCY_PATTERNS[:-1]
_REPORT_CURRENCY_RE = re.compile(
    r"\b(?:financial\s+figures|all\s+(?:financial\s+)?(?:figures|amounts))"
    r"\s+in\s+this\s+(?:annual\s+)?report\s+are\s+expressed\s+in\s+"
    r"(?P<currency>Hong\s+Kong\s+dollars?|HKD|US\$|U\.?S\.?\s+dollars?|USD|"
    r"RMB|Renminbi|CNY|人民币|港元|港币|EUR|Euro|欧元)",
    re.I,
)
_CN_REPORT_CURRENCY_RE = re.compile(
    r"(?:编制(?:本|合并)?财务报表(?:时)?|本(?:合并)?财务报表)"
    r"(?:所采用的货币|的列报货币)(?:均)?(?:为|是)"
    r"(?P<currency>人民币|美元|港元|港币|CNY|RMB|USD|HKD)",
    re.I,
)
_CN_PRESENTATION_CURRENCY_RE = re.compile(
    r"本(?:合并)?财务报表以(?P<currency>人民币|美元|港元|港币|CNY|RMB|USD|HKD)(?:列示|列报)",
    re.I,
)
_CN_GLOSSARY_CURRENCY_RE = re.compile(
    r"(?<!\w)元(?:[、，,]\s*(?:单位\s*[:：]\s*)?(?:万元|亿元)){0,2}[、，,]?\s*指\s*"
    r"(?:除特别注明币种外[，,]\s*指\s*)?"
    r"(?:单位\s*[:：]\s*)?(?P<currency>人民币)元"
    r"(?:[、，,]\s*(?:单位\s*[:：]\s*)?人民币(?:万元|亿元)){0,2}(?!\s*[、，,/])"
)
_REPORTING_CURRENCY_RE = re.compile(
    r"\bour\s+reporting\s+currency(?:\s+is\s+|,\s*)(?:the\s+)?"
    r"(?P<currency>U\.?S\.?\s+dollars?|USD)\b",
    re.I,
)
_FX_PRESENTATION_CURRENCY_RE = re.compile(
    r"\bassets and liabilities of our businesses whose functional currencies are not "
    r"denominated in the United States dollar are translated into "
    r"(?P<currency>United States dollars) "
    r"using currency exchange rates at the balance sheet date\. "
    r"Revenues and expenses are translated at average currency exchange rates during the period\.",
    re.I,
)
FOREIGN_SUBSIDIARY_PRESENTATION = re.compile(
    r"\bForeign Currency Translation\s*[-–—:]\s*"
    r"Assets and liabilities of our foreign subsidiaries are translated (?:in)?to "
    r"(?P<currency>U\.?S\.?\s+dollars?|United States dollars?|USD|"
    r"(?!U\.?S\.?\b)[A-Za-z]+(?:[ -]+[A-Za-z]+){0,3}) "
    r"at exchange rates prevailing at the balance sheet date, while income and expenses "
    r"are translated at average rates for each month\.",
    re.I,
)
_STATEMENT_PRESENTATION_CURRENCY_RE = re.compile(
    r"\b(?:the )?consolidated financial statements are presented in "
    r"(?P<currency>Australian dollars?|AUD)\b",
    re.I,
)

# 期间提示词。用于给表打上"这是期末数还是期间数"的线索（最终口径由 P2 定，
# 这里只做识别与留痕，不替 P2 做判断）。
_PERIOD_HINTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"期末|年末|期終|as of", re.I), "point_in_time"),
    (re.compile(r"本报告期|本期|年度|本年|year ended|years ended|period ended", re.I), "duration"),
    (re.compile(r"上年同期|去年同期|上年度"), "duration_prior"),
    (re.compile(r"期初|年初|beginning"), "point_in_time_prior"),
)


def normalize_text(text: str) -> str:
    """归一化单元格/段落文本。

    做三件事：排版字符替换、连续空白折叠、首尾去空白。
    **不**改大小写、**不**去标点 —— 那些会破坏原文语义，而 `raw_text` 要保真。
    """
    if not text:
        return ""
    mapped = _PUNCTUATION_RE.sub(lambda m: _PUNCTUATION_MAP[m.group(0)], text)
    return _WHITESPACE_RE.sub(" ", mapped).strip()


def is_blank(text: str | None) -> bool:
    """是否视为"空单元格"。

    注意与"被合并覆盖"（`None`）区分：本函数把 `""`、纯空白、以及
    `-` / `—` / `n/a` 这类**表示零或无的占位符**都算作空。
    """
    if text is None:
        return True
    stripped = normalize_text(text)
    return stripped == "" or stripped.lower() in NULL_TOKENS


def parse_number(text: str | None) -> Decimal | None:
    """把单元格文本解析成数值；无法解析时返回 None。

    处理的形态（全部来自真实财报）：
      `1,234` / `(1,234)`（负） / `12.5%`（→ 12.5，百分号信息丢弃由 value_type 承载）
      / `$1,234` / `—`（→ None，表示无） / `1 234`（空格千分位）
      / 全角数字 `１２３４`

    返回 `Decimal` 而不是 float：财务数值不允许二进制浮点误差，
    且 `Decimal("0.1") + Decimal("0.2") == Decimal("0.3")` 是后续对账的前提。
    """
    if text is None:
        return None
    candidate = normalize_text(text)
    if candidate == "" or candidate.lower() in NULL_TOKENS:
        return None

    # 全角 → 半角（NFKC 也会把全角数字、全角括号规整化）
    candidate = unicodedata.normalize("NFKC", candidate)

    negative = False
    paren = _PAREN_RE.match(candidate)
    if paren:
        # (1,234) 是会计惯例的负数写法
        negative = True
        candidate = paren.group(1).strip()
    else:
        # 未闭合括号：'(133' / '133)' —— 右/左括号被排版或跨格拆分吃掉
        loose = _LOOSE_PAREN_LEFT_RE.fullmatch(candidate)
        if loose is None:
            loose = _LOOSE_PAREN_RIGHT_RE.fullmatch(candidate)
        if loose:
            negative = True
            candidate = loose.group(1)

    percent = _PERCENT_RE.match(candidate)
    if percent:
        candidate = percent.group(1).strip()

    candidate = _NUMBER_STRIP_RE.sub("", candidate)
    if not candidate:
        return None
    # 千分位逗号：只在"逗号后恰好 3 位数字"时才当分隔符，避免把欧洲写法
    # （1,5 表示 1.5）误读成 15
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", candidate):
        candidate = candidate.replace(",", "")
    elif "," in candidate:
        return None

    try:
        value = Decimal(candidate)
    except InvalidOperation:
        return None
    # Decimal 接受 NaN / Infinity 而不抛异常；它们不能参与金额排序或校验，按无效文本拒收。
    if not value.is_finite():
        return None
    # 一元负号会按 Decimal 当前上下文舍入；copy_negate 只改符号，保留源格精度。
    return value.copy_negate() if negative else value


def detect_unit_scale(text: str | None) -> tuple[str | None, int | None]:
    """从表头/标题文本识别单位与数量级。

    返回 `(unit_label, scale)`，例如 `("千元", 1000)`。
    识别不到时返回 `(None, None)` —— 调用方应把它当作"口径未知"而不是"scale=1"，
    两者含义不同：前者要在 P2 触发口径校验，后者是已确认的量纲。

    明确的 `dollars in ...` 金额声明优先于股数量级；多个金额声明冲突时返回未知。
    其他情况按 **`_UNIT_PATTERNS` 的模式表顺序**返回第一个命中，用于
    **表内 hint 行**（表头里出现多个单位词的概率只有 4/1862，实测见
    `docs/reviews/2026-09-22-unit-inherit-rule-decision.md` §4）。
    **从段落/标题块继承单位**请用 `detect_unit_declaration` —— 那边"模式顺序"
    与"位置顺序"的不一致会放大到 5/205 处声明，且会差出 1000 倍。
    """
    if not text:
        return None, None
    normalized = normalize_text(text)
    # Okta 原表明确区分 dollars in millions 与 shares in thousands；
    # 金额有自己的量级声明，不能让后面的股数量级按模式顺序抢先。
    monetary = {_ENGLISH_SCALES[m[1].lower()] for m in _MONETARY_SCALE.finditer(normalized)}
    if monetary:
        return next(iter(monetary)) if len(monetary) == 1 else (None, None)
    if _UNSCALED_RENMINBI.fullmatch(normalized):
        return "元", 1
    for pattern, label, scale in _UNIT_PATTERNS:
        if pattern.search(normalized):
            return label, scale
    return None, None


def detect_unit_declaration(text: str | None) -> tuple[str | None, int | None, UnitDeclarationKind]:
    """从**一段文本**里读单位声明（TODO 5.6 单位继承的读取端）。

    与 `detect_unit_scale` 的三点差别，全部来自实测（2026-09-22，
    `docs/reviews/2026-09-22-unit-inherit-rule-decision.md`）：

    1. **闸门 A（句式过滤）**：单位词前必须紧跟引导词（`in` / `dollars in` /
       `per` / `$` …）才算声明，否则判为 `prose` 并**整个不作为声明来源**。
       实测挡掉 18 处：`how billions of people globally access...`、
       `Our products contain thousands of parts...` 这类正文叙述。
    2. **闸门 B（位置优先）**：一段里有多个单位词时取**在文本中出现位置最早**的，
       不按模式表顺序。治的是 Apple 句式
       `(In millions, except number of shares, which are reflected in thousands...)`
       —— 数字单位是 millions（只有股数是 thousands），按模式表顺序会判成
       `thousand`，**差 1000 倍**。
    3. **命中不到时返回 `(None, None, "none")`**，与 `detect_unit_scale` 一致：
       不给默认量级。

    返回 `(label, scale, kind)`，kind ∈ `none` / `declaration` / `prose`。
    """
    if not text:
        return None, None, "none"
    normalized = normalize_text(text)
    if _UNSCALED_RENMINBI.fullmatch(normalized):
        return "元", 1, "declaration"
    if statement_unit := _CN_STATEMENT_SECTION_UNIT.fullmatch(normalized):
        label, scale = detect_unit_scale(f"单位：{statement_unit['unit']}")
        return label, scale, "declaration"
    best_start = -1
    best_label: str | None = None
    best_scale: int | None = None
    best_guided = False
    for pattern, label, scale in _UNIT_PATTERNS:
        match = pattern.search(normalized)
        if match is None:
            continue
        if best_start != -1 and match.start() >= best_start:
            continue
        prefix = normalized[max(0, match.start() - _UNIT_DECLARATION_LOOKBACK) : match.start()]
        best_start = match.start()
        best_label = label
        best_scale = scale
        best_guided = bool(_UNIT_DECLARATION_GUIDE_RE.search(prefix))
    if best_label is None:
        return None, None, "none"
    return best_label, best_scale, ("declaration" if best_guided else "prose")


def detect_currency(text: str | None) -> str | None:
    """识别币种。识别不到返回 None（**不要**默认 CNY —— 那是猜）。"""
    if not text:
        return None
    normalized = normalize_text(text)
    for pattern, code in _CURRENCY_PATTERNS:
        if pattern.search(normalized):
            return code
    return None


def detect_explicit_currency(text: str | None) -> str | None:
    """识别明确的币种名称/代码，不把裸 `$` 当成 USD。"""
    if not text:
        return None
    normalized = normalize_text(text)
    for pattern, code in _EXPLICIT_CURRENCY_PATTERNS:
        if pattern.search(normalized):
            return code
    return None


CNY_AMOUNT_UNITS_BY_SCALE = {
    1: "元",
    1_000: "千元",
    10_000: "万元",
    1_000_000: "百万元",
    100_000_000: "亿元",
}
_CHINESE_AMOUNT_SCALES = {unit: scale for scale, unit in CNY_AMOUNT_UNITS_BY_SCALE.items()}


def chinese_amount_declaration(text: str) -> tuple[frozenset[str], frozenset[int]] | None:
    """Read standalone Chinese statement currency and monetary-unit fields."""
    compact = re.sub(r"\s+", "", normalize_text(text)).strip("。;；")
    if compact.startswith(("(", "（")) and compact.endswith((")", "）")):
        compact = compact[1:-1]
    if compact.startswith("金额单位"):
        compact = compact.removeprefix("金额")
    name = r"(?:人民币|RMB|CNY|美元|USD|港元|港币|HKD|欧元|EUR)"
    amount = r"(?:亿元|百万元|万元|千元|元)"
    unit = rf"(?:(?:{name})?{amount}|(?:千|万|亿)?{name})"
    if not re.fullmatch(
        rf"(?:单位[:：]{unit}|币种[:：]{name})(?:[、，,;；]?(?:单位[:：]{unit}|币种[:：]{name}))?"
        rf"|{name}{amount}",
        compact,
        re.I,
    ):
        # An unregistered explicit currency can never inherit CNY from the report.
        if re.match(r"(?:币种|单位[:：].+币种)[:：]", compact):
            return frozenset({"unknown"}), frozenset()
        return None
    currencies = frozenset(
        currency
        for match in re.finditer(name, compact, re.I)
        if (currency := detect_explicit_currency(match[0])) is not None
    )
    scales = {
        _CHINESE_AMOUNT_SCALES[match[1]]
        for match in re.finditer(rf"({amount})(?=$|[、，,;；]|币种|单位)", compact)
    }
    return currencies, frozenset(scales)


def detect_report_currency(text: str | None) -> str | None:
    """只接受明确声明整份年报金额币种的句式，不从一般正文猜报告口径。"""
    currencies = detect_report_currencies(text)
    return next(iter(currencies)) if len(currencies) == 1 else None


def detect_report_currencies(text: str | None) -> frozenset[str]:
    """保留全部明确报告币种；调用方汇总跨页声明时不能丢掉同页冲突。"""
    if not text:
        return frozenset()
    normalized = normalize_text(text)
    return frozenset(
        currency
        for pattern in (
            _REPORT_CURRENCY_RE,
            _CN_REPORT_CURRENCY_RE,
            _CN_PRESENTATION_CURRENCY_RE,
            _CN_GLOSSARY_CURRENCY_RE,
            _REPORTING_CURRENCY_RE,
            _FX_PRESENTATION_CURRENCY_RE,
            FOREIGN_SUBSIDIARY_PRESENTATION,
            _STATEMENT_PRESENTATION_CURRENCY_RE,
        )
        for match in pattern.finditer(normalized)
        if (currency := detect_explicit_currency(match.group("currency"))) is not None
    )


def detect_period_hint(text: str | None) -> str | None:
    """识别期间提示（`point_in_time` / `duration` 等），供 P2 的口径模型使用。"""
    if not text:
        return None
    normalized = normalize_text(text)
    for pattern, hint in _PERIOD_HINTS:
        if pattern.search(normalized):
            return hint
    return None


def classify_cell(text: str | None) -> str:
    """判定单元格的逻辑类型（`CellKind` 的字符串值）。

    `None` → `covered`（被合并覆盖）；空/占位符 → `empty`；其余按内容判。
    这个判定是 `table_cells.value_type` 的来源。
    """
    if text is None:
        return "covered"
    if is_blank(text):
        return "empty"
    stripped = normalize_text(text)
    if _PERCENT_RE.match(unicodedata.normalize("NFKC", stripped)):
        return "percent"
    if parse_number(stripped) is not None:
        return "number"
    if re.search(r"\d{4}\s*[-/年]\s*\d{1,2}", stripped):
        return "date"
    return "text"


__all__ = [
    "NULL_TOKENS",
    "UnitDeclarationKind",
    "classify_cell",
    "detect_currency",
    "detect_explicit_currency",
    "detect_period_hint",
    "detect_report_currencies",
    "detect_report_currency",
    "detect_unit_declaration",
    "detect_unit_scale",
    "is_blank",
    "normalize_text",
    "parse_number",
]
