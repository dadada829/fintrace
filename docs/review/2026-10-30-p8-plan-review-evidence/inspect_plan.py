"""只读核对 P8 原稿与原生评测代码，输出行号和真实匹配文本。"""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SOURCES = {
    "before/2026-10-30-p8-master-plan.md": [
        "前阶段硬门、数据", "P8-M3 冻结", "保持上游候选池",
        "请求范围全过", "两次从独立", "正式冻结要求", "默认离线模式",
        "至少十份完整文档", "模型实验报告三轮",
    ],
    "scripts/p2_gold_eval.py": [
        'claim.mode != "acceptance"', 'readiness.append("已消费',
        'status = "failed"', 'summary["status"] in',
    ],
    "scripts/p5_freeze_candidate.py": ['"docs/evaluation/p5/**/*.json"', '"git_head"'],
    "scripts/p6_unified_acceptance.py": ['latest = attempts[-1]', 'candidate_nonce'],
    "docs/implementation/2026-10-24-p7-master-plan.md": ["在 P5 的独立评测完成", "联合候选"],
}
out = {}
for name, needles in SOURCES.items():
    path = HERE / name if name.startswith("before/") else ROOT / name
    data = path.read_bytes()
    out[name] = {
        "sha256": hashlib.sha256(data).hexdigest(),
        "matches": [
            {"line": i, "text": line}
            for i, line in enumerate(data.decode("utf-8").splitlines(), 1)
            if any(needle in line for needle in needles)
        ],
    }
print(json.dumps(out, ensure_ascii=False, indent=2))
