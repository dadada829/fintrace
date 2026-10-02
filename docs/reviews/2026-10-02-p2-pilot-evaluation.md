# P2 统一评测实测记录

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-02T13:41:55.251548+00:00 | `12c412bab6e23b2324ea6eb99322f46f2b285ce1` | manifest `0328fc186deff009229a83f7edf720577050a5c1f7426de5512ea2214ccf7737` | incomplete |

## 同次候选与完整汇总

复跑命令：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --out-dir backend/var/p2-eval/verified-v2`

```json
{
  "schema_version": "p2-evaluation-v1",
  "dataset_id": "p2-pilot-v1",
  "status": "incomplete",
  "metrics": {
    "counts": {
      "match": 76,
      "mismatch": 0,
      "no_data": 0,
      "unscored": 0
    },
    "returned_precision": [
      76,
      76
    ],
    "coverage": [
      76,
      76
    ],
    "end_to_end_exact": [
      76,
      76
    ]
  },
  "slices": {
    "document_id": {
      "moutai-2024": {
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
          "match": 76,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          76,
          76
        ],
        "coverage": [
          76,
          76
        ],
        "end_to_end_exact": [
          76,
          76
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
    "不足3个行业",
    "可评分事实不足400条或有文档不足20条",
    "文档级未见 holdout 不足20%",
    "官方双来源可比较事实不足100条（辅助来源不计入）"
  ],
  "serious_errors": [],
  "environment": {
    "started_at": "2026-10-02T13:41:55.251548+00:00",
    "command": "'C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-full\\Scripts\\python.exe' scripts/p2_gold_eval.py --out-dir backend/var/p2-eval/verified-v2",
    "git_head": "12c412bab6e23b2324ea6eb99322f46f2b285ce1",
    "production_sha256": "f47fb427be3355c213455eafba2df621c537bf981956d35edec7413f5e4a0cd4",
    "evaluator_sha256": "54761f2f37b978f8c8d3fab1effa8ba7f3a523fd67cdff9881cec76442dac3e5",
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
    "manifest_sha256": "0328fc186deff009229a83f7edf720577050a5c1f7426de5512ea2214ccf7737",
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
| moutai-006 | moutai-2024 | match | 69070136376.12 | 69070136376.12 | None |
| moutai-007 | moutai-2024 | match | 27502107.30 | 27502107.30 | None |
| moutai-008 | moutai-2024 | match | 46435185061.53 | 46435185061.53 | None |
| moutai-009 | moutai-2024 | match | 71403906.57 | 71403906.57 | None |
| moutai-010 | moutai-2024 | match | 225172517821.28 | 225172517821.28 | None |
| moutai-011 | moutai-2024 | match | 19909280655.97 | 19909280655.97 | None |
| moutai-012 | moutai-2024 | match | 8572267313.84 | 8572267313.84 | None |
| moutai-013 | moutai-2024 | match | 4645887425.10 | 4645887425.10 | None |
| moutai-014 | moutai-2024 | match | 47527142270.97 | 47527142270.97 | None |
| moutai-015 | moutai-2024 | match | 272699660092.25 | 272699660092.25 | None |
| moutai-016 | moutai-2024 | match | 3093091103.67 | 3093091103.67 | None |
| moutai-017 | moutai-2024 | match | 14125755802.29 | 14125755802.29 | None |
| moutai-018 | moutai-2024 | match | 5213133685.87 | 5213133685.87 | None |
| moutai-019 | moutai-2024 | match | 48697611501.20 | 48697611501.20 | None |
| moutai-020 | moutai-2024 | match | 78943062.19 | 78943062.19 | None |
| moutai-021 | moutai-2024 | match | 345579296.23 | 345579296.23 | None |
| moutai-022 | moutai-2024 | match | 49043190797.43 | 49043190797.43 | None |
| moutai-023 | moutai-2024 | match | 1374964415.72 | 1374964415.72 | None |
| moutai-024 | moutai-2024 | match | -6061727.51 | -6061727.51 | None |
| moutai-025 | moutai-2024 | match | 172983178300.09 | 172983178300.09 | None |
| moutai-026 | moutai-2024 | match | 7987897687.39 | 7987897687.39 | None |
| moutai-027 | moutai-2024 | match | 223656469294.82 | 223656469294.82 | None |
| moutai-028 | moutai-2024 | match | 150560330316.45 | 150560330316.45 | None |
| moutai-029 | moutai-2024 | match | 147693604994.14 | 147693604994.14 | None |
| moutai-030 | moutai-2024 | match | 11867273851.78 | 11867273851.78 | None |
| moutai-031 | moutai-2024 | match | 4648613585.82 | 4648613585.82 | None |
| moutai-032 | moutai-2024 | match | 9729389252.31 | 9729389252.31 | None |
| moutai-033 | moutai-2024 | match | 157371873.01 | 157371873.01 | None |
| moutai-034 | moutai-2024 | match | 103708655208.38 | 103708655208.38 | None |
| moutai-035 | moutai-2024 | match | 103662553689.81 | 103662553689.81 | None |
| moutai-036 | moutai-2024 | match | 77521476277.80 | 77521476277.80 | None |
| moutai-037 | moutai-2024 | match | 66593247721.09 | 66593247721.09 | None |
| moutai-038 | moutai-2024 | match | -9724414015.16 | -9724414015.16 | None |
| moutai-039 | moutai-2024 | match | 58754786730.01 | 58754786730.01 | None |
| moutai-040 | moutai-2024 | match | -58889101991.94 | -58889101991.94 | None |
| moutai-041 | moutai-2024 | match | 59295822956.89 | 59295822956.89 | None |
| moutai-042 | moutai-2024 | match | 29955673.47 | 29955673.47 | None |
| moutai-043 | moutai-2024 | match | 54343285157.47 | 54343285157.47 | None |
| moutai-044 | moutai-2024 | match | 160176582.69 | 160176582.69 | None |
| moutai-045 | moutai-2024 | match | 251726674636.66 | 251726674636.66 | None |
| moutai-046 | moutai-2024 | match | 21871446747.14 | 21871446747.14 | None |
| moutai-047 | moutai-2024 | match | 8850205831.00 | 8850205831.00 | None |
| moutai-048 | moutai-2024 | match | 5520006868.83 | 5520006868.83 | None |
| moutai-049 | moutai-2024 | match | 47217905282.04 | 47217905282.04 | None |
| moutai-050 | moutai-2024 | match | 298944579918.70 | 298944579918.70 | None |
| moutai-051 | moutai-2024 | match | 3514969230.31 | 3514969230.31 | None |
| moutai-052 | moutai-2024 | match | 9592453014.66 | 9592453014.66 | None |
| moutai-053 | moutai-2024 | match | 5429006700.86 | 5429006700.86 | None |
| moutai-054 | moutai-2024 | match | 56515990618.96 | 56515990618.96 | None |
| moutai-055 | moutai-2024 | match | 103367763.38 | 103367763.38 | None |
| moutai-056 | moutai-2024 | match | 417274179.14 | 417274179.14 | None |
| moutai-057 | moutai-2024 | match | 56933264798.10 | 56933264798.10 | None |
| moutai-058 | moutai-2024 | match | 1374964415.72 | 1374964415.72 | None |
| moutai-059 | moutai-2024 | match | -9916224.69 | -9916224.69 | None |
| moutai-060 | moutai-2024 | match | 182787415205.05 | 182787415205.05 | None |
| moutai-061 | moutai-2024 | match | 8905330721.13 | 8905330721.13 | None |
| moutai-062 | moutai-2024 | match | 242011315120.60 | 242011315120.60 | None |
| moutai-063 | moutai-2024 | match | 174144069958.25 | 174144069958.25 | None |
| moutai-064 | moutai-2024 | match | 170899152276.34 | 170899152276.34 | None |
| moutai-065 | moutai-2024 | match | 13789482367.98 | 13789482367.98 | None |
| moutai-066 | moutai-2024 | match | 5639300059.49 | 5639300059.49 | None |
| moutai-067 | moutai-2024 | match | 9315650060.38 | 9315650060.38 | None |
| moutai-068 | moutai-2024 | match | 218375472.87 | 218375472.87 | None |
| moutai-069 | moutai-2024 | match | 119688579453.23 | 119688579453.23 | None |
| moutai-070 | moutai-2024 | match | 119638578194.46 | 119638578194.46 | None |
| moutai-071 | moutai-2024 | match | 89334728025.90 | 89334728025.90 | None |
| moutai-072 | moutai-2024 | match | 92463692168.43 | 92463692168.43 | None |
| moutai-073 | moutai-2024 | match | -1785202630.71 | -1785202630.71 | None |
| moutai-074 | moutai-2024 | match | 70951027702.94 | 70951027702.94 | None |
| moutai-075 | moutai-2024 | match | -71067506484.81 | -71067506484.81 | None |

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
      "document_id": "moutai-2024",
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
39 passed, 993 deselected, 1 warning in 24.29s

```


## 归档与边界

本次是已消费开发集的工具实跑，未获 P2 事实人工审批，不作为核心集或未见保留集。
复跑请省略或更换 `--out-dir`，已有目录不能覆盖。

- [summary.json](p2-pilot-v2/summary.json)：原始字节 SHA256 `b95528f928cda7a12b44be738ee9ee1f97225ae1836dd7c13a390025df4e4307`。
- [details.json](p2-pilot-v2/details.json)：原始字节 SHA256 `19a858a4dc0131de31d8cc775a4fc9a74d99533d845062bfafb9f07fc3be1f11`。
