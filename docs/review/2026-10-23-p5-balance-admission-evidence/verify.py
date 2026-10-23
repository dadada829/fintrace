"""核验本批文件摘要、生产实现及四项新旧文档身份映射；不连接数据库。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import OUT, load, sha, verify_implementation


def main():
    files = json.loads((OUT / "SHA256SUMS.json").read_bytes())
    for name, digest in files.items():
        path = (OUT / name).resolve()
        if not path.is_relative_to(OUT) or sha(path.read_bytes()) != digest:
            raise ValueError("证据摘要不符：" + name)
    verify_implementation()
    cases, _, gold = load()
    mappings = json.loads((OUT / "identity-map.json").read_bytes())
    if len(mappings) != len(cases):
        raise ValueError("身份映射分母变化")
    for case, mapping in zip(cases, mappings, strict=True):
        primary = case["source_id"]
        snapshot = json.loads((OUT / primary / "snapshot.json").read_bytes())["snapshot"]
        if (
            mapping["case_id"] != case["case_id"]
            or mapping["annotation_doc_id"] != str(gold[case["case_id"]].doc_id)
            or mapping["source_sha256"] != case["source_sha256"]
            or not any(
                d["doc_id"] == mapping["runtime_doc_id"]
                and d["file_sha256"] == case["source_sha256"]
                for d in snapshot["analysis"]["documents"]
            )
        ):
            raise ValueError("原标签与新库实际文档无法按同一案例及原件映射")
    sys.stdout.write(
        json.dumps(
            {
                "verified_files": len(files),
                "identity_mappings": len(mappings),
                "production_implementation_unchanged": True,
            }
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
