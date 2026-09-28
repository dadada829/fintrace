"""实际配置的 LLM × MSFT 原表快照；仅验证服务与结构化通道，不当作抽取准确率。"""

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config.manager import ConfigManager  # noqa: E402
from app.facts.llm_extractor import extract_table_llm  # noqa: E402
from app.facts.models import Scope  # noqa: E402
from app.ingest.models import StatementKind, TableData  # noqa: E402
from app.ingest.quality import compute_quality  # noqa: E402
from app.llm.client import LLMClient  # noqa: E402


async def main() -> int:
    config = ConfigManager()
    client = LLMClient(
        base_url=config.llm_base_url,
        api_key=config.llm_api_key,
        model=config.llm_model,
        timeout_s=config.file.llm.timeout_s,
    )
    raw = json.loads(
        (ROOT / "backend/tests/fixtures/p2/msft-10k-tables.json").read_text(encoding="utf-8")
    )[0]
    table = TableData(
        grid=raw["grid"],
        header_rows=raw["header_rows"],
        ordinal=23,
        statement_kind=StatementKind.INCOME_STATEMENT,
        unit="million",
        scale=1_000_000,
        currency="USD",
        cell_concepts={
            tuple(map(int, k.split(","))): v for k, v in raw.get("cell_concepts", {}).items()
        },
        cell_periods={
            tuple(map(int, k.split(","))): tuple(v) for k, v in raw["cell_periods"].items()
        },
    )
    table.quality = compute_quality(table)
    try:
        candidates, gaps = await extract_table_llm(table, scope=Scope.CONSOLIDATED, client=client)
        print("LLM 原表回读候选:", len(candidates), "缺口:", [gap.reason for gap in gaps])
        print(
            "原格净利润是否回读一致:",
            any(c.metric_code == "net_income" and str(c.value) == "101832" for c in candidates),
        )
        # 缺证据的模型建议被拒收属于防线触发；通过要求保留候选均回读一致。
        grounded = all(
            str(c.value) == table.grid[c.source_cell[0]][c.source_cell[1]].replace(",", "")
            for c in candidates
        )
        print("全部接纳候选原格回读一致:", grounded)
        return int(not candidates or not grounded)
    finally:
        await client.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
