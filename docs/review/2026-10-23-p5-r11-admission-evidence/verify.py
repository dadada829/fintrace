"""核验本批完整文件摘要和实际标签/运行文档身份映射，不连接外部服务。"""

import hashlib
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main():
    files = json.loads((OUT / "SHA256SUMS.json").read_bytes())
    for name, digest in files.items():
        path = (OUT / name).resolve()
        if not path.is_relative_to(OUT) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("证据文件摘要不符：" + name)
    sources = json.loads((OUT / "sources.json").read_bytes())
    mappings = json.loads((OUT / "identity-map.json").read_bytes())
    old = ROOT / "docs/evaluation/p5/development-expansion-v3/reviews/supplemental/round-001"
    gold = {g["case_id"]: g for g in json.loads((old / "development-gold.json").read_bytes())}
    if len(sources) != 5 or len(mappings) != 5:
        raise ValueError("来源或映射分母变化")
    for source, mapping in zip(sources, mappings, strict=True):
        reference = gold[source["case_id"]]
        if (
            mapping["case_id"] != source["case_id"]
            or mapping["runtime_doc_id"] != source["store"]["doc_id"]
            or mapping["annotation_doc_id"] != reference["doc_id"]
            or mapping["source_sha256"] != source["source_sha256"]
            or mapping["source_sha256"] != reference["source_sha256"]
        ):
            raise ValueError("实际摄取与既有 Gold 映射不符")
    sys.stdout.write(
        json.dumps({"verified_files": len(files), "verified_identity_mappings": len(mappings)})
        + "\n"
    )


if __name__ == "__main__":
    main()
