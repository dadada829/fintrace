"""从已下载的硅基流动官方公开价格页提取本轮两个精确模型 ID。"""

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

root = Path(__file__).resolve().parent
raw = (root / "siliconflow-pricing.html").read_bytes()
html = raw.decode("utf-8").replace('\\"', '"')
models = []
for model in ("BAAI/bge-m3", "Qwen/Qwen3-Reranker-8B"):
    found = None
    for hit in re.finditer('"modelName":"' + re.escape(model) + '"', html):
        end = html.find('"modelName":', hit.end())
        block = html[hit.start():end if end >= 0 else None]
        price = re.search(r'"price":"([0-9.]+)"', block)
        unit = re.search(r'"priceUnit":"([^"]+)"', block)
        currency = re.search(r'"currency":"([^"]+)"', block)
        if price and unit and currency:
            found = {"model": model, "price": price[1], "unit": unit[1], "currency": currency[1]}
            break
    if found is None:
        raise ValueError("official_model_price_not_found: " + model)
    models.append(found)
result = {
    "schema_version": "p3-hybrid-model-public-prices-v1",
    "source_url": "https://www.siliconflow.cn/pricing",
    "checked_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
    "source_html_sha256": hashlib.sha256(raw).hexdigest(),
    "pricing_scope": "public_list_price_not_account_invoice",
    "models": models,
    "external_model_calls": 0,
}
(root / "pricing-reference.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result))
