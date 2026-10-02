# P1 整体关闭原始输出分卷

这些 Markdown 保存本轮汇总前所有运行的完整 stdout，包括失败和超长 pytest 参数 ID。
分卷文件小于仓库 2 MiB 限制。内容按 JSON 字符串编码，行尾空白、换行和超长行均可无损还原。
[manifest.json](./manifest.json) 保存每次运行的命令、时间、退出码、stdout SHA-256、所属分卷，
以及整份原记录 SHA-256。[initial-state.md](./initial-state.md) 是原始页首现场快照，
其中“待实现”等状态仅代表开始时点；当前结论以[整体验收记录](../2026-09-30-p1-full-closure.md)为准。

在仓库根目录运行以下 Python，可核验每卷和每次 stdout；解码时不能 `strip()` 原始文本。

```python
import hashlib
import json
from pathlib import Path

root = Path("docs/reviews/p1-full-closure-raw")
manifest = json.loads((root / "manifest.json").read_bytes())
outputs = {run["id"]: [] for run in manifest["runs"]}
for part in manifest["parts"]:
    data = (root / part["path"]).read_bytes()
    assert hashlib.sha256(data).hexdigest() == part["sha256"]
    payload = data.decode("utf-8").split("```jsonl\n", 1)[1].rsplit("```\n", 1)[0]
    for line in payload.splitlines():
        item = json.loads(line)
        outputs[item["run_id"]].append(item["text"])
for run in manifest["runs"]:
    stdout = "".join(outputs[run["id"]]).encode("utf-8")
    assert hashlib.sha256(stdout).hexdigest() == run["stdout_sha256"]
```

`run_id` 按原追加顺序编号；有些长运行晚于短运行结束，因此时间并非按开始顺序排列。
最终整理和文档自检输出直接附在整体验收记录末尾，不回写原始分卷。
