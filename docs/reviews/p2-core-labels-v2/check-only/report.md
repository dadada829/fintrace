# P2 统一评测实测记录

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-03T09:33:03.110391+00:00 | `291b0955dfaf613369f8fc8d8691d5bbbe018b9a` | manifest `bbeed9de93862bae59c77d04cb230eb7bb2429e1f8da65fdb826fc5e0f411922` | validated_only |

## 同次候选与完整汇总

复跑命令：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-gold-v1-revision-2.json --approval docs/reviews/p2-core-labels-v2/approval.json --check-only --out-dir docs/reviews/p2-core-labels-v2/check-only`

```json
{
  "status": "validated_only",
  "readiness": [],
  "documents": 20,
  "facts": 781,
  "environment": {
    "started_at": "2026-10-03T09:33:03.110391+00:00",
    "command": "'C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-full\\Scripts\\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-gold-v1-revision-2.json --approval docs/reviews/p2-core-labels-v2/approval.json --check-only --out-dir docs/reviews/p2-core-labels-v2/check-only",
    "git_head": "291b0955dfaf613369f8fc8d8691d5bbbe018b9a",
    "production_sha256": "6a6510050bc8516c78802d6d2fa0ae70f8878dd4b007b48cdaf8241077ec4cc5",
    "evaluator_sha256": "0e968e0100bb77b62d327b710824b0342a24e639e03477d73b821d74f990cedd",
    "python": "3.11.16",
    "platform": "Windows-10-10.0.26200-SP0",
    "packages": {
      "alembic": "1.20.0",
      "annotated-doc": "0.0.5",
      "annotated-types": "0.8.0",
      "antlr4-python3-runtime": "4.9.3",
      "anyio": "4.15.1",
      "ast_serialize": "0.11.2",
      "asyncpg": "0.31.0",
      "certifi": "2026.7.22",
      "cfgv": "3.5.0",
      "charset-normalizer": "3.5.1",
      "click": "8.5.0",
      "colorama": "0.4.6",
      "colorlog": "6.12.0",
      "coverage": "7.16.2",
      "distlib": "0.4.3",
      "fastapi": "0.142.1",
      "filelock": "4.0.7",
      "fintrace-backend": "0.1.0",
      "flatbuffers": "25.12.19",
      "greenlet": "3.5.6",
      "h11": "0.16.0",
      "httpcore": "1.0.9",
      "httptools": "0.8.0",
      "httpx": "0.28.1",
      "identify": "2.6.20",
      "idna": "3.20",
      "iniconfig": "2.3.0",
      "librt": "0.16.0",
      "Mako": "1.4.3",
      "MarkupSafe": "3.0.3",
      "mypy": "2.3.1",
      "mypy_extensions": "1.1.0",
      "nodeenv": "1.11.0",
      "numpy": "2.2.6",
      "omegaconf": "2.3.1",
      "onnxruntime": "1.30.0",
      "opencv-python": "5.0.0.93",
      "opentelemetry-api": "1.45.0",
      "packaging": "26.3",
      "pathspec": "1.1.1",
      "pgvector": "0.5.0",
      "pillow": "12.3.0",
      "platformdirs": "4.12.2",
      "pluggy": "1.6.0",
      "pre_commit": "4.6.2",
      "protobuf": "7.36.2",
      "psycopg": "3.3.6",
      "psycopg-binary": "3.3.6",
      "pyclipper": "1.4.0",
      "pydantic": "2.13.5",
      "pydantic_core": "2.46.5",
      "pydantic-settings": "2.15.0",
      "Pygments": "2.21.0",
      "pymupdf": "1.28.2",
      "pytest": "9.1.1",
      "pytest-asyncio": "1.4.0",
      "pytest-cov": "7.1.0",
      "python-discovery": "1.6.1",
      "python-dotenv": "1.2.3",
      "python-multipart": "0.0.32",
      "PyYAML": "6.0.3",
      "rapidocr": "3.9.2",
      "redis": "8.1.0",
      "requests": "2.34.2",
      "ruff": "0.16.9",
      "shapely": "2.1.2",
      "six": "1.17.0",
      "SQLAlchemy": "2.0.54",
      "starlette": "1.7.0",
      "tqdm": "4.70.1",
      "types-PyYAML": "6.0.12.20260906",
      "typing_extensions": "4.16.0",
      "typing-inspection": "0.4.4",
      "tzdata": "2026.4",
      "urllib3": "2.8.0",
      "uv": "0.12.21",
      "uvicorn": "0.54.0",
      "virtualenv": "21.14.1",
      "watchfiles": "1.3.0",
      "websockets": "17.1"
    },
    "options": {
      "check_only": true,
      "llm_enabled": false
    },
    "manifest_sha256": "bbeed9de93862bae59c77d04cb230eb7bb2429e1f8da65fdb826fc5e0f411922",
    "approval_sha256": "88a0b0f04b49d1a15aecb02b7e592da7c7969dfcb6aaf2701f40a1410829cd78"
  }
}
```

## 逐事实结果

| case | 文档 | 状态 | gold | 实际 | 原因 |
|---|---|---|---|---|---|

## 真库提交、重放与回滚

```json
{
  "documents": null,
  "rollback_counts": null
}
```

## 原始硬门输出

