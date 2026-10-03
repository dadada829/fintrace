# P2 统一评测实测记录

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-03T04:27:17.842126+00:00 | `8c6f6c9149f46f2f7aa84f391dbb34edd0b9671c` | manifest `fc4463a0b5424d324c4c3c9d7c80eb4279b6e3777120ff65f620779a2f1fb641` | incomplete |

## 同次候选与完整汇总

复跑命令：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-data-pilot-v2.json --out-dir backend/var/p2-data/expanded-evaluation-v2`

```json
{
  "schema_version": "p2-evaluation-v1",
  "dataset_id": "p2-data-pilot-v2",
  "status": "incomplete",
  "metrics": {
    "counts": {
      "match": 166,
      "mismatch": 0,
      "no_data": 0,
      "unscored": 0
    },
    "returned_precision": [
      166,
      166
    ],
    "coverage": [
      166,
      166
    ],
    "end_to_end_exact": [
      166,
      166
    ]
  },
  "slices": {
    "document_id": {
      "ashare-000001-2024": {
        "counts": {
          "match": 40,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          40,
          40
        ],
        "coverage": [
          40,
          40
        ],
        "end_to_end_exact": [
          40,
          40
        ]
      },
      "ashare-600519-2024": {
        "counts": {
          "match": 70,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          70,
          70
        ],
        "coverage": [
          70,
          70
        ],
        "end_to_end_exact": [
          70,
          70
        ]
      },
      "ashare-601318-2024": {
        "counts": {
          "match": 50,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          50,
          50
        ],
        "coverage": [
          50,
          50
        ],
        "end_to_end_exact": [
          50,
          50
        ]
      },
      "msft-2025": {
        "counts": {
          "match": 6,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          6,
          6
        ],
        "coverage": [
          6,
          6
        ],
        "end_to_end_exact": [
          6,
          6
        ]
      }
    },
    "market": {
      "A_SHARE": {
        "counts": {
          "match": 160,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          160,
          160
        ],
        "coverage": [
          160,
          160
        ],
        "end_to_end_exact": [
          160,
          160
        ]
      },
      "SEC": {
        "counts": {
          "match": 6,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          6,
          6
        ],
        "coverage": [
          6,
          6
        ],
        "end_to_end_exact": [
          6,
          6
        ]
      }
    },
    "split": {
      "development": {
        "counts": {
          "match": 166,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          166,
          166
        ],
        "coverage": [
          166,
          166
        ],
        "end_to_end_exact": [
          166,
          166
        ]
      }
    }
  },
  "checks": {
    "returned_precision": true,
    "coverage": true,
    "end_to_end_exact": true,
    "market_slices": true,
    "serious_errors_zero": true,
    "runtime_gates": true
  },
  "official_within_tolerance": [
    6,
    6
  ],
  "readiness": [
    "试运行集不能关闭 P2",
    "缺少绑定 manifest SHA256 的人工审批",
    "核心集须有 SEC/A股各10份年报",
    "可评分事实不足400条或有文档不足20条",
    "文档级未见 holdout 不足20%",
    "官方双来源可比较事实不足100条（辅助来源不计入）"
  ],
  "serious_errors": [],
  "environment": {
    "started_at": "2026-10-03T04:27:17.842126+00:00",
    "command": "'C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-full\\Scripts\\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-data-pilot-v2.json --out-dir backend/var/p2-data/expanded-evaluation-v2",
    "git_head": "8c6f6c9149f46f2f7aa84f391dbb34edd0b9671c",
    "production_sha256": "f47fb427be3355c213455eafba2df621c537bf981956d35edec7413f5e4a0cd4",
    "evaluator_sha256": "4b89f1322308c902090484d15d94ebfff1e9d55755e52c0478616a52ae38eac8",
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
      "check_only": false,
      "llm_enabled": false
    },
    "manifest_sha256": "fc4463a0b5424d324c4c3c9d7c80eb4279b6e3777120ff65f620779a2f1fb641",
    "approval_sha256": null
  }
}
```

## 逐事实结果

| case | 文档 | 状态 | gold | 实际 | 原因 |
|---|---|---|---|---|---|
| msft-total_assets-2025 | msft-2025 | match | 619003 | 619003 | None |
| msft-total_assets-2024 | msft-2025 | match | 512163 | 512163 | None |
| msft-total_liabilities-2025 | msft-2025 | match | 275524 | 275524 | None |
| msft-total_liabilities-2024 | msft-2025 | match | 243686 | 243686 | None |
| msft-total_equity-2025 | msft-2025 | match | 343479 | 343479 | None |
| msft-total_equity-2024 | msft-2025 | match | 268477 | 268477 | None |
| ashare-000001-legacy-000 | ashare-000001-2024 | match | 9814 | 9814 | None |
| ashare-000001-legacy-001 | ashare-000001-2024 | match | 6622 | 6622 | None |
| ashare-000001-legacy-002 | ashare-000001-2024 | match | 7568 | 7568 | None |
| ashare-000001-legacy-003 | ashare-000001-2024 | match | 45757 | 45757 | None |
| ashare-000001-legacy-004 | ashare-000001-2024 | match | 50231 | 50231 | None |
| ashare-000001-legacy-005 | ashare-000001-2024 | match | 5587116 | 5587116 | None |
| ashare-000001-legacy-006 | ashare-000001-2024 | match | 3458287 | 3458287 | None |
| ashare-000001-legacy-007 | ashare-000001-2024 | match | 5114788 | 5114788 | None |
| ashare-000001-legacy-008 | ashare-000001-2024 | match | 80761 | 80761 | None |
| ashare-000001-legacy-009 | ashare-000001-2024 | match | 2264 | 2264 | None |
| ashare-000001-legacy-010 | ashare-000001-2024 | match | 221255 | 221255 | None |
| ashare-000001-legacy-011 | ashare-000001-2024 | match | 35042 | 35042 | None |
| ashare-000001-legacy-012 | ashare-000001-2024 | match | 29430 | 29430 | None |
| ashare-000001-legacy-013 | ashare-000001-2024 | match | 16054 | 16054 | None |
| ashare-000001-legacy-014 | ashare-000001-2024 | match | 234 | 234 | None |
| ashare-000001-legacy-015 | ashare-000001-2024 | match | 57928 | 57928 | None |
| ashare-000001-legacy-016 | ashare-000001-2024 | match | 57718 | 57718 | None |
| ashare-000001-legacy-017 | ashare-000001-2024 | match | 46455 | 46455 | None |
| ashare-000001-legacy-018 | ashare-000001-2024 | match | 92461 | 92461 | None |
| ashare-000001-legacy-019 | ashare-000001-2024 | match | 1485 | 1485 | None |
| ashare-000001-legacy-021 | ashare-000001-2024 | match | 8634 | 8634 | None |
| ashare-000001-legacy-022 | ashare-000001-2024 | match | 6238 | 6238 | None |
| ashare-000001-legacy-023 | ashare-000001-2024 | match | 7568 | 7568 | None |
| ashare-000001-legacy-024 | ashare-000001-2024 | match | 52329 | 52329 | None |
| ashare-000001-legacy-025 | ashare-000001-2024 | match | 18962 | 18962 | None |
| ashare-000001-legacy-026 | ashare-000001-2024 | match | 5769270 | 5769270 | None |
| ashare-000001-legacy-027 | ashare-000001-2024 | match | 3592313 | 3592313 | None |
| ashare-000001-legacy-028 | ashare-000001-2024 | match | 5274428 | 5274428 | None |
| ashare-000001-legacy-029 | ashare-000001-2024 | match | 80713 | 80713 | None |
| ashare-000001-legacy-030 | ashare-000001-2024 | match | 2127 | 2127 | None |
| ashare-000001-legacy-031 | ashare-000001-2024 | match | 243605 | 243605 | None |
| ashare-000001-legacy-032 | ashare-000001-2024 | match | 27844 | 27844 | None |
| ashare-000001-legacy-033 | ashare-000001-2024 | match | 24112 | 24112 | None |
| ashare-000001-legacy-034 | ashare-000001-2024 | match | 24604 | 24604 | None |
| ashare-000001-legacy-035 | ashare-000001-2024 | match | 178 | 178 | None |
| ashare-000001-legacy-036 | ashare-000001-2024 | match | 55206 | 55206 | None |
| ashare-000001-legacy-037 | ashare-000001-2024 | match | 54738 | 54738 | None |
| ashare-000001-legacy-038 | ashare-000001-2024 | match | 44508 | 44508 | None |
| ashare-000001-legacy-039 | ashare-000001-2024 | match | 63336 | 63336 | None |
| ashare-000001-legacy-040 | ashare-000001-2024 | match | 1183 | 1183 | None |
| ashare-600519-legacy-042 | ashare-600519-2024 | match | 69070136376.12 | 69070136376.12 | None |
| ashare-600519-legacy-043 | ashare-600519-2024 | match | 27502107.30 | 27502107.30 | None |
| ashare-600519-legacy-044 | ashare-600519-2024 | match | 46435185061.53 | 46435185061.53 | None |
| ashare-600519-legacy-045 | ashare-600519-2024 | match | 71403906.57 | 71403906.57 | None |
| ashare-600519-legacy-046 | ashare-600519-2024 | match | 225172517821.28 | 225172517821.28 | None |
| ashare-600519-legacy-047 | ashare-600519-2024 | match | 19909280655.97 | 19909280655.97 | None |
| ashare-600519-legacy-048 | ashare-600519-2024 | match | 8572267313.84 | 8572267313.84 | None |
| ashare-600519-legacy-049 | ashare-600519-2024 | match | 4645887425.10 | 4645887425.10 | None |
| ashare-600519-legacy-050 | ashare-600519-2024 | match | 47527142270.97 | 47527142270.97 | None |
| ashare-600519-legacy-051 | ashare-600519-2024 | match | 272699660092.25 | 272699660092.25 | None |
| ashare-600519-legacy-052 | ashare-600519-2024 | match | 3093091103.67 | 3093091103.67 | None |
| ashare-600519-legacy-053 | ashare-600519-2024 | match | 14125755802.29 | 14125755802.29 | None |
| ashare-600519-legacy-054 | ashare-600519-2024 | match | 5213133685.87 | 5213133685.87 | None |
| ashare-600519-legacy-055 | ashare-600519-2024 | match | 48697611501.20 | 48697611501.20 | None |
| ashare-600519-legacy-056 | ashare-600519-2024 | match | 78943062.19 | 78943062.19 | None |
| ashare-600519-legacy-057 | ashare-600519-2024 | match | 345579296.23 | 345579296.23 | None |
| ashare-600519-legacy-058 | ashare-600519-2024 | match | 49043190797.43 | 49043190797.43 | None |
| ashare-600519-legacy-059 | ashare-600519-2024 | match | 1374964415.72 | 1374964415.72 | None |
| ashare-600519-legacy-060 | ashare-600519-2024 | match | -6061727.51 | -6061727.51 | None |
| ashare-600519-legacy-061 | ashare-600519-2024 | match | 172983178300.09 | 172983178300.09 | None |
| ashare-600519-legacy-062 | ashare-600519-2024 | match | 7987897687.39 | 7987897687.39 | None |
| ashare-600519-legacy-063 | ashare-600519-2024 | match | 223656469294.82 | 223656469294.82 | None |
| ashare-600519-legacy-064 | ashare-600519-2024 | match | 150560330316.45 | 150560330316.45 | None |
| ashare-600519-legacy-065 | ashare-600519-2024 | match | 147693604994.14 | 147693604994.14 | None |
| ashare-600519-legacy-066 | ashare-600519-2024 | match | 11867273851.78 | 11867273851.78 | None |
| ashare-600519-legacy-067 | ashare-600519-2024 | match | 4648613585.82 | 4648613585.82 | None |
| ashare-600519-legacy-068 | ashare-600519-2024 | match | 9729389252.31 | 9729389252.31 | None |
| ashare-600519-legacy-069 | ashare-600519-2024 | match | 157371873.01 | 157371873.01 | None |
| ashare-600519-legacy-070 | ashare-600519-2024 | match | 103708655208.38 | 103708655208.38 | None |
| ashare-600519-legacy-071 | ashare-600519-2024 | match | 103662553689.81 | 103662553689.81 | None |
| ashare-600519-legacy-072 | ashare-600519-2024 | match | 77521476277.80 | 77521476277.80 | None |
| ashare-600519-legacy-073 | ashare-600519-2024 | match | 66593247721.09 | 66593247721.09 | None |
| ashare-600519-legacy-074 | ashare-600519-2024 | match | -9724414015.16 | -9724414015.16 | None |
| ashare-600519-legacy-075 | ashare-600519-2024 | match | 58754786730.01 | 58754786730.01 | None |
| ashare-600519-legacy-076 | ashare-600519-2024 | match | -58889101991.94 | -58889101991.94 | None |
| ashare-600519-legacy-077 | ashare-600519-2024 | match | 59295822956.89 | 59295822956.89 | None |
| ashare-600519-legacy-078 | ashare-600519-2024 | match | 29955673.47 | 29955673.47 | None |
| ashare-600519-legacy-079 | ashare-600519-2024 | match | 54343285157.47 | 54343285157.47 | None |
| ashare-600519-legacy-080 | ashare-600519-2024 | match | 160176582.69 | 160176582.69 | None |
| ashare-600519-legacy-081 | ashare-600519-2024 | match | 251726674636.66 | 251726674636.66 | None |
| ashare-600519-legacy-082 | ashare-600519-2024 | match | 21871446747.14 | 21871446747.14 | None |
| ashare-600519-legacy-083 | ashare-600519-2024 | match | 8850205831.00 | 8850205831.00 | None |
| ashare-600519-legacy-084 | ashare-600519-2024 | match | 5520006868.83 | 5520006868.83 | None |
| ashare-600519-legacy-085 | ashare-600519-2024 | match | 47217905282.04 | 47217905282.04 | None |
| ashare-600519-legacy-086 | ashare-600519-2024 | match | 298944579918.70 | 298944579918.70 | None |
| ashare-600519-legacy-087 | ashare-600519-2024 | match | 3514969230.31 | 3514969230.31 | None |
| ashare-600519-legacy-088 | ashare-600519-2024 | match | 9592453014.66 | 9592453014.66 | None |
| ashare-600519-legacy-089 | ashare-600519-2024 | match | 5429006700.86 | 5429006700.86 | None |
| ashare-600519-legacy-090 | ashare-600519-2024 | match | 56515990618.96 | 56515990618.96 | None |
| ashare-600519-legacy-091 | ashare-600519-2024 | match | 103367763.38 | 103367763.38 | None |
| ashare-600519-legacy-092 | ashare-600519-2024 | match | 417274179.14 | 417274179.14 | None |
| ashare-600519-legacy-093 | ashare-600519-2024 | match | 56933264798.10 | 56933264798.10 | None |
| ashare-600519-legacy-094 | ashare-600519-2024 | match | 1374964415.72 | 1374964415.72 | None |
| ashare-600519-legacy-095 | ashare-600519-2024 | match | -9916224.69 | -9916224.69 | None |
| ashare-600519-legacy-096 | ashare-600519-2024 | match | 182787415205.05 | 182787415205.05 | None |
| ashare-600519-legacy-097 | ashare-600519-2024 | match | 8905330721.13 | 8905330721.13 | None |
| ashare-600519-legacy-098 | ashare-600519-2024 | match | 242011315120.60 | 242011315120.60 | None |
| ashare-600519-legacy-099 | ashare-600519-2024 | match | 174144069958.25 | 174144069958.25 | None |
| ashare-600519-legacy-100 | ashare-600519-2024 | match | 170899152276.34 | 170899152276.34 | None |
| ashare-600519-legacy-101 | ashare-600519-2024 | match | 13789482367.98 | 13789482367.98 | None |
| ashare-600519-legacy-102 | ashare-600519-2024 | match | 5639300059.49 | 5639300059.49 | None |
| ashare-600519-legacy-103 | ashare-600519-2024 | match | 9315650060.38 | 9315650060.38 | None |
| ashare-600519-legacy-104 | ashare-600519-2024 | match | 218375472.87 | 218375472.87 | None |
| ashare-600519-legacy-105 | ashare-600519-2024 | match | 119688579453.23 | 119688579453.23 | None |
| ashare-600519-legacy-106 | ashare-600519-2024 | match | 119638578194.46 | 119638578194.46 | None |
| ashare-600519-legacy-107 | ashare-600519-2024 | match | 89334728025.90 | 89334728025.90 | None |
| ashare-600519-legacy-108 | ashare-600519-2024 | match | 92463692168.43 | 92463692168.43 | None |
| ashare-600519-legacy-109 | ashare-600519-2024 | match | -1785202630.71 | -1785202630.71 | None |
| ashare-600519-legacy-110 | ashare-600519-2024 | match | 70951027702.94 | 70951027702.94 | None |
| ashare-600519-legacy-111 | ashare-600519-2024 | match | -71067506484.81 | -71067506484.81 | None |
| ashare-601318-legacy-112 | ashare-601318-2024 | match | 577212 | 577212 | None |
| ashare-601318-legacy-113 | ashare-601318-2024 | match | 44116 | 44116 | None |
| ashare-601318-legacy-114 | ashare-601318-2024 | match | 47412 | 47412 | None |
| ashare-601318-legacy-115 | ashare-601318-2024 | match | 32613 | 32613 | None |
| ashare-601318-legacy-116 | ashare-601318-2024 | match | 101337 | 101337 | None |
| ashare-601318-legacy-117 | ashare-601318-2024 | match | 11583417 | 11583417 | None |
| ashare-601318-legacy-118 | ashare-601318-2024 | match | 93322 | 93322 | None |
| ashare-601318-legacy-119 | ashare-601318-2024 | match | 8858 | 8858 | None |
| ashare-601318-legacy-120 | ashare-601318-2024 | match | 3418155 | 3418155 | None |
| ashare-601318-legacy-121 | ashare-601318-2024 | match | 14148 | 14148 | None |
| ashare-601318-legacy-122 | ashare-601318-2024 | match | 10354453 | 10354453 | None |
| ashare-601318-legacy-123 | ashare-601318-2024 | match | 134606 | 134606 | None |
| ashare-601318-legacy-124 | ashare-601318-2024 | match | 621723 | 621723 | None |
| ashare-601318-legacy-125 | ashare-601318-2024 | match | 329953 | 329953 | None |
| ashare-601318-legacy-126 | ashare-601318-2024 | match | 1228964 | 1228964 | None |
| ashare-601318-legacy-127 | ashare-601318-2024 | match | 36891 | 36891 | None |
| ashare-601318-legacy-128 | ashare-601318-2024 | match | 2560 | 2560 | None |
| ashare-601318-legacy-129 | ashare-601318-2024 | match | 120853 | 120853 | None |
| ashare-601318-legacy-130 | ashare-601318-2024 | match | 120117 | 120117 | None |
| ashare-601318-legacy-131 | ashare-601318-2024 | match | 109274 | 109274 | None |
| ashare-601318-legacy-132 | ashare-601318-2024 | match | 85665 | 85665 | None |
| ashare-601318-legacy-133 | ashare-601318-2024 | match | 4.84 | 4.84 | None |
| ashare-601318-legacy-134 | ashare-601318-2024 | match | 4.74 | 4.74 | None |
| ashare-601318-legacy-135 | ashare-601318-2024 | match | 360403 | 360403 | None |
| ashare-601318-legacy-136 | ashare-601318-2024 | match | 1924 | 1924 | None |
| ashare-601318-legacy-137 | ashare-601318-2024 | match | 683433 | 683433 | None |
| ashare-601318-legacy-138 | ashare-601318-2024 | match | 43539 | 43539 | None |
| ashare-601318-legacy-139 | ashare-601318-2024 | match | 46277 | 46277 | None |
| ashare-601318-legacy-140 | ashare-601318-2024 | match | 31387 | 31387 | None |
| ashare-601318-legacy-141 | ashare-601318-2024 | match | 122012 | 122012 | None |
| ashare-601318-legacy-142 | ashare-601318-2024 | match | 12957827 | 12957827 | None |
| ashare-601318-legacy-143 | ashare-601318-2024 | match | 95662 | 95662 | None |
| ashare-601318-legacy-144 | ashare-601318-2024 | match | 6871 | 6871 | None |
| ashare-601318-legacy-145 | ashare-601318-2024 | match | 3541448 | 3541448 | None |
| ashare-601318-legacy-146 | ashare-601318-2024 | match | 13977 | 13977 | None |
| ashare-601318-legacy-147 | ashare-601318-2024 | match | 11653115 | 11653115 | None |
| ashare-601318-legacy-148 | ashare-601318-2024 | match | 121204 | 121204 | None |
| ashare-601318-legacy-149 | ashare-601318-2024 | match | 693470 | 693470 | None |
| ashare-601318-legacy-150 | ashare-601318-2024 | match | 376112 | 376112 | None |
| ashare-601318-legacy-151 | ashare-601318-2024 | match | 1304712 | 1304712 | None |
| ashare-601318-legacy-152 | ashare-601318-2024 | match | 83613 | 83613 | None |
| ashare-601318-legacy-153 | ashare-601318-2024 | match | 2021 | 2021 | None |
| ashare-601318-legacy-154 | ashare-601318-2024 | match | 171649 | 171649 | None |
| ashare-601318-legacy-155 | ashare-601318-2024 | match | 170495 | 170495 | None |
| ashare-601318-legacy-156 | ashare-601318-2024 | match | 146733 | 146733 | None |
| ashare-601318-legacy-157 | ashare-601318-2024 | match | 126607 | 126607 | None |
| ashare-601318-legacy-158 | ashare-601318-2024 | match | 7.16 | 7.16 | None |
| ashare-601318-legacy-159 | ashare-601318-2024 | match | 6.99 | 6.99 | None |
| ashare-601318-legacy-160 | ashare-601318-2024 | match | 382474 | 382474 | None |
| ashare-601318-legacy-161 | ashare-601318-2024 | match | 1399 | 1399 | None |

## 真库提交、重放与回滚

```json
{
  "documents": [
    {
      "document_id": "msft-2025",
      "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5",
      "pages": 1,
      "tables": 83,
      "active_facts": 75,
      "commit": {
        "written": 75,
        "superseded": 0,
        "rejected_conflicts": 2,
        "duplicates": 0,
        "gaps": 1,
        "unresolved_cells": 0,
        "conflict_details": [
          "net_income 2024-06-30 'Net income'：同批已有同口径事实（值 88136 ≠ 88308），保留先到者",
          "net_income 2023-06-30 'Net income'：同批已有同口径事实（值 72361 ≠ 71383），保留先到者"
        ],
        "duplicate_details": []
      },
      "extraction_gaps_written": 144,
      "gap_rows": 145,
      "accounted_gap_rows": 145,
      "replay_delta": {
        "documents": 0,
        "pages": 0,
        "blocks": 0,
        "tables": 0,
        "table_cells": 0,
        "chunks": 0,
        "entities": 0,
        "facts": 0,
        "fact_gaps": 0,
        "metric_dict": 0,
        "xbrl_facts": 0
      },
      "replay": {
        "written": 0,
        "superseded": 0,
        "rejected_conflicts": 2,
        "duplicates": 75,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "operating_income 2025-12-31 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 'Operating income'：库内已有同值事实，保留先到者",
          "net_income 2025-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者",
          "diluted_eps 2025-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "total_revenue 2025-06-30 'Total revenue'：库内已有同值事实，保留先到者",
          "total_revenue 2024-06-30 'Total revenue'：库内已有同值事实，保留先到者",
          "total_revenue 2023-06-30 'Total revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2025-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者",
          "research_and_development 2025-06-30 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2024-06-30 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2023-06-30 'Research and development'：库内已有同值事实，保留先到者",
          "marketing 2025-06-30 'Sales and marketing'：库内已有同值事实，保留先到者",
          "marketing 2024-06-30 'Sales and marketing'：库内已有同值事实，保留先到者",
          "marketing 2023-06-30 'Sales and marketing'：库内已有同值事实，保留先到者",
          "general_and_administrative 2025-06-30 'General and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-06-30 'General and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-06-30 'General and administrative'：库内已有同值事实，保留先到者",
          "operating_income 2025-06-30 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2024-06-30 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2023-06-30 'Operating income'：库内已有同值事实，保留先到者",
          "income_tax_expense 2025-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "net_income 2025-06-30 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2024-06-30 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2023-06-30 'Net income'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2025-06-30 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-06-30 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "short_term_investments 2025-06-30 'Short-term investments'：库内已有同值事实，保留先到者",
          "short_term_investments 2024-06-30 'Short-term investments'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2025-06-30 'Accounts receivable, net of allowance for doubtful accounts of $944 and $830'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-06-30 'Accounts receivable, net of allowance for doubtful accounts of $944 and $830'：库内已有同值事实，保留先到者",
          "inventories 2025-06-30 'Inventories'：库内已有同值事实，保留先到者",
          "inventories 2024-06-30 'Inventories'：库内已有同值事实，保留先到者",
          "other_current_assets 2025-06-30 'Other current assets'：库内已有同值事实，保留先到者",
          "other_current_assets 2024-06-30 'Other current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2025-06-30 'Total current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-06-30 'Total current assets'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2025-06-30 'Property and equipment, net of accumulated depreciation of $93,653 and $76,421'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-06-30 'Property and equipment, net of accumulated depreciation of $93,653 and $76,421'：库内已有同值事实，保留先到者",
          "goodwill 2025-06-30 'Goodwill'：库内已有同值事实，保留先到者",
          "goodwill 2024-06-30 'Goodwill'：库内已有同值事实，保留先到者",
          "intangible_assets 2025-06-30 'Intangible assets, net'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-06-30 'Intangible assets, net'：库内已有同值事实，保留先到者",
          "total_assets 2025-06-30 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-06-30 'Total assets'：库内已有同值事实，保留先到者",
          "accounts_payable 2025-06-30 'Accounts payable'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-06-30 'Accounts payable'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2025-06-30 'Total current liabilities'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-06-30 'Total current liabilities'：库内已有同值事实，保留先到者",
          "long_term_debt 2025-06-30 'Long-term debt'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-06-30 'Long-term debt'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2025-06-30 'Other long-term liabilities'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2024-06-30 'Other long-term liabilities'：库内已有同值事实，保留先到者",
          "total_liabilities 2025-06-30 'Total liabilities'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-06-30 'Total liabilities'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2025-06-30 'Common stock and paid-in capital - shares authorized 24,000; outstanding 7,434 and 7,434'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-06-30 'Common stock and paid-in capital - shares authorized 24,000; outstanding 7,434 and 7,434'：库内已有同值事实，保留先到者",
          "retained_earnings 2025-06-30 'Retained earnings'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-06-30 'Retained earnings'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2025-06-30 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-06-30 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "total_equity 2025-06-30 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2024-06-30 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2025-06-30 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-06-30 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者",
          "diluted_eps 2024-06-30 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-06-30 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2025-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "ashare-000001-2024",
      "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1",
      "pages": 296,
      "tables": 415,
      "active_facts": 100,
      "commit": {
        "written": 100,
        "superseded": 0,
        "rejected_conflicts": 0,
        "duplicates": 4,
        "gaps": 8,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": [
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者"
        ]
      },
      "extraction_gaps_written": 735,
      "gap_rows": 743,
      "accounted_gap_rows": 743,
      "replay_delta": {
        "documents": 0,
        "pages": 0,
        "blocks": 0,
        "tables": 0,
        "table_cells": 0,
        "chunks": 0,
        "entities": 0,
        "facts": 0,
        "fact_gaps": 0,
        "metric_dict": 0,
        "xbrl_facts": 0
      },
      "replay": {
        "written": 0,
        "superseded": 0,
        "rejected_conflicts": 0,
        "duplicates": 104,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": [
          "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "goodwill 2024-12-31 '商誉'：库内已有同值事实，保留先到者",
          "goodwill 2023-12-31 '商誉'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "other_assets 2024-12-31 '其他资产'：库内已有同值事实，保留先到者",
          "other_assets 2023-12-31 '其他资产'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "deposits 2024-12-31 '吸收存款'：库内已有同值事实，保留先到者",
          "deposits 2023-12-31 '吸收存款'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2023-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "goodwill 2024-12-31 '商誉'：库内已有同值事实，保留先到者",
          "goodwill 2023-12-31 '商誉'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "other_assets 2024-12-31 '其他资产'：库内已有同值事实，保留先到者",
          "other_assets 2023-12-31 '其他资产'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "deposits 2024-12-31 '吸收存款'：库内已有同值事实，保留先到者",
          "deposits 2023-12-31 '吸收存款'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2023-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 '利息支出'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 '利息支出'：库内已有同值事实，保留先到者",
          "fee_commission_income 2024-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者",
          "fee_commission_income 2023-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者",
          "fee_commission_expense 2024-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者",
          "fee_commission_expense 2023-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者",
          "net_fee_commission_income 2024-12-31 '手续费及佣金净收入'：库内已有同值事实，保留先到者",
          "net_fee_commission_income 2023-12-31 '手续费及佣金净收入'：库内已有同值事实，保留先到者",
          "investment_income 2024-12-31 '投资收益'：库内已有同值事实，保留先到者",
          "investment_income 2023-12-31 '投资收益'：库内已有同值事实，保留先到者",
          "other_income 2024-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "other_income 2023-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2024-12-31 '信用减值损失'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2023-12-31 '信用减值损失'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 '利息支出'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 '利息支出'：库内已有同值事实，保留先到者",
          "fee_commission_income 2024-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者",
          "fee_commission_income 2023-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者",
          "fee_commission_expense 2024-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者",
          "fee_commission_expense 2023-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者",
          "net_fee_commission_income 2024-12-31 '手续费及佣金净收入'：库内已有同值事实，保留先到者",
          "net_fee_commission_income 2023-12-31 '手续费及佣金净收入'：库内已有同值事实，保留先到者",
          "investment_income 2024-12-31 '投资收益'：库内已有同值事实，保留先到者",
          "investment_income 2023-12-31 '投资收益'：库内已有同值事实，保留先到者",
          "other_income 2024-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "other_income 2023-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2024-12-31 '信用减值损失'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2023-12-31 '信用减值损失'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "跨页续表合并：表265 → 表264，页[123]",
        "跨页续表合并：表267 → 表266，页[125]",
        "跨页续表合并：表269 → 表268，页[127]",
        "跨页续表合并：表271 → 表270，页[129]",
        "跨页续表合并：表277 → 表276，页[135]",
        "跨页续表合并：表278 → 表276，页[136]",
        "跨页续表合并：表280 → 表279，页[138]",
        "跨页续表合并：表281 → 表279，页[139]",
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "ashare-600519-2024",
      "sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30",
      "pages": 143,
      "tables": 367,
      "active_facts": 158,
      "commit": {
        "written": 158,
        "superseded": 0,
        "rejected_conflicts": 4,
        "duplicates": 0,
        "gaps": 3,
        "unresolved_cells": 0,
        "conflict_details": [
          "interest_expense 2024-12-31 '其中：利息费用'：同批已有同口径事实（值 105127802.03 ≠ 14474584.09），保留先到者",
          "interest_expense 2023-12-31 '其中：利息费用'：同批已有同口径事实（值 113500129.93 ≠ 12624628.35），保留先到者",
          "interest_income 2024-12-31 '利息收入'：同批已有同口径事实（值 3244917681.91 ≠ 1476991223.18），保留先到者",
          "interest_income 2023-12-31 '利息收入'：同批已有同口径事实（值 2866725322.31 ≠ 1942301920.98），保留先到者"
        ],
        "duplicate_details": []
      },
      "extraction_gaps_written": 527,
      "gap_rows": 530,
      "accounted_gap_rows": 530,
      "replay_delta": {
        "documents": 0,
        "pages": 0,
        "blocks": 0,
        "tables": 0,
        "table_cells": 0,
        "chunks": 0,
        "entities": 0,
        "facts": 0,
        "fact_gaps": 0,
        "metric_dict": 0,
        "xbrl_facts": 0
      },
      "replay": {
        "written": 0,
        "superseded": 0,
        "rejected_conflicts": 4,
        "duplicates": 158,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "interest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "other_receivables 2024-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "other_receivables 2023-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "inventories 2024-12-31 '存货'：库内已有同值事实，保留先到者",
          "inventories 2023-12-31 '存货'：库内已有同值事实，保留先到者",
          "other_current_assets 2024-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "other_current_assets 2023-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2024-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2023-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2023-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "minority_interest 2024-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2023-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "other_receivables 2024-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "other_receivables 2023-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "inventories 2024-12-31 '存货'：库内已有同值事实，保留先到者",
          "inventories 2023-12-31 '存货'：库内已有同值事实，保留先到者",
          "other_current_assets 2024-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "other_current_assets 2023-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2024-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2023-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者",
          "total_operating_revenue 2024-12-31 '一、营业总收入'：库内已有同值事实，保留先到者",
          "total_operating_revenue 2023-12-31 '一、营业总收入'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 '其中：营业收入'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 '其中：营业收入'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-31 '其中：营业成本'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-31 '其中：营业成本'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 '利息支出'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 '利息支出'：库内已有同值事实，保留先到者",
          "fee_commission_expense 2024-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者",
          "fee_commission_expense 2023-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者",
          "marketing 2024-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "marketing 2023-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "research_and_development 2024-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "research_and_development 2023-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '三、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '三、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '四、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '四、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '五、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '五、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 '一、营业收入'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 '一、营业收入'：库内已有同值事实，保留先到者",
          "marketing 2024-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "marketing 2023-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "research_and_development 2024-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "research_and_development 2023-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 '其中：利息费用'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 '其中：利息费用'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '二、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '二、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '三、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '三、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '四、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '四、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2024-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2023-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2024-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2023-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "跨页续表合并：表124 → 表123，页[59]",
        "跨页续表合并：表126 → 表123，页[60]",
        "跨页续表合并：表128 → 表123，页[61]",
        "跨页续表合并：表131 → 表129，页[62]",
        "跨页续表合并：表133 → 表129，页[63]",
        "跨页续表合并：表136 → 表134，页[64]",
        "跨页续表合并：表138 → 表134，页[65]",
        "跨页续表合并：表141 → 表139，页[66]",
        "跨页续表合并：表144 → 表142，页[67]",
        "跨页续表合并：表149 → 表147，页[69]",
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "ashare-601318-2024",
      "sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2",
      "pages": 346,
      "tables": 185,
      "active_facts": 54,
      "commit": {
        "written": 54,
        "superseded": 0,
        "rejected_conflicts": 2,
        "duplicates": 0,
        "gaps": 22,
        "unresolved_cells": 0,
        "conflict_details": [
          "long_term_debt 2024-12-31 '应付债券'：同批已有同口径事实（值 122040 ≠ 967042），保留先到者",
          "long_term_debt 2023-12-31 '应付债券'：同批已有同口径事实（值 135161 ≠ 964007），保留先到者"
        ],
        "duplicate_details": []
      },
      "extraction_gaps_written": 510,
      "gap_rows": 532,
      "accounted_gap_rows": 532,
      "replay_delta": {
        "documents": 0,
        "pages": 0,
        "blocks": 0,
        "tables": 0,
        "table_cells": 0,
        "chunks": 0,
        "entities": 0,
        "facts": 0,
        "fact_gaps": 0,
        "metric_dict": 0,
        "xbrl_facts": 0
      },
      "replay": {
        "written": 0,
        "superseded": 0,
        "rejected_conflicts": 2,
        "duplicates": 54,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "goodwill 2024-12-31 '商誉'：库内已有同值事实，保留先到者",
          "goodwill 2023-12-31 '商誉'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "other_assets 2024-12-31 '其他资产'：库内已有同值事实，保留先到者",
          "other_assets 2023-12-31 '其他资产'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2024-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2023-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "deposits 2024-12-31 '吸收存款'：库内已有同值事实，保留先到者",
          "deposits 2023-12-31 '吸收存款'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "minority_interest 2024-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2023-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "investment_income 2024-12-31 '投资收益'：库内已有同值事实，保留先到者",
          "investment_income 2023-12-31 '投资收益'：库内已有同值事实，保留先到者",
          "other_income 2024-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "other_income 2023-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2024-12-31 '归属于母公司股东的净利润'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2023-12-31 '归属于母公司股东的净利润'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 '基本每股收益'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 '基本每股收益'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 '稀释每股收益'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-31 '稀释每股收益'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "无文本图像页 346 OCR 无输出，保留原页和图像；未生成可检索文本",
        "跨页续表合并：表38 → 表37，页[63]",
        "跨页续表合并：表80 → 表79，页[156]",
        "跨页续表合并：表81 → 表79，页[157]",
        "跨页续表合并：表83 → 表82，页[159]",
        "跨页续表合并：表87 → 表86，页[163]",
        "LLM 补充通道未启用"
      ]
    }
  ],
  "rollback_counts": {
    "before": {
      "documents": 6,
      "pages": 0,
      "blocks": 11723,
      "tables": 930,
      "table_cells": 165108,
      "chunks": 11586,
      "entities": 0,
      "facts": 0,
      "fact_gaps": 0,
      "metric_dict": 0,
      "xbrl_facts": 0
    },
    "after": {
      "documents": 6,
      "pages": 0,
      "blocks": 11723,
      "tables": 930,
      "table_cells": 165108,
      "chunks": 11586,
      "entities": 0,
      "facts": 0,
      "fact_gaps": 0,
      "metric_dict": 0,
      "xbrl_facts": 0
    }
  }
}
```

## 原始硬门输出

### PDF真实人工网格两通道（exit=0）

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"case": "pdf-01", "human_label": "healthy", "needs_review": false, "rule_candidates": 44, "llm_candidates": 42, "independent_suggestions": 136, "rejected_suggestions": 94, "example": [{"metric": "cash_and_equivalents", "value": "59295822956.89", "source_cell": [2, 2]}, {"metric": "cash_and_equivalents", "value": "69070136376.12", "source_cell": [2, 3]}]}
{"case": "pdf-02", "human_label": "healthy", "needs_review": false, "rule_candidates": 40, "llm_candidates": 38, "independent_suggestions": 79, "rejected_suggestions": 41, "example": [{"metric": "cash_and_equivalents", "value": "77252079198.82", "source_cell": [2, 2]}, {"metric": "cash_and_equivalents", "value": "72639127443.08", "source_cell": [2, 3]}]}
{"case": "pdf-03", "human_label": "healthy", "needs_review": false, "rule_candidates": 32, "llm_candidates": 32, "independent_suggestions": 93, "rejected_suggestions": 61, "example": [{"metric": "total_operating_revenue", "value": "174144069958.25", "source_cell": [1, 2]}, {"metric": "total_operating_revenue", "value": "150560330316.45", "source_cell": [1, 3]}]}
{"case": "pdf-04", "human_label": "healthy", "needs_review": false, "rule_candidates": 22, "llm_candidates": 22, "independent_suggestions": 51, "rejected_suggestions": 29, "example": [{"metric": "total_revenue", "value": "94526736836.41", "source_cell": [1, 2]}, {"metric": "total_revenue", "value": "81415570788.59", "source_cell": [1, 3]}]}
{"case": "pdf-05", "human_label": "healthy", "needs_review": false, "rule_candidates": 10, "llm_candidates": 6, "independent_suggestions": 61, "rejected_suggestions": 55, "example": [{"metric": "cfo_operating", "value": "92463692168.43", "source_cell": [27, 2]}, {"metric": "cfo_operating", "value": "66593247721.09", "source_cell": [27, 3]}]}
{"case": "pdf-06", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-07", "human_label": "healthy", "needs_review": false, "rule_candidates": 14, "llm_candidates": 10, "independent_suggestions": 50, "rejected_suggestions": 40, "example": [{"metric": "cfo_operating", "value": "36826593268.70", "source_cell": [11, 2]}, {"metric": "cfo_operating", "value": "28896651387.31", "source_cell": [11, 3]}]}
{"case": "pdf-08", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 12, "rejected_suggestions": 12, "example": []}
{"case": "pdf-09", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 5, "rejected_suggestions": 5, "example": []}
{"case": "pdf-10", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 9, "rejected_suggestions": 9, "example": []}
{"case": "pdf-11", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-12", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 6, "rejected_suggestions": 6, "example": []}
{"case": "pdf-13", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-14", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 7, "rejected_suggestions": 7, "example": []}
{"case": "pdf-15", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 20, "rejected_suggestions": 20, "example": []}
{"case": "pdf-16", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 20, "rejected_suggestions": 20, "example": []}
{"case": "pdf-17", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 12, "rejected_suggestions": 12, "example": []}
{"case": "pdf-18", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 4, "rejected_suggestions": 4, "example": []}
{"case": "pdf-19", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 16, "rejected_suggestions": 16, "example": []}
{"case": "pdf-20", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 6, "rejected_suggestions": 6, "example": []}
{"case": "pdf-21", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-22", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 11, "rejected_suggestions": 11, "example": []}
{"case": "pdf-23", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-24", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 60, "rejected_suggestions": 60, "example": []}
{"case": "pdf-25", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 22, "rejected_suggestions": 22, "example": []}
{"case": "pdf-26", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 12, "rejected_suggestions": 12, "example": []}
{"case": "pdf-27", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 58, "rejected_suggestions": 58, "example": []}
{"case": "pdf-28", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 36, "rejected_suggestions": 36, "example": []}
{"case": "pdf-29", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 14, "rejected_suggestions": 14, "example": []}
{"case": "pdf-30", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 45, "rejected_suggestions": 45, "example": []}
{"case": "pdf-31", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 44, "rejected_suggestions": 44, "example": []}
{"case": "pdf-32", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-33", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-34", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 59, "rejected_suggestions": 59, "example": []}
{"case": "pdf-35", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 54, "rejected_suggestions": 54, "example": []}
{"case": "pdf-36", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-37", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 22, "rejected_suggestions": 22, "example": []}
{"case": "pdf-38", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 56, "rejected_suggestions": 56, "example": []}
{"case": "pdf-39", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-40", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 33, "rejected_suggestions": 33, "example": []}
{"counts": {"healthy": 20, "fragmented": 20, "fragmented_with_rule_candidates": 0, "fragmented_with_grounded_llm_candidates": 0, "healthy_rejected_by_gate": 0, "fragmented_received_suggestions": 20}, "fragment_leaks": [], "status": "passed"}

```

### 严格真库：来源/版本链/并发/冲突账目（exit=0）

```text
.......................................                                  [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
39 passed, 1008 deselected, 1 warning in 21.81s

```

