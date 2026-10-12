"""负责人私有标注工作区：元数据初始化、原地校验；仅返回聚合状态，不代签复核。"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts.p3_annotation_source_parts import (
    SourcePart,
    assignment_documents,
    extend_metadata,
    validated_parts,
    verify_part_link,
)
from scripts.p3_evidence_match import (
    MatchCandidate,
    SourceCatalog,
    SourceReference,
    covers,
)
from scripts.p3_gold_contract import (
    CONTROL_TYPES,
    AccessManifest,
    Case,
    Document,
    GoldManifest,
    NegativeControl,
    canonical_sha256,
    content_sha256,
    read_json,
)
from scripts.p3_seal_contract import private_path
from scripts.p3_seal_holdout import owner_file
from scripts.p3_split_contract import DocumentPlan
from scripts.p3_split_gold import write_new

COUNTS = {
    "structured": 12,
    "table_single_hop": 10,
    "narrative_single_hop": 10,
    "diagnostic": 8,
}
ALLOCATIONS = {
    "structured": (2, 2, 2, 2, 2, 2),
    "table_single_hop": (2, 2, 1, 2, 2, 1),
    "narrative_single_hop": (2, 1, 2, 2, 1, 2),
    "diagnostic": (1, 2, 1, 1, 2, 1),
}
KEYS = (
    "crm-2024",
    "ibm-2024",
    "v-2024",
    "ashare-601166-2023",
    "ashare-002415-2023",
    "ashare-600309-2023",
)


def read_object(raw: bytes) -> dict[str, Any]:
    value = read_json(raw)
    if not isinstance(value, dict):
        raise ValueError("须为 JSON 对象")
    return value


def prepare_root(root: Path) -> Path:
    # 仅为标注准备做 UID/mode 核验，绝不把它称为工程管理员隔离证明。
    if os.name != "posix" or not hasattr(os, "geteuid") or os.geteuid() != 0:
        raise PermissionError("须在负责人 POSIX root 控制台执行，不能以角色参数冒充")
    if not root.is_absolute() or root == Path("/"):
        raise PermissionError("须指定专用私有目录")
    if any(p.is_symlink() for p in (root, *root.parents)):
        raise PermissionError("禁止链接旁路")
    info = root.stat()
    if not root.is_dir() or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700:
        raise PermissionError("负责人须预建 root-owned 0700 目录")
    return root.resolve()


def assignment_metadata(plan: DocumentPlan, source: dict[str, Any]) -> dict[str, Any]:
    selected = {key for key, group in plan.index().items() if group.split == "holdout"}
    if selected != set(KEYS):
        raise ValueError("私有六份范围未匹配预登记计划")
    roster = {d.document_id: d for d in plan.roster.documents}
    candidates = {d["candidate_id"]: d for d in source["new_candidates"]}
    documents = []
    items: list[dict[str, Any]] = []
    for index, key in enumerate(KEYS):
        doc = roster[key]
        if doc.exposure != "owner_certified_unseen" or doc.qualification is None:
            raise ValueError("私有来源资格声明未齐")
        if (
            candidates[key]["source_sha256"] != doc.source_sha256
            or candidates[key]["entity_key"] != doc.entity_key
            or candidates[key]["report_year"] != doc.report_year
        ):
            raise ValueError("来源声明与冻结文档计划身份不符")
        document = Document(
            document_id=key,
            entity_key=doc.entity_key,
            market=doc.market,
            language=doc.language,
            source_kind=doc.source_kind,
            source_sha256=doc.qualification.source_sha256,
            source_url=candidates[key]["source_url"],
            family_id=doc.family_id,
            split="holdout",
            exposure="unseen",
        )
        documents.append(document.model_dump(mode="json"))
        for kind, allocations in ALLOCATIONS.items():
            for _ in range(allocations[index]):
                items.append(
                    {
                        "assignment_id": f"owner-positive-{len(items) + 1:03d}",
                        "kind": kind,
                        "document_id": key,
                        "category": None,
                        "case": None,
                        "control": None,
                        "review": {
                            "status": "pending",
                            "reviewer_id": None,
                            "content_sha256": None,
                        },
                        "corpus_predicate_receipt_sha256": None,
                    }
                )
    for category in CONTROL_TYPES:
        for number in range(1, 4):
            items.append(
                {
                    "assignment_id": f"owner-negative-{category}-{number}",
                    "kind": None,
                    "document_id": None,
                    "category": category,
                    "case": None,
                    "control": None,
                    "review": {
                        "status": "pending",
                        "reviewer_id": None,
                        "content_sha256": None,
                    },
                    "corpus_predicate_receipt_sha256": None,
                }
            )
    return {
        "schema_version": "p3-owner-annotation-workspace-v1",
        "status": "metadata_initialized",
        "document_plan_sha256": plan.fingerprint,
        "documents": documents,
        "assignments": [
            {
                k: v
                for k, v in item.items()
                if k not in ("case", "control", "review", "corpus_predicate_receipt_sha256")
            }
            for item in items
        ],
        "items": items,
        "case_schema": Case.model_json_schema(),
        "control_schema": NegativeControl.model_json_schema(),
        "source_catalog_schema": SourceCatalog.model_json_schema(),
        "formal_acceptance": False,
        "engineering_privileged_isolation_verified": False,
    }


def initialize(root: Path, name: str, plan: DocumentPlan, source: dict[str, Any]) -> dict[str, Any]:
    root = prepare_root(root)
    workspace = private_path(root, name)
    if workspace.exists():
        raise FileExistsError("禁止覆盖标注工作或原有收据")
    metadata = assignment_metadata(plan, source)
    workspace.mkdir(mode=0o700)
    items = metadata.pop("items")
    for item in items:
        write_new(workspace / (item["assignment_id"] + ".json"), item)
    write_new(workspace / "workspace.json", metadata)
    return {
        "status": "owner_workspace_initialized",
        "positive_assignments": 40,
        "negative_assignments": 21,
        "questions_authored": 0,
        "controls_authored": 0,
        "document_plan_sha256": plan.fingerprint,
        "report_body_read": False,
        "formal_acceptance": False,
    }


def content_valid(
    item: dict[str, Any],
    expected: dict[str, Any],
    *,
    source_documents: list[str] | None = None,
) -> Case | NegativeControl | None:
    allowed = set(expected) | {
        "case",
        "control",
        "review",
        "corpus_predicate_receipt_sha256",
    }
    if set(item) != allowed or any(item.get(k) != v for k, v in expected.items()):
        raise ValueError("分配元数据或未许可字段被改写")
    content = item["case"] if expected["kind"] else item["control"]
    if content is None:
        if (
            item["case"] is not None
            or item["control"] is not None
            or item["review"]["status"] != "pending"
        ):
            raise ValueError("空白分配不能填写其它类型或称为复核通过")
        return None
    if expected["kind"]:
        case = Case.model_validate(content)
        if (
            item["control"] is not None
            or case.gold_id != expected["assignment_id"]
            or case.kind != expected["kind"]
            or case.split != "holdout"
            or not set(case.document_ids) <= set(source_documents or [expected["document_id"]])
            or case.allowed_document_ids != case.document_ids
            or case.annotation_stage != "acceptance_ready"
            or case.binding.state != "unbound"
        ):
            raise ValueError("题目与预登记分配不符")
        return case
    control = NegativeControl.model_validate(content)
    if (
        item["case"] is not None
        or control.control_id != expected["assignment_id"]
        or control.category != expected["category"]
        or control.split != "holdout"
        or not set(control.document_ids) <= set(KEYS)
    ):
        raise ValueError("负例与预登记分配不符")
    return control


def checked_review(item: dict[str, Any], content: Case | NegativeControl | None) -> bool:
    review = item["review"]
    if set(review) != {"status", "reviewer_id", "content_sha256"}:
        raise ValueError("复核字段不符")
    if review["status"] == "pending":
        if review["reviewer_id"] is not None or review["content_sha256"] is not None:
            raise ValueError("待复核项不能携带已签署的复核字段")
        return False
    if (
        review["status"] != "reviewed"
        or content is None
        or not review["reviewer_id"]
        or review["content_sha256"] != canonical_sha256(content.model_dump(mode="json"))
    ):
        raise ValueError("复核声明未绑定当前实际内容")
    return True


def frozen_metadata(
    root: Path, workspace: Path, plan: DocumentPlan, source: dict[str, Any]
) -> dict[str, Any]:
    metadata = assignment_metadata(plan, source)
    metadata.pop("items")
    stored = read_object(owner_file(root, workspace / "workspace.json"))
    if stored.get("schema_version") == "p3-owner-annotation-workspace-v2":
        metadata = extend_metadata(
            metadata,
            [SourcePart.model_validate(p) for p in stored["source_parts"]],
            stored["predecessor_run"],
        )
        documents = {d["document_id"]: Document.model_validate(d) for d in metadata["documents"]}
        for part in validated_parts(metadata):
            parent = documents[part.parent_document_id]
            verify_part_link(
                parent,
                owner_file(root, root / "incoming" / (parent.document_id + ".htm")),
                part,
                owner_file(root, private_path(root, part.private_source_path)),
            )
    if stored != metadata:
        raise ValueError("工作区冻结元数据/计划/题型分配漂移")
    return metadata


def check(root: Path, name: str, plan: DocumentPlan, source: dict[str, Any]) -> dict[str, Any]:
    root = prepare_root(root)
    workspace = private_path(root, name)
    metadata = frozen_metadata(root, workspace, plan, source)
    positive, negative = [], []
    reviewed = 0
    predicates_declared = 0
    invalid = 0
    for expected in metadata["assignments"]:
        raw = owner_file(root, workspace / (expected["assignment_id"] + ".json"))
        try:
            item = read_object(raw)
            content = content_valid(
                item,
                expected,
                source_documents=assignment_documents(metadata, expected["document_id"])
                if expected["kind"]
                else None,
            )
            reviewed += checked_review(item, content)
            if isinstance(content, Case):
                positive.append(content)
            elif isinstance(content, NegativeControl):
                negative.append(content)
                digest = item["corpus_predicate_receipt_sha256"]
                predicates_declared += (
                    isinstance(digest, str)
                    and len(digest) == 64
                    and all(c in "0123456789abcdef" for c in digest)
                )
        except (ValueError, KeyError, TypeError):
            invalid += 1
    gold = (
        GoldManifest(
            schema_version="p3-gold-v1",
            dataset_id="p3-owner-annotation-draft-v1",
            purpose="pilot",
            quote_normalization_version="quote-norm-v1",
            documents=metadata["documents"],
            cases=positive,
            negative_controls=negative,
        )
        if positive
        else None
    )
    source_groups = source_passed = 0
    sources_path = workspace / "sources.json"
    sources_valid = False
    if sources_path.exists() and gold is not None:
        catalog = SourceCatalog.model_validate(read_json(owner_file(root, sources_path)))
        if catalog.documents != gold.documents:
            raise ValueError("私有独立来源目录未绑定同一文档身份")
        for case in positive:
            for group in case.evidence_groups:
                candidate = MatchCandidate(
                    candidate_id="owner-source-check",
                    catalog_sha256=catalog.fingerprint,
                    parser_version=catalog.parser_version,
                    locator_version="locator-v1",
                    normalization_version="quote-norm-v1",
                    space=group.space,
                    table_kind="row" if group.space == "table" else None,
                    references=[
                        SourceReference(unit_key=u.key, quote=u.quote)
                        for u in catalog.units
                        if u.document_id in case.allowed_document_ids
                    ],
                    fact=next((s.fact for s in case.answer_slots or [] if s.fact), None)
                    if group.space == "fact"
                    else None,
                    calculation=next((s for s in case.answer_slots or [] if s.calculation), None)
                    if group.space == "calc"
                    else None,
                )
                source_passed += covers(candidate, group, case=case, catalog=catalog).hit
                source_groups += 1
        sources_valid = source_groups > 0 and source_passed == source_groups
    parts = validated_parts(metadata)
    qualification_path = workspace / "source-part-qualification.json"
    qualification_complete = not parts
    if parts and qualification_path.exists():
        qualification = read_object(owner_file(root, qualification_path))
        qualification_complete = (
            qualification.get("schema_version") == "p3-owner-source-part-qualification-v1"
            and qualification.get("reviewer_id") == "project_owner"
            and qualification.get("owner_reply") == "通过"
            and qualification.get("source_parts_sha256")
            == canonical_sha256([p.model_dump(mode="json") for p in parts])
            and qualification.get("historically_unseen_before_annotation") is True
            and qualification.get("project_use_permitted") is True
            and qualification.get("same_reviewed_family") is True
        )
        if not qualification_complete:
            raise ValueError("新增附件资格收据未绑定冻结文件及负责人结论")
    complete = (
        Counter(c.kind for c in positive) == COUNTS
        and Counter(c.category for c in negative) == dict.fromkeys(CONTROL_TYPES, 3)
        and invalid == 0
        and reviewed == 61
        and predicates_declared == 21
        and sources_valid
        and qualification_complete
    )
    return {
        "schema_version": "p3-owner-annotation-check-v1",
        "status": "annotation_content_declared_complete" if complete else "annotation_incomplete",
        "questions_authored": len(positive),
        "controls_authored": len(negative),
        "owner_review_declarations_bound": reviewed,
        "invalid_work_items": invalid,
        "required_source_groups": source_groups,
        "source_groups_passed": source_passed,
        "control_corpus_predicate_receipts_declared": predicates_declared,
        "control_corpus_predicates_verified": False,
        "private_content_returned": False,
        "formal_acceptance": False,
        "engineering_privileged_isolation_verified": False,
        "supplementary_source_parts": len(metadata.get("source_parts", [])),
        "supplementary_source_qualification_complete": qualification_complete,
    }


def assemble(
    root: Path, name: str, version: str, plan: DocumentPlan, source: dict[str, Any]
) -> dict[str, Any]:
    root = prepare_root(root)
    if not re.fullmatch(r"[a-z0-9_-]{1,64}", version):
        raise ValueError("版本名须为 1-64 位小写字母、数字、下划线或横线")
    workspace = private_path(root, name)
    metadata = frozen_metadata(root, workspace, plan, source)
    paths = [workspace / "workspace.json", workspace / "sources.json"]
    paths.extend(workspace / (a["assignment_id"] + ".json") for a in metadata["assignments"])

    def snapshot() -> dict[str, str | None]:
        return {p.name: content_sha256(owner_file(root, p)) if p.exists() else None for p in paths}

    original = snapshot()
    result = check(root, name, plan, source)
    if result["status"] != "annotation_content_declared_complete":
        raise ValueError("题目/负例/逐项复核声明/来源目录未齐，禁止组装")
    positive: list[Case] = []
    negative: list[NegativeControl] = []
    for expected in metadata["assignments"]:
        item = read_object(owner_file(root, workspace / (expected["assignment_id"] + ".json")))
        content = content_valid(
            item,
            expected,
            source_documents=assignment_documents(metadata, expected["document_id"])
            if expected["kind"]
            else None,
        )
        if not checked_review(item, content):
            raise ValueError("组装期间复核声明漂移")
        if isinstance(content, Case):
            positive.append(content)
        elif isinstance(content, NegativeControl):
            negative.append(content)
    gold = GoldManifest(
        schema_version="p3-gold-v1",
        dataset_id="p3-owner-annotation-draft-v1",
        purpose="pilot",
        quote_normalization_version="quote-norm-v1",
        documents=metadata["documents"],
        cases=positive,
        negative_controls=negative,
    )
    if snapshot() != original:
        raise ValueError("组装期间标注/复核/来源目录内容漂移")
    output = private_path(workspace, "drafts/" + version)
    if output.exists():
        raise FileExistsError("组装版本已存在，禁止覆盖")
    private_path(workspace, "drafts").mkdir(mode=0o700, exist_ok=True)
    output.mkdir(mode=0o700)
    write_new(output / "gold.json", gold.model_dump(mode="json"))
    digest = content_sha256(owner_file(root, output / "gold.json"))
    access = AccessManifest(
        schema_version="p3-gold-access-v1",
        artifact_sha256=digest,
        visibility="sealed_holdout",
        prepared_by="project_owner",
    )
    write_new(output / "gold.access.json", access.model_dump(mode="json"))
    return {
        **result,
        "status": "owner_annotation_draft_assembled",
        "private_gold_sha256": digest,
        "independent_review_declarations_only": True,
        "formal_acceptance": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("init", "check", "assemble"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--workspace", default="annotation-workspace-v1")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--source-roster", type=Path, required=True)
    parser.add_argument("--version", default="v1")
    args = parser.parse_args()
    try:
        root = prepare_root(args.root)  # 身份先于读取任何工作项或输入文件。
        plan = DocumentPlan.model_validate_json(args.plan.read_bytes())
        source = read_object(args.source_roster.read_bytes())
        if args.command == "init":
            result = initialize(root, args.workspace, plan, source)
        elif args.command == "assemble":
            result = assemble(root, args.workspace, args.version, plan, source)
        else:
            result = check(root, args.workspace, plan, source)
        code = (
            0
            if args.command != "check" or result["status"] == "annotation_content_declared_complete"
            else 2
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result = {
            "status": "owner_entry_denied",
            "error_type": type(exc).__name__,
            "private_content_returned": False,
            "formal_acceptance": False,
        }
        code = 1
    print(json.dumps(result, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
