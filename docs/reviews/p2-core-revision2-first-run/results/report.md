# P2 统一评测实测记录

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-03T10:30:57.523433+00:00 | `c89e1eba8e21551e76e581ed88858a0bed6bd02b` | manifest `bbeed9de93862bae59c77d04cb230eb7bb2429e1f8da65fdb826fc5e0f411922` | failed |

## 同次候选与完整汇总

复跑命令：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-gold-v1-revision-2.json --approval docs/reviews/p2-core-labels-v2/approval.json --out-dir backend/var/p2-data/core-evaluation-revision2-v1`

```json
{
  "schema_version": "p2-evaluation-v1",
  "dataset_id": "p2-gold-v1",
  "status": "failed",
  "metrics": {
    "counts": {
      "match": 749,
      "mismatch": 14,
      "no_data": 18,
      "unscored": 0
    },
    "returned_precision": [
      749,
      763
    ],
    "coverage": [
      763,
      781
    ],
    "end_to_end_exact": [
      749,
      781
    ]
  },
  "slices": {
    "document_id": {
      "aapl-2025": {
        "counts": {
          "match": 47,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          47,
          47
        ],
        "coverage": [
          47,
          47
        ],
        "end_to_end_exact": [
          47,
          47
        ]
      },
      "amzn-2025": {
        "counts": {
          "match": 44,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          44,
          44
        ],
        "coverage": [
          44,
          44
        ],
        "end_to_end_exact": [
          44,
          44
        ]
      },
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
      "ashare-000333-2024": {
        "counts": {
          "match": 22,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          22,
          22
        ],
        "coverage": [
          22,
          22
        ],
        "end_to_end_exact": [
          22,
          22
        ]
      },
      "ashare-002594-2024": {
        "counts": {
          "match": 22,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          22,
          22
        ],
        "coverage": [
          22,
          22
        ],
        "end_to_end_exact": [
          22,
          22
        ]
      },
      "ashare-600031-2024": {
        "counts": {
          "match": 26,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          26,
          26
        ],
        "coverage": [
          26,
          26
        ],
        "end_to_end_exact": [
          26,
          26
        ]
      },
      "ashare-600036-2024": {
        "counts": {
          "match": 32,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          32,
          32
        ],
        "coverage": [
          32,
          32
        ],
        "end_to_end_exact": [
          32,
          32
        ]
      },
      "ashare-600276-2024": {
        "counts": {
          "match": 30,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          30,
          30
        ],
        "coverage": [
          30,
          30
        ],
        "end_to_end_exact": [
          30,
          30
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
      "ashare-600887-2024": {
        "counts": {
          "match": 6,
          "mismatch": 12,
          "no_data": 6,
          "unscored": 0
        },
        "returned_precision": [
          6,
          18
        ],
        "coverage": [
          18,
          24
        ],
        "end_to_end_exact": [
          6,
          24
        ]
      },
      "ashare-601088-2024": {
        "counts": {
          "match": 20,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          20,
          20
        ],
        "coverage": [
          20,
          20
        ],
        "end_to_end_exact": [
          20,
          20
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
      "gs-2025": {
        "counts": {
          "match": 32,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          32,
          32
        ],
        "coverage": [
          32,
          32
        ],
        "end_to_end_exact": [
          32,
          32
        ]
      },
      "jpm-2025": {
        "counts": {
          "match": 30,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          30,
          30
        ],
        "coverage": [
          30,
          30
        ],
        "end_to_end_exact": [
          30,
          30
        ]
      },
      "meta-2024": {
        "counts": {
          "match": 46,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          46,
          46
        ],
        "coverage": [
          46,
          46
        ],
        "end_to_end_exact": [
          46,
          46
        ]
      },
      "msft-2025": {
        "counts": {
          "match": 53,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          53,
          53
        ],
        "coverage": [
          53,
          53
        ],
        "end_to_end_exact": [
          53,
          53
        ]
      },
      "pep-2024": {
        "counts": {
          "match": 40,
          "mismatch": 2,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          40,
          42
        ],
        "coverage": [
          42,
          42
        ],
        "end_to_end_exact": [
          40,
          42
        ]
      },
      "pg-2024": {
        "counts": {
          "match": 39,
          "mismatch": 0,
          "no_data": 12,
          "unscored": 0
        },
        "returned_precision": [
          39,
          39
        ],
        "coverage": [
          39,
          51
        ],
        "end_to_end_exact": [
          39,
          51
        ]
      },
      "tsla-2024": {
        "counts": {
          "match": 49,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          49,
          49
        ],
        "coverage": [
          49,
          49
        ],
        "end_to_end_exact": [
          49,
          49
        ]
      },
      "wmt-2025": {
        "counts": {
          "match": 51,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          51,
          51
        ],
        "coverage": [
          51,
          51
        ],
        "end_to_end_exact": [
          51,
          51
        ]
      }
    },
    "market": {
      "A_SHARE": {
        "counts": {
          "match": 318,
          "mismatch": 12,
          "no_data": 6,
          "unscored": 0
        },
        "returned_precision": [
          318,
          330
        ],
        "coverage": [
          330,
          336
        ],
        "end_to_end_exact": [
          318,
          336
        ]
      },
      "SEC": {
        "counts": {
          "match": 431,
          "mismatch": 2,
          "no_data": 12,
          "unscored": 0
        },
        "returned_precision": [
          431,
          433
        ],
        "coverage": [
          433,
          445
        ],
        "end_to_end_exact": [
          431,
          445
        ]
      }
    },
    "split": {
      "development": {
        "counts": {
          "match": 644,
          "mismatch": 0,
          "no_data": 0,
          "unscored": 0
        },
        "returned_precision": [
          644,
          644
        ],
        "coverage": [
          644,
          644
        ],
        "end_to_end_exact": [
          644,
          644
        ]
      },
      "holdout": {
        "counts": {
          "match": 105,
          "mismatch": 14,
          "no_data": 18,
          "unscored": 0
        },
        "returned_precision": [
          105,
          119
        ],
        "coverage": [
          119,
          137
        ],
        "end_to_end_exact": [
          105,
          137
        ]
      }
    }
  },
  "checks": {
    "returned_precision": false,
    "coverage": true,
    "end_to_end_exact": true,
    "market_slices": true,
    "serious_errors_zero": false,
    "runtime_gates": true,
    "official_tolerance": false
  },
  "official_within_tolerance": [
    427,
    445
  ],
  "readiness": [],
  "serious_errors": [
    "ashare-600887-2024-cash_and_equivalents-2024: caliber_mismatch",
    "ashare-600887-2024-cash_and_equivalents-2023: caliber_mismatch",
    "ashare-600887-2024-inventories-2024: caliber_mismatch",
    "ashare-600887-2024-inventories-2023: caliber_mismatch",
    "ashare-600887-2024-other_current_assets-2024: caliber_mismatch",
    "ashare-600887-2024-other_current_assets-2023: caliber_mismatch",
    "ashare-600887-2024-property_plant_equipment-2024: caliber_mismatch",
    "ashare-600887-2024-property_plant_equipment-2023: caliber_mismatch",
    "ashare-600887-2024-intangible_assets-2024: caliber_mismatch",
    "ashare-600887-2024-intangible_assets-2023: caliber_mismatch",
    "ashare-600887-2024-deferred_tax_assets-2024: caliber_mismatch",
    "ashare-600887-2024-deferred_tax_assets-2023: caliber_mismatch"
  ],
  "environment": {
    "started_at": "2026-10-03T10:30:57.523433+00:00",
    "command": "'C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-full\\Scripts\\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-gold-v1-revision-2.json --approval docs/reviews/p2-core-labels-v2/approval.json --out-dir backend/var/p2-data/core-evaluation-revision2-v1",
    "git_head": "c89e1eba8e21551e76e581ed88858a0bed6bd02b",
    "production_sha256": "71307d6481e6a74c912ad9ebdd1ef5972bbf75098cf2e1985e324af07e14afc8",
    "evaluator_sha256": "4f78ff6e0bf281be2e11e5c4c6643b716fc748a74217f18b5c7d06aa9a2e7494",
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
    "manifest_sha256": "bbeed9de93862bae59c77d04cb230eb7bb2429e1f8da65fdb826fc5e0f411922",
    "approval_sha256": "88a0b0f04b49d1a15aecb02b7e592da7c7969dfcb6aaf2701f40a1410829cd78"
  }
}
```

## 逐事实结果

| case | 文档 | 状态 | gold | 实际 | 原因 |
|---|---|---|---|---|---|
| aapl-2025-operating_income-2025-09-27 | aapl-2025 | match | 133050 | 133050 | None |
| aapl-2025-operating_income-2024-09-28 | aapl-2025 | match | 123216 | 123216 | None |
| aapl-2025-operating_income-2023-09-30 | aapl-2025 | match | 114301 | 114301 | None |
| aapl-2025-income_tax_expense-2025-09-27 | aapl-2025 | match | 20719 | 20719 | None |
| aapl-2025-income_tax_expense-2024-09-28 | aapl-2025 | match | 29749 | 29749 | None |
| aapl-2025-income_tax_expense-2023-09-30 | aapl-2025 | match | 16741 | 16741 | None |
| aapl-2025-basic_eps-2025-09-27 | aapl-2025 | match | 7.49 | 7.49 | None |
| aapl-2025-basic_eps-2024-09-28 | aapl-2025 | match | 6.11 | 6.11 | None |
| aapl-2025-basic_eps-2023-09-30 | aapl-2025 | match | 6.16 | 6.16 | None |
| aapl-2025-diluted_eps-2025-09-27 | aapl-2025 | match | 7.46 | 7.46 | None |
| aapl-2025-diluted_eps-2024-09-28 | aapl-2025 | match | 6.08 | 6.08 | None |
| aapl-2025-diluted_eps-2023-09-30 | aapl-2025 | match | 6.13 | 6.13 | None |
| aapl-2025-cash_and_equivalents-2025-09-27 | aapl-2025 | match | 35934 | 35934 | None |
| aapl-2025-cash_and_equivalents-2024-09-28 | aapl-2025 | match | 29943 | 29943 | None |
| aapl-2025-accounts_receivable_net-2025-09-27 | aapl-2025 | match | 39777 | 39777 | None |
| aapl-2025-accounts_receivable_net-2024-09-28 | aapl-2025 | match | 33410 | 33410 | None |
| aapl-2025-inventories-2025-09-27 | aapl-2025 | match | 5718 | 5718 | None |
| aapl-2025-inventories-2024-09-28 | aapl-2025 | match | 7286 | 7286 | None |
| aapl-2025-total_current_assets-2025-09-27 | aapl-2025 | match | 147957 | 147957 | None |
| aapl-2025-total_current_assets-2024-09-28 | aapl-2025 | match | 152987 | 152987 | None |
| aapl-2025-property_plant_equipment-2025-09-27 | aapl-2025 | match | 49834 | 49834 | None |
| aapl-2025-property_plant_equipment-2024-09-28 | aapl-2025 | match | 45680 | 45680 | None |
| aapl-2025-total_assets-2025-09-27 | aapl-2025 | match | 359241 | 359241 | None |
| aapl-2025-total_assets-2024-09-28 | aapl-2025 | match | 364980 | 364980 | None |
| aapl-2025-accounts_payable-2025-09-27 | aapl-2025 | match | 69860 | 69860 | None |
| aapl-2025-accounts_payable-2024-09-28 | aapl-2025 | match | 68960 | 68960 | None |
| aapl-2025-total_current_liabilities-2025-09-27 | aapl-2025 | match | 165631 | 165631 | None |
| aapl-2025-total_current_liabilities-2024-09-28 | aapl-2025 | match | 176392 | 176392 | None |
| aapl-2025-long_term_debt-2025-09-27 | aapl-2025 | match | 78328 | 78328 | None |
| aapl-2025-long_term_debt-2024-09-28 | aapl-2025 | match | 85750 | 85750 | None |
| aapl-2025-total_liabilities-2025-09-27 | aapl-2025 | match | 285508 | 285508 | None |
| aapl-2025-total_liabilities-2024-09-28 | aapl-2025 | match | 308030 | 308030 | None |
| aapl-2025-retained_earnings-2025-09-27 | aapl-2025 | match | -14264 | -14264 | None |
| aapl-2025-retained_earnings-2024-09-28 | aapl-2025 | match | -19154 | -19154 | None |
| aapl-2025-total_equity-2025-09-27 | aapl-2025 | match | 73733 | 73733 | None |
| aapl-2025-total_equity-2024-09-28 | aapl-2025 | match | 56950 | 56950 | None |
| aapl-2025-total_liabilities_and_equity-2025-09-27 | aapl-2025 | match | 359241 | 359241 | None |
| aapl-2025-total_liabilities_and_equity-2024-09-28 | aapl-2025 | match | 364980 | 364980 | None |
| aapl-2025-cfo_operating-2025-09-27 | aapl-2025 | match | 111482 | 111482 | None |
| aapl-2025-cfo_operating-2024-09-28 | aapl-2025 | match | 118254 | 118254 | None |
| aapl-2025-cfo_operating-2023-09-30 | aapl-2025 | match | 110543 | 110543 | None |
| aapl-2025-cfi_investing-2025-09-27 | aapl-2025 | match | 15195 | 15195 | None |
| aapl-2025-cfi_investing-2024-09-28 | aapl-2025 | match | 2935 | 2935 | None |
| aapl-2025-cfi_investing-2023-09-30 | aapl-2025 | match | 3705 | 3705 | None |
| aapl-2025-cff_financing-2025-09-27 | aapl-2025 | match | -120686 | -120686 | None |
| aapl-2025-cff_financing-2024-09-28 | aapl-2025 | match | -121983 | -121983 | None |
| aapl-2025-cff_financing-2023-09-30 | aapl-2025 | match | -108488 | -108488 | None |
| msft-2025-operating_income-2025-06-30 | msft-2025 | match | 128528 | 128528 | None |
| msft-2025-operating_income-2024-06-30 | msft-2025 | match | 109433 | 109433 | None |
| msft-2025-operating_income-2023-06-30 | msft-2025 | match | 88523 | 88523 | None |
| msft-2025-income_tax_expense-2025-06-30 | msft-2025 | match | 21795 | 21795 | None |
| msft-2025-income_tax_expense-2024-06-30 | msft-2025 | match | 19651 | 19651 | None |
| msft-2025-income_tax_expense-2023-06-30 | msft-2025 | match | 16950 | 16950 | None |
| msft-2025-basic_eps-2025-06-30 | msft-2025 | match | 13.70 | 13.70 | None |
| msft-2025-basic_eps-2024-06-30 | msft-2025 | match | 11.86 | 11.86 | None |
| msft-2025-basic_eps-2023-06-30 | msft-2025 | match | 9.72 | 9.72 | None |
| msft-2025-diluted_eps-2025-06-30 | msft-2025 | match | 13.64 | 13.64 | None |
| msft-2025-diluted_eps-2024-06-30 | msft-2025 | match | 11.80 | 11.80 | None |
| msft-2025-diluted_eps-2023-06-30 | msft-2025 | match | 9.68 | 9.68 | None |
| msft-2025-cash_and_equivalents-2025-06-30 | msft-2025 | match | 30242 | 30242 | None |
| msft-2025-cash_and_equivalents-2024-06-30 | msft-2025 | match | 18315 | 18315 | None |
| msft-2025-short_term_investments-2025-06-30 | msft-2025 | match | 64323 | 64323 | None |
| msft-2025-short_term_investments-2024-06-30 | msft-2025 | match | 57228 | 57228 | None |
| msft-2025-accounts_receivable_net-2025-06-30 | msft-2025 | match | 69905 | 69905 | None |
| msft-2025-accounts_receivable_net-2024-06-30 | msft-2025 | match | 56924 | 56924 | None |
| msft-2025-inventories-2025-06-30 | msft-2025 | match | 938 | 938 | None |
| msft-2025-inventories-2024-06-30 | msft-2025 | match | 1246 | 1246 | None |
| msft-2025-total_current_assets-2025-06-30 | msft-2025 | match | 191131 | 191131 | None |
| msft-2025-total_current_assets-2024-06-30 | msft-2025 | match | 159734 | 159734 | None |
| msft-2025-property_plant_equipment-2025-06-30 | msft-2025 | match | 204966 | 204966 | None |
| msft-2025-property_plant_equipment-2024-06-30 | msft-2025 | match | 135591 | 135591 | None |
| msft-2025-goodwill-2025-06-30 | msft-2025 | match | 119509 | 119509 | None |
| msft-2025-goodwill-2024-06-30 | msft-2025 | match | 119220 | 119220 | None |
| msft-2025-intangible_assets-2025-06-30 | msft-2025 | match | 22604 | 22604 | None |
| msft-2025-intangible_assets-2024-06-30 | msft-2025 | match | 27597 | 27597 | None |
| msft-2025-total_assets-2025-06-30 | msft-2025 | match | 619003 | 619003 | None |
| msft-2025-total_assets-2024-06-30 | msft-2025 | match | 512163 | 512163 | None |
| msft-2025-accounts_payable-2025-06-30 | msft-2025 | match | 27724 | 27724 | None |
| msft-2025-accounts_payable-2024-06-30 | msft-2025 | match | 21996 | 21996 | None |
| msft-2025-total_current_liabilities-2025-06-30 | msft-2025 | match | 141218 | 141218 | None |
| msft-2025-total_current_liabilities-2024-06-30 | msft-2025 | match | 125286 | 125286 | None |
| msft-2025-long_term_debt-2025-06-30 | msft-2025 | match | 40152 | 40152 | None |
| msft-2025-long_term_debt-2024-06-30 | msft-2025 | match | 42688 | 42688 | None |
| msft-2025-total_liabilities-2025-06-30 | msft-2025 | match | 275524 | 275524 | None |
| msft-2025-total_liabilities-2024-06-30 | msft-2025 | match | 243686 | 243686 | None |
| msft-2025-retained_earnings-2025-06-30 | msft-2025 | match | 237731 | 237731 | None |
| msft-2025-retained_earnings-2024-06-30 | msft-2025 | match | 173144 | 173144 | None |
| msft-2025-total_equity-2025-06-30 | msft-2025 | match | 343479 | 343479 | None |
| msft-2025-total_equity-2024-06-30 | msft-2025 | match | 268477 | 268477 | None |
| msft-2025-total_liabilities_and_equity-2025-06-30 | msft-2025 | match | 619003 | 619003 | None |
| msft-2025-total_liabilities_and_equity-2024-06-30 | msft-2025 | match | 512163 | 512163 | None |
| msft-2025-cfo_operating-2025-06-30 | msft-2025 | match | 136162 | 136162 | None |
| msft-2025-cfo_operating-2024-06-30 | msft-2025 | match | 118548 | 118548 | None |
| msft-2025-cfo_operating-2023-06-30 | msft-2025 | match | 87582 | 87582 | None |
| msft-2025-cff_financing-2025-06-30 | msft-2025 | match | -51699 | -51699 | None |
| msft-2025-cff_financing-2024-06-30 | msft-2025 | match | -37757 | -37757 | None |
| msft-2025-cff_financing-2023-06-30 | msft-2025 | match | -43935 | -43935 | None |
| msft-2025-cfi_investing-2025-06-30 | msft-2025 | match | -72599 | -72599 | None |
| msft-2025-cfi_investing-2024-06-30 | msft-2025 | match | -96970 | -96970 | None |
| msft-2025-cfi_investing-2023-06-30 | msft-2025 | match | -22680 | -22680 | None |
| jpm-2025-income_tax_expense-2025-12-31 | jpm-2025 | match | 15547 | 15547 | None |
| jpm-2025-income_tax_expense-2024-12-31 | jpm-2025 | match | 16610 | 16610 | None |
| jpm-2025-income_tax_expense-2023-12-31 | jpm-2025 | match | 12060 | 12060 | None |
| jpm-2025-basic_eps-2025-12-31 | jpm-2025 | match | 20.05 | 20.05 | None |
| jpm-2025-basic_eps-2024-12-31 | jpm-2025 | match | 19.79 | 19.79 | None |
| jpm-2025-basic_eps-2023-12-31 | jpm-2025 | match | 16.25 | 16.25 | None |
| jpm-2025-diluted_eps-2025-12-31 | jpm-2025 | match | 20.02 | 20.02 | None |
| jpm-2025-diluted_eps-2024-12-31 | jpm-2025 | match | 19.75 | 19.75 | None |
| jpm-2025-diluted_eps-2023-12-31 | jpm-2025 | match | 16.23 | 16.23 | None |
| jpm-2025-total_assets-2025-12-31 | jpm-2025 | match | 4424900 | 4424900 | None |
| jpm-2025-total_assets-2024-12-31 | jpm-2025 | match | 4002814 | 4002814 | None |
| jpm-2025-short_term_borrowings-2025-12-31 | jpm-2025 | match | 64776 | 64776 | None |
| jpm-2025-short_term_borrowings-2024-12-31 | jpm-2025 | match | 52893 | 52893 | None |
| jpm-2025-total_liabilities-2025-12-31 | jpm-2025 | match | 4062462 | 4062462 | None |
| jpm-2025-total_liabilities-2024-12-31 | jpm-2025 | match | 3658056 | 3658056 | None |
| jpm-2025-retained_earnings-2025-12-31 | jpm-2025 | match | 416055 | 416055 | None |
| jpm-2025-retained_earnings-2024-12-31 | jpm-2025 | match | 376166 | 376166 | None |
| jpm-2025-total_equity-2025-12-31 | jpm-2025 | match | 362438 | 362438 | None |
| jpm-2025-total_equity-2024-12-31 | jpm-2025 | match | 344758 | 344758 | None |
| jpm-2025-total_liabilities_and_equity-2025-12-31 | jpm-2025 | match | 4424900 | 4424900 | None |
| jpm-2025-total_liabilities_and_equity-2024-12-31 | jpm-2025 | match | 4002814 | 4002814 | None |
| jpm-2025-cfo_operating-2025-12-31 | jpm-2025 | match | -147782 | -147782 | None |
| jpm-2025-cfo_operating-2024-12-31 | jpm-2025 | match | -42012 | -42012 | None |
| jpm-2025-cfo_operating-2023-12-31 | jpm-2025 | match | 12974 | 12974 | None |
| jpm-2025-cfi_investing-2025-12-31 | jpm-2025 | match | -265565 | -265565 | None |
| jpm-2025-cfi_investing-2024-12-31 | jpm-2025 | match | -163403 | -163403 | None |
| jpm-2025-cfi_investing-2023-12-31 | jpm-2025 | match | 67643 | 67643 | None |
| jpm-2025-cff_financing-2025-12-31 | jpm-2025 | match | 269533 | 269533 | None |
| jpm-2025-cff_financing-2024-12-31 | jpm-2025 | match | 63447 | 63447 | None |
| jpm-2025-cff_financing-2023-12-31 | jpm-2025 | match | -25571 | -25571 | None |
| tsla-2024-cash_and_equivalents-2024-12-31 | tsla-2024 | match | 16139 | 16139 | None |
| tsla-2024-cash_and_equivalents-2023-12-31 | tsla-2024 | match | 16398 | 16398 | None |
| tsla-2024-short_term_investments-2024-12-31 | tsla-2024 | match | 20424 | 20424 | None |
| tsla-2024-short_term_investments-2023-12-31 | tsla-2024 | match | 12696 | 12696 | None |
| tsla-2024-accounts_receivable_net-2024-12-31 | tsla-2024 | match | 4418 | 4418 | None |
| tsla-2024-accounts_receivable_net-2023-12-31 | tsla-2024 | match | 3508 | 3508 | None |
| tsla-2024-inventories-2024-12-31 | tsla-2024 | match | 12017 | 12017 | None |
| tsla-2024-inventories-2023-12-31 | tsla-2024 | match | 13626 | 13626 | None |
| tsla-2024-total_current_assets-2024-12-31 | tsla-2024 | match | 58360 | 58360 | None |
| tsla-2024-total_current_assets-2023-12-31 | tsla-2024 | match | 49616 | 49616 | None |
| tsla-2024-property_plant_equipment-2024-12-31 | tsla-2024 | match | 35836 | 35836 | None |
| tsla-2024-property_plant_equipment-2023-12-31 | tsla-2024 | match | 29725 | 29725 | None |
| tsla-2024-goodwill-2024-12-31 | tsla-2024 | match | 244 | 244 | None |
| tsla-2024-goodwill-2023-12-31 | tsla-2024 | match | 253 | 253 | None |
| tsla-2024-total_assets-2024-12-31 | tsla-2024 | match | 122070 | 122070 | None |
| tsla-2024-total_assets-2023-12-31 | tsla-2024 | match | 106618 | 106618 | None |
| tsla-2024-accounts_payable-2024-12-31 | tsla-2024 | match | 12474 | 12474 | None |
| tsla-2024-accounts_payable-2023-12-31 | tsla-2024 | match | 14431 | 14431 | None |
| tsla-2024-total_current_liabilities-2024-12-31 | tsla-2024 | match | 28821 | 28821 | None |
| tsla-2024-total_current_liabilities-2023-12-31 | tsla-2024 | match | 28748 | 28748 | None |
| tsla-2024-total_liabilities-2024-12-31 | tsla-2024 | match | 48390 | 48390 | None |
| tsla-2024-total_liabilities-2023-12-31 | tsla-2024 | match | 43009 | 43009 | None |
| tsla-2024-retained_earnings-2024-12-31 | tsla-2024 | match | 35209 | 35209 | None |
| tsla-2024-retained_earnings-2023-12-31 | tsla-2024 | match | 27882 | 27882 | None |
| tsla-2024-minority_interest-2024-12-31 | tsla-2024 | match | 704 | 704 | None |
| tsla-2024-minority_interest-2023-12-31 | tsla-2024 | match | 733 | 733 | None |
| tsla-2024-total_liabilities_and_equity-2024-12-31 | tsla-2024 | match | 122070 | 122070 | None |
| tsla-2024-total_liabilities_and_equity-2023-12-31 | tsla-2024 | match | 106618 | 106618 | None |
| tsla-2024-operating_income-2024-12-31 | tsla-2024 | match | 7076 | 7076 | None |
| tsla-2024-operating_income-2023-12-31 | tsla-2024 | match | 8891 | 8891 | None |
| tsla-2024-operating_income-2022-12-31 | tsla-2024 | match | 13656 | 13656 | None |
| tsla-2024-income_tax_expense-2024-12-31 | tsla-2024 | match | 1837 | 1837 | None |
| tsla-2024-income_tax_expense-2023-12-31 | tsla-2024 | match | -5001 | -5001 | None |
| tsla-2024-income_tax_expense-2022-12-31 | tsla-2024 | match | 1132 | 1132 | None |
| tsla-2024-basic_eps-2024-12-31 | tsla-2024 | match | 2.23 | 2.23 | None |
| tsla-2024-basic_eps-2023-12-31 | tsla-2024 | match | 4.73 | 4.73 | None |
| tsla-2024-basic_eps-2022-12-31 | tsla-2024 | match | 4.02 | 4.02 | None |
| tsla-2024-diluted_eps-2024-12-31 | tsla-2024 | match | 2.04 | 2.04 | None |
| tsla-2024-diluted_eps-2023-12-31 | tsla-2024 | match | 4.30 | 4.30 | None |
| tsla-2024-diluted_eps-2022-12-31 | tsla-2024 | match | 3.62 | 3.62 | None |
| tsla-2024-cfo_operating-2024-12-31 | tsla-2024 | match | 14923 | 14923 | None |
| tsla-2024-cfo_operating-2023-12-31 | tsla-2024 | match | 13256 | 13256 | None |
| tsla-2024-cfo_operating-2022-12-31 | tsla-2024 | match | 14724 | 14724 | None |
| tsla-2024-cfi_investing-2024-12-31 | tsla-2024 | match | -18787 | -18787 | None |
| tsla-2024-cfi_investing-2023-12-31 | tsla-2024 | match | -15584 | -15584 | None |
| tsla-2024-cfi_investing-2022-12-31 | tsla-2024 | match | -11973 | -11973 | None |
| tsla-2024-cff_financing-2024-12-31 | tsla-2024 | match | 3853 | 3853 | None |
| tsla-2024-cff_financing-2023-12-31 | tsla-2024 | match | 2589 | 2589 | None |
| tsla-2024-cff_financing-2022-12-31 | tsla-2024 | match | -3527 | -3527 | None |
| amzn-2025-cfo_operating-2023-12-31 | amzn-2025 | match | 84946 | 84946 | None |
| amzn-2025-cfo_operating-2024-12-31 | amzn-2025 | match | 115877 | 115877 | None |
| amzn-2025-cfo_operating-2025-12-31 | amzn-2025 | match | 139514 | 139514 | None |
| amzn-2025-cfi_investing-2023-12-31 | amzn-2025 | match | -49833 | -49833 | None |
| amzn-2025-cfi_investing-2024-12-31 | amzn-2025 | match | -94342 | -94342 | None |
| amzn-2025-cfi_investing-2025-12-31 | amzn-2025 | match | -142545 | -142545 | None |
| amzn-2025-cff_financing-2023-12-31 | amzn-2025 | match | -15879 | -15879 | None |
| amzn-2025-cff_financing-2024-12-31 | amzn-2025 | match | -11812 | -11812 | None |
| amzn-2025-cff_financing-2025-12-31 | amzn-2025 | match | 9661 | 9661 | None |
| amzn-2025-operating_income-2023-12-31 | amzn-2025 | match | 36852 | 36852 | None |
| amzn-2025-operating_income-2024-12-31 | amzn-2025 | match | 68593 | 68593 | None |
| amzn-2025-operating_income-2025-12-31 | amzn-2025 | match | 79975 | 79975 | None |
| amzn-2025-basic_eps-2023-12-31 | amzn-2025 | match | 2.95 | 2.95 | None |
| amzn-2025-basic_eps-2024-12-31 | amzn-2025 | match | 5.66 | 5.66 | None |
| amzn-2025-basic_eps-2025-12-31 | amzn-2025 | match | 7.29 | 7.29 | None |
| amzn-2025-diluted_eps-2023-12-31 | amzn-2025 | match | 2.90 | 2.90 | None |
| amzn-2025-diluted_eps-2024-12-31 | amzn-2025 | match | 5.53 | 5.53 | None |
| amzn-2025-diluted_eps-2025-12-31 | amzn-2025 | match | 7.17 | 7.17 | None |
| amzn-2025-cash_and_equivalents-2024-12-31 | amzn-2025 | match | 78779 | 78779 | None |
| amzn-2025-cash_and_equivalents-2025-12-31 | amzn-2025 | match | 86810 | 86810 | None |
| amzn-2025-inventories-2024-12-31 | amzn-2025 | match | 34214 | 34214 | None |
| amzn-2025-inventories-2025-12-31 | amzn-2025 | match | 38325 | 38325 | None |
| amzn-2025-accounts_receivable_net-2024-12-31 | amzn-2025 | match | 55451 | 55451 | None |
| amzn-2025-accounts_receivable_net-2025-12-31 | amzn-2025 | match | 67729 | 67729 | None |
| amzn-2025-total_current_assets-2024-12-31 | amzn-2025 | match | 190867 | 190867 | None |
| amzn-2025-total_current_assets-2025-12-31 | amzn-2025 | match | 229083 | 229083 | None |
| amzn-2025-goodwill-2024-12-31 | amzn-2025 | match | 23074 | 23074 | None |
| amzn-2025-goodwill-2025-12-31 | amzn-2025 | match | 23273 | 23273 | None |
| amzn-2025-total_assets-2024-12-31 | amzn-2025 | match | 624894 | 624894 | None |
| amzn-2025-total_assets-2025-12-31 | amzn-2025 | match | 818042 | 818042 | None |
| amzn-2025-accounts_payable-2024-12-31 | amzn-2025 | match | 94363 | 94363 | None |
| amzn-2025-accounts_payable-2025-12-31 | amzn-2025 | match | 121909 | 121909 | None |
| amzn-2025-total_current_liabilities-2024-12-31 | amzn-2025 | match | 179431 | 179431 | None |
| amzn-2025-total_current_liabilities-2025-12-31 | amzn-2025 | match | 218005 | 218005 | None |
| amzn-2025-long_term_debt-2024-12-31 | amzn-2025 | match | 52623 | 52623 | None |
| amzn-2025-long_term_debt-2025-12-31 | amzn-2025 | match | 65648 | 65648 | None |
| amzn-2025-additional_paid_in_capital-2024-12-31 | amzn-2025 | match | 120864 | 120864 | None |
| amzn-2025-additional_paid_in_capital-2025-12-31 | amzn-2025 | match | 140024 | 140024 | None |
| amzn-2025-retained_earnings-2024-12-31 | amzn-2025 | match | 172866 | 172866 | None |
| amzn-2025-retained_earnings-2025-12-31 | amzn-2025 | match | 250536 | 250536 | None |
| amzn-2025-total_equity-2024-12-31 | amzn-2025 | match | 285970 | 285970 | None |
| amzn-2025-total_equity-2025-12-31 | amzn-2025 | match | 411065 | 411065 | None |
| amzn-2025-total_liabilities_and_equity-2024-12-31 | amzn-2025 | match | 624894 | 624894 | None |
| amzn-2025-total_liabilities_and_equity-2025-12-31 | amzn-2025 | match | 818042 | 818042 | None |
| gs-2025-income_tax_expense-2025-12-31 | gs-2025 | match | 4676 | 4676 | None |
| gs-2025-income_tax_expense-2024-12-31 | gs-2025 | match | 4121 | 4121 | None |
| gs-2025-income_tax_expense-2023-12-31 | gs-2025 | match | 2223 | 2223 | None |
| gs-2025-basic_eps-2025-12-31 | gs-2025 | match | 51.95 | 51.95 | None |
| gs-2025-basic_eps-2024-12-31 | gs-2025 | match | 41.07 | 41.07 | None |
| gs-2025-basic_eps-2023-12-31 | gs-2025 | match | 23.05 | 23.05 | None |
| gs-2025-diluted_eps-2025-12-31 | gs-2025 | match | 51.32 | 51.32 | None |
| gs-2025-diluted_eps-2024-12-31 | gs-2025 | match | 40.54 | 40.54 | None |
| gs-2025-diluted_eps-2023-12-31 | gs-2025 | match | 22.87 | 22.87 | None |
| gs-2025-cash_and_equivalents-2025-12-31 | gs-2025 | match | 164259 | 164259 | None |
| gs-2025-cash_and_equivalents-2024-12-31 | gs-2025 | match | 182092 | 182092 | None |
| gs-2025-total_assets-2025-12-31 | gs-2025 | match | 1809320 | 1809320 | None |
| gs-2025-total_assets-2024-12-31 | gs-2025 | match | 1675972 | 1675972 | None |
| gs-2025-total_liabilities-2025-12-31 | gs-2025 | match | 1684348 | 1684348 | None |
| gs-2025-total_liabilities-2024-12-31 | gs-2025 | match | 1553976 | 1553976 | None |
| gs-2025-additional_paid_in_capital-2025-12-31 | gs-2025 | match | 61906 | 61906 | None |
| gs-2025-additional_paid_in_capital-2024-12-31 | gs-2025 | match | 61376 | 61376 | None |
| gs-2025-retained_earnings-2025-12-31 | gs-2025 | match | 165288 | 165288 | None |
| gs-2025-retained_earnings-2024-12-31 | gs-2025 | match | 153412 | 153412 | None |
| gs-2025-total_equity-2025-12-31 | gs-2025 | match | 124972 | 124972 | None |
| gs-2025-total_equity-2024-12-31 | gs-2025 | match | 121996 | 121996 | None |
| gs-2025-total_liabilities_and_equity-2025-12-31 | gs-2025 | match | 1809320 | 1809320 | None |
| gs-2025-total_liabilities_and_equity-2024-12-31 | gs-2025 | match | 1675972 | 1675972 | None |
| gs-2025-cfo_operating-2025-12-31 | gs-2025 | match | -45154 | -45154 | None |
| gs-2025-cfo_operating-2024-12-31 | gs-2025 | match | -13212 | -13212 | None |
| gs-2025-cfo_operating-2023-12-31 | gs-2025 | match | -12587 | -12587 | None |
| gs-2025-cfi_investing-2025-12-31 | gs-2025 | match | -44227 | -44227 | None |
| gs-2025-cfi_investing-2024-12-31 | gs-2025 | match | -49624 | -49624 | None |
| gs-2025-cfi_investing-2023-12-31 | gs-2025 | match | -17312 | -17312 | None |
| gs-2025-cff_financing-2025-12-31 | gs-2025 | match | 66100 | 66100 | None |
| gs-2025-cff_financing-2024-12-31 | gs-2025 | match | 7323 | 7323 | None |
| gs-2025-cff_financing-2023-12-31 | gs-2025 | match | 27800 | 27800 | None |
| meta-2024-cash_and_equivalents-2024-12-31 | meta-2024 | match | 43889 | 43889 | None |
| meta-2024-cash_and_equivalents-2023-12-31 | meta-2024 | match | 41862 | 41862 | None |
| meta-2024-accounts_receivable_net-2024-12-31 | meta-2024 | match | 16994 | 16994 | None |
| meta-2024-accounts_receivable_net-2023-12-31 | meta-2024 | match | 16169 | 16169 | None |
| meta-2024-total_current_assets-2024-12-31 | meta-2024 | match | 100045 | 100045 | None |
| meta-2024-total_current_assets-2023-12-31 | meta-2024 | match | 85365 | 85365 | None |
| meta-2024-goodwill-2024-12-31 | meta-2024 | match | 20654 | 20654 | None |
| meta-2024-goodwill-2023-12-31 | meta-2024 | match | 20654 | 20654 | None |
| meta-2024-total_assets-2024-12-31 | meta-2024 | match | 276054 | 276054 | None |
| meta-2024-total_assets-2023-12-31 | meta-2024 | match | 229623 | 229623 | None |
| meta-2024-total_current_liabilities-2024-12-31 | meta-2024 | match | 33596 | 33596 | None |
| meta-2024-total_current_liabilities-2023-12-31 | meta-2024 | match | 31960 | 31960 | None |
| meta-2024-long_term_debt-2024-12-31 | meta-2024 | match | 28826 | 28826 | None |
| meta-2024-long_term_debt-2023-12-31 | meta-2024 | match | 18385 | 18385 | None |
| meta-2024-total_liabilities-2024-12-31 | meta-2024 | match | 93417 | 93417 | None |
| meta-2024-total_liabilities-2023-12-31 | meta-2024 | match | 76455 | 76455 | None |
| meta-2024-additional_paid_in_capital-2024-12-31 | meta-2024 | match | 83228 | 83228 | None |
| meta-2024-additional_paid_in_capital-2023-12-31 | meta-2024 | match | 73253 | 73253 | None |
| meta-2024-retained_earnings-2024-12-31 | meta-2024 | match | 102506 | 102506 | None |
| meta-2024-retained_earnings-2023-12-31 | meta-2024 | match | 82070 | 82070 | None |
| meta-2024-total_equity-2024-12-31 | meta-2024 | match | 182637 | 182637 | None |
| meta-2024-total_equity-2023-12-31 | meta-2024 | match | 153168 | 153168 | None |
| meta-2024-total_liabilities_and_equity-2024-12-31 | meta-2024 | match | 276054 | 276054 | None |
| meta-2024-total_liabilities_and_equity-2023-12-31 | meta-2024 | match | 229623 | 229623 | None |
| meta-2024-operating_income-2024-12-31 | meta-2024 | match | 69380 | 69380 | None |
| meta-2024-operating_income-2023-12-31 | meta-2024 | match | 46751 | 46751 | None |
| meta-2024-operating_income-2022-12-31 | meta-2024 | match | 28944 | 28944 | None |
| meta-2024-income_tax_expense-2024-12-31 | meta-2024 | match | 8303 | 8303 | None |
| meta-2024-income_tax_expense-2023-12-31 | meta-2024 | match | 8330 | 8330 | None |
| meta-2024-income_tax_expense-2022-12-31 | meta-2024 | match | 5619 | 5619 | None |
| meta-2024-basic_eps-2024-12-31 | meta-2024 | match | 24.61 | 24.61 | None |
| meta-2024-basic_eps-2023-12-31 | meta-2024 | match | 15.19 | 15.19 | None |
| meta-2024-basic_eps-2022-12-31 | meta-2024 | match | 8.63 | 8.63 | None |
| meta-2024-diluted_eps-2024-12-31 | meta-2024 | match | 23.86 | 23.86 | None |
| meta-2024-diluted_eps-2023-12-31 | meta-2024 | match | 14.87 | 14.87 | None |
| meta-2024-diluted_eps-2022-12-31 | meta-2024 | match | 8.59 | 8.59 | None |
| meta-2024-cfo_operating-2024-12-31 | meta-2024 | match | 91328 | 91328 | None |
| meta-2024-cfo_operating-2023-12-31 | meta-2024 | match | 71113 | 71113 | None |
| meta-2024-cfo_operating-2022-12-31 | meta-2024 | match | 50475 | 50475 | None |
| meta-2024-cfi_investing-2024-12-31 | meta-2024 | match | -47150 | -47150 | None |
| meta-2024-cfi_investing-2023-12-31 | meta-2024 | match | -24495 | -24495 | None |
| meta-2024-cfi_investing-2022-12-31 | meta-2024 | match | -28970 | -28970 | None |
| meta-2024-cff_financing-2024-12-31 | meta-2024 | match | -40781 | -40781 | None |
| meta-2024-cff_financing-2023-12-31 | meta-2024 | match | -19500 | -19500 | None |
| meta-2024-cff_financing-2022-12-31 | meta-2024 | match | -22136 | -22136 | None |
| meta-2024-cash_and_equivalents-2022-12-31 | meta-2024 | match | 14681 | 14681 | None |
| wmt-2025-operating_income-2025-01-31 | wmt-2025 | match | 29348 | 29348 | None |
| wmt-2025-operating_income-2024-01-31 | wmt-2025 | match | 27012 | 27012 | None |
| wmt-2025-operating_income-2023-01-31 | wmt-2025 | match | 20428 | 20428 | None |
| wmt-2025-income_tax_expense-2025-01-31 | wmt-2025 | match | 6152 | 6152 | None |
| wmt-2025-income_tax_expense-2024-01-31 | wmt-2025 | match | 5578 | 5578 | None |
| wmt-2025-income_tax_expense-2023-01-31 | wmt-2025 | match | 5724 | 5724 | None |
| wmt-2025-basic_eps-2025-01-31 | wmt-2025 | match | 2.42 | 2.42 | None |
| wmt-2025-basic_eps-2024-01-31 | wmt-2025 | match | 1.92 | 1.92 | None |
| wmt-2025-basic_eps-2023-01-31 | wmt-2025 | match | 1.43 | 1.43 | None |
| wmt-2025-diluted_eps-2025-01-31 | wmt-2025 | match | 2.41 | 2.41 | None |
| wmt-2025-diluted_eps-2024-01-31 | wmt-2025 | match | 1.91 | 1.91 | None |
| wmt-2025-diluted_eps-2023-01-31 | wmt-2025 | match | 1.42 | 1.42 | None |
| wmt-2025-cash_and_equivalents-2025-01-31 | wmt-2025 | match | 9037 | 9037 | None |
| wmt-2025-cash_and_equivalents-2024-01-31 | wmt-2025 | match | 9867 | 9867 | None |
| wmt-2025-inventories-2025-01-31 | wmt-2025 | match | 56435 | 56435 | None |
| wmt-2025-inventories-2024-01-31 | wmt-2025 | match | 54892 | 54892 | None |
| wmt-2025-total_current_assets-2025-01-31 | wmt-2025 | match | 79458 | 79458 | None |
| wmt-2025-total_current_assets-2024-01-31 | wmt-2025 | match | 76877 | 76877 | None |
| wmt-2025-property_plant_equipment-2025-01-31 | wmt-2025 | match | 119993 | 119993 | None |
| wmt-2025-property_plant_equipment-2024-01-31 | wmt-2025 | match | 110810 | 110810 | None |
| wmt-2025-goodwill-2025-01-31 | wmt-2025 | match | 28792 | 28792 | None |
| wmt-2025-goodwill-2024-01-31 | wmt-2025 | match | 28113 | 28113 | None |
| wmt-2025-total_assets-2025-01-31 | wmt-2025 | match | 260823 | 260823 | None |
| wmt-2025-total_assets-2024-01-31 | wmt-2025 | match | 252399 | 252399 | None |
| wmt-2025-short_term_borrowings-2025-01-31 | wmt-2025 | match | 3068 | 3068 | None |
| wmt-2025-short_term_borrowings-2024-01-31 | wmt-2025 | match | 878 | 878 | None |
| wmt-2025-accounts_payable-2025-01-31 | wmt-2025 | match | 58666 | 58666 | None |
| wmt-2025-accounts_payable-2024-01-31 | wmt-2025 | match | 56812 | 56812 | None |
| wmt-2025-total_current_liabilities-2025-01-31 | wmt-2025 | match | 96584 | 96584 | None |
| wmt-2025-total_current_liabilities-2024-01-31 | wmt-2025 | match | 92415 | 92415 | None |
| wmt-2025-long_term_debt-2025-01-31 | wmt-2025 | match | 33401 | 33401 | None |
| wmt-2025-long_term_debt-2024-01-31 | wmt-2025 | match | 36132 | 36132 | None |
| wmt-2025-additional_paid_in_capital-2025-01-31 | wmt-2025 | match | 5503 | 5503 | None |
| wmt-2025-additional_paid_in_capital-2024-01-31 | wmt-2025 | match | 4544 | 4544 | None |
| wmt-2025-retained_earnings-2025-01-31 | wmt-2025 | match | 98313 | 98313 | None |
| wmt-2025-retained_earnings-2024-01-31 | wmt-2025 | match | 89814 | 89814 | None |
| wmt-2025-minority_interest-2025-01-31 | wmt-2025 | match | 6408 | 6408 | None |
| wmt-2025-minority_interest-2024-01-31 | wmt-2025 | match | 6488 | 6488 | None |
| wmt-2025-total_equity-2025-01-31 | wmt-2025 | match | 97421 | 97421 | None |
| wmt-2025-total_equity-2024-01-31 | wmt-2025 | match | 90349 | 90349 | None |
| wmt-2025-total_liabilities_and_equity-2025-01-31 | wmt-2025 | match | 260823 | 260823 | None |
| wmt-2025-total_liabilities_and_equity-2024-01-31 | wmt-2025 | match | 252399 | 252399 | None |
| wmt-2025-cfo_operating-2025-01-31 | wmt-2025 | match | 36443 | 36443 | None |
| wmt-2025-cfo_operating-2024-01-31 | wmt-2025 | match | 35726 | 35726 | None |
| wmt-2025-cfo_operating-2023-01-31 | wmt-2025 | match | 28841 | 28841 | None |
| wmt-2025-cfi_investing-2025-01-31 | wmt-2025 | match | -21379 | -21379 | None |
| wmt-2025-cfi_investing-2024-01-31 | wmt-2025 | match | -21287 | -21287 | None |
| wmt-2025-cfi_investing-2023-01-31 | wmt-2025 | match | -17722 | -17722 | None |
| wmt-2025-cff_financing-2025-01-31 | wmt-2025 | match | -14822 | -14822 | None |
| wmt-2025-cff_financing-2024-01-31 | wmt-2025 | match | -13414 | -13414 | None |
| wmt-2025-cff_financing-2023-01-31 | wmt-2025 | match | -17039 | -17039 | None |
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
| ashare-600036-2024-total_loans-2024 | ashare-600036-2024 | match | 6632548 | 6632548 | None |
| ashare-600036-2024-total_loans-2023 | ashare-600036-2024 | match | 6252755 | 6252755 | None |
| ashare-600036-2024-property_plant_equipment-2024 | ashare-600036-2024 | match | 123991 | 123991 | None |
| ashare-600036-2024-property_plant_equipment-2023 | ashare-600036-2024 | match | 110277 | 110277 | None |
| ashare-600036-2024-intangible_assets-2024 | ashare-600036-2024 | match | 6406 | 6406 | None |
| ashare-600036-2024-intangible_assets-2023 | ashare-600036-2024 | match | 7095 | 7095 | None |
| ashare-600036-2024-goodwill-2024 | ashare-600036-2024 | match | 9954 | 9954 | None |
| ashare-600036-2024-goodwill-2023 | ashare-600036-2024 | match | 9954 | 9954 | None |
| ashare-600036-2024-deferred_tax_assets-2024 | ashare-600036-2024 | match | 83674 | 83674 | None |
| ashare-600036-2024-deferred_tax_assets-2023 | ashare-600036-2024 | match | 90557 | 90557 | None |
| ashare-600036-2024-other_assets-2024 | ashare-600036-2024 | match | 57258 | 57258 | None |
| ashare-600036-2024-other_assets-2023 | ashare-600036-2024 | match | 54975 | 54975 | None |
| ashare-600036-2024-total_assets-2024 | ashare-600036-2024 | match | 12152036 | 12152036 | None |
| ashare-600036-2024-total_assets-2023 | ashare-600036-2024 | match | 11028483 | 11028483 | None |
| ashare-600036-2024-deposits-2024 | ashare-600036-2024 | match | 9195329 | 9195329 | None |
| ashare-600036-2024-deposits-2023 | ashare-600036-2024 | match | 8240498 | 8240498 | None |
| ashare-600036-2024-total_liabilities-2024 | ashare-600036-2024 | match | 10918561 | 10918561 | None |
| ashare-600036-2024-total_liabilities-2023 | ashare-600036-2024 | match | 9942754 | 9942754 | None |
| ashare-600036-2024-interest_income-2024 | ashare-600036-2024 | match | 374271 | 374271 | None |
| ashare-600036-2024-interest_income-2023 | ashare-600036-2024 | match | 375610 | 375610 | None |
| ashare-600036-2024-interest_expense-2024 | ashare-600036-2024 | match | -162994 | -162994 | None |
| ashare-600036-2024-interest_expense-2023 | ashare-600036-2024 | match | -160941 | -160941 | None |
| ashare-600036-2024-net_interest_income-2024 | ashare-600036-2024 | match | 211277 | 211277 | None |
| ashare-600036-2024-net_interest_income-2023 | ashare-600036-2024 | match | 214669 | 214669 | None |
| ashare-600036-2024-fee_commission_income-2024 | ashare-600036-2024 | match | 81040 | 81040 | None |
| ashare-600036-2024-fee_commission_income-2023 | ashare-600036-2024 | match | 92834 | 92834 | None |
| ashare-600036-2024-fee_commission_expense-2024 | ashare-600036-2024 | match | -8946 | -8946 | None |
| ashare-600036-2024-fee_commission_expense-2023 | ashare-600036-2024 | match | -8726 | -8726 | None |
| ashare-600036-2024-net_fee_commission_income-2024 | ashare-600036-2024 | match | 72094 | 72094 | None |
| ashare-600036-2024-net_fee_commission_income-2023 | ashare-600036-2024 | match | 84108 | 84108 | None |
| ashare-600036-2024-total_revenue-2024 | ashare-600036-2024 | match | 337488 | 337488 | None |
| ashare-600036-2024-total_revenue-2023 | ashare-600036-2024 | match | 339123 | 339123 | None |
| ashare-000333-2024-cash_and_equivalents-2024 | ashare-000333-2024 | match | 140410308 | 140410308 | None |
| ashare-000333-2024-cash_and_equivalents-2023 | ashare-000333-2024 | match | 81673846 | 81673846 | None |
| ashare-000333-2024-accounts_receivable_net-2024 | ashare-000333-2024 | match | 35798974 | 35798974 | None |
| ashare-000333-2024-accounts_receivable_net-2023 | ashare-000333-2024 | match | 32884739 | 32884739 | None |
| ashare-000333-2024-contract_assets-2024 | ashare-000333-2024 | match | 3499556 | 3499556 | None |
| ashare-000333-2024-contract_assets-2023 | ashare-000333-2024 | match | 4045925 | 4045925 | None |
| ashare-000333-2024-other_receivables-2024 | ashare-000333-2024 | match | 2077412 | 2077412 | None |
| ashare-000333-2024-other_receivables-2023 | ashare-000333-2024 | match | 2181878 | 2181878 | None |
| ashare-000333-2024-inventories-2024 | ashare-000333-2024 | match | 63339188 | 63339188 | None |
| ashare-000333-2024-inventories-2023 | ashare-000333-2024 | match | 47339255 | 47339255 | None |
| ashare-000333-2024-other_current_assets-2024 | ashare-000333-2024 | match | 39981584 | 39981584 | None |
| ashare-000333-2024-other_current_assets-2023 | ashare-000333-2024 | match | 62900891 | 62900891 | None |
| ashare-000333-2024-property_plant_equipment-2024 | ashare-000333-2024 | match | 33528908 | 33528908 | None |
| ashare-000333-2024-property_plant_equipment-2023 | ashare-000333-2024 | match | 30937963 | 30937963 | None |
| ashare-000333-2024-intangible_assets-2024 | ashare-000333-2024 | match | 17008978 | 17008978 | None |
| ashare-000333-2024-intangible_assets-2023 | ashare-000333-2024 | match | 18457736 | 18457736 | None |
| ashare-000333-2024-goodwill-2024 | ashare-000333-2024 | match | 29581014 | 29581014 | None |
| ashare-000333-2024-goodwill-2023 | ashare-000333-2024 | match | 30858237 | 30858237 | None |
| ashare-000333-2024-deferred_tax_assets-2024 | ashare-000333-2024 | match | 14074278 | 14074278 | None |
| ashare-000333-2024-deferred_tax_assets-2023 | ashare-000333-2024 | match | 12771150 | 12771150 | None |
| ashare-000333-2024-total_current_assets-2024 | ashare-000333-2024 | match | 215288067 | 215288067 | None |
| ashare-000333-2024-total_current_assets-2023 | ashare-000333-2024 | match | 204717204 | 204717204 | None |
| ashare-002594-2024-cash_and_equivalents-2024 | ashare-002594-2024 | match | 102738734 | 102738734 | None |
| ashare-002594-2024-cash_and_equivalents-2023 | ashare-002594-2024 | match | 109094408 | 109094408 | None |
| ashare-002594-2024-accounts_receivable_net-2024 | ashare-002594-2024 | match | 62298988 | 62298988 | None |
| ashare-002594-2024-accounts_receivable_net-2023 | ashare-002594-2024 | match | 61866019 | 61866019 | None |
| ashare-002594-2024-other_receivables-2024 | ashare-002594-2024 | match | 3616030 | 3616030 | None |
| ashare-002594-2024-other_receivables-2023 | ashare-002594-2024 | match | 2757912 | 2757912 | None |
| ashare-002594-2024-inventories-2024 | ashare-002594-2024 | match | 116036237 | 116036237 | None |
| ashare-002594-2024-inventories-2023 | ashare-002594-2024 | match | 87676748 | 87676748 | None |
| ashare-002594-2024-contract_assets-2024 | ashare-002594-2024 | match | 1410541 | 1410541 | None |
| ashare-002594-2024-contract_assets-2023 | ashare-002594-2024 | match | 2660319 | 2660319 | None |
| ashare-002594-2024-other_current_assets-2024 | ashare-002594-2024 | match | 17729184 | 17729184 | None |
| ashare-002594-2024-other_current_assets-2023 | ashare-002594-2024 | match | 13214802 | 13214802 | None |
| ashare-002594-2024-property_plant_equipment-2024 | ashare-002594-2024 | match | 262287302 | 262287302 | None |
| ashare-002594-2024-property_plant_equipment-2023 | ashare-002594-2024 | match | 230903820 | 230903820 | None |
| ashare-002594-2024-intangible_assets-2024 | ashare-002594-2024 | match | 38423925 | 38423925 | None |
| ashare-002594-2024-intangible_assets-2023 | ashare-002594-2024 | match | 37236261 | 37236261 | None |
| ashare-002594-2024-goodwill-2024 | ashare-002594-2024 | match | 4427571 | 4427571 | None |
| ashare-002594-2024-goodwill-2023 | ashare-002594-2024 | match | 4427571 | 4427571 | None |
| ashare-002594-2024-deferred_tax_assets-2024 | ashare-002594-2024 | match | 8559492 | 8559492 | None |
| ashare-002594-2024-deferred_tax_assets-2023 | ashare-002594-2024 | match | 6584422 | 6584422 | None |
| ashare-002594-2024-total_current_assets-2024 | ashare-002594-2024 | match | 412783611 | 412783611 | None |
| ashare-002594-2024-total_current_assets-2023 | ashare-002594-2024 | match | 377426224 | 377426224 | None |
| ashare-600276-2024-cash_and_equivalents-2024 | ashare-600276-2024 | match | 24815905657.75 | 24815905657.75 | None |
| ashare-600276-2024-cash_and_equivalents-2023 | ashare-600276-2024 | match | 20746104943.19 | 20746104943.19 | None |
| ashare-600276-2024-accounts_receivable_net-2024 | ashare-600276-2024 | match | 4914872611.28 | 4914872611.28 | None |
| ashare-600276-2024-accounts_receivable_net-2023 | ashare-600276-2024 | match | 5194493562.58 | 5194493562.58 | None |
| ashare-600276-2024-other_receivables-2024 | ashare-600276-2024 | match | 66413247.50 | 66413247.50 | None |
| ashare-600276-2024-other_receivables-2023 | ashare-600276-2024 | match | 438253339.88 | 438253339.88 | None |
| ashare-600276-2024-inventories-2024 | ashare-600276-2024 | match | 2417118478.12 | 2417118478.12 | None |
| ashare-600276-2024-inventories-2023 | ashare-600276-2024 | match | 2314026002.52 | 2314026002.52 | None |
| ashare-600276-2024-other_current_assets-2024 | ashare-600276-2024 | match | 435435740.94 | 435435740.94 | None |
| ashare-600276-2024-other_current_assets-2023 | ashare-600276-2024 | match | 334049541.52 | 334049541.52 | None |
| ashare-600276-2024-total_current_assets-2024 | ashare-600276-2024 | match | 35314927240.59 | 35314927240.59 | None |
| ashare-600276-2024-total_current_assets-2023 | ashare-600276-2024 | match | 31287471171.21 | 31287471171.21 | None |
| ashare-600276-2024-property_plant_equipment-2024 | ashare-600276-2024 | match | 5131973616.64 | 5131973616.64 | None |
| ashare-600276-2024-property_plant_equipment-2023 | ashare-600276-2024 | match | 5451452844.80 | 5451452844.80 | None |
| ashare-600276-2024-intangible_assets-2024 | ashare-600276-2024 | match | 1192307211.50 | 1192307211.50 | None |
| ashare-600276-2024-intangible_assets-2023 | ashare-600276-2024 | match | 883766937.39 | 883766937.39 | None |
| ashare-600276-2024-deferred_tax_assets-2024 | ashare-600276-2024 | match | 377174628.60 | 377174628.60 | None |
| ashare-600276-2024-deferred_tax_assets-2023 | ashare-600276-2024 | match | 320556160.87 | 320556160.87 | None |
| ashare-600276-2024-total_noncurrent_assets-2024 | ashare-600276-2024 | match | 14820718063.51 | 14820718063.51 | None |
| ashare-600276-2024-total_noncurrent_assets-2023 | ashare-600276-2024 | match | 12497035464.55 | 12497035464.55 | None |
| ashare-600276-2024-total_assets-2024 | ashare-600276-2024 | match | 50135645304.10 | 50135645304.10 | None |
| ashare-600276-2024-total_assets-2023 | ashare-600276-2024 | match | 43784506635.76 | 43784506635.76 | None |
| ashare-600276-2024-accounts_payable-2024 | ashare-600276-2024 | match | 1967259141.20 | 1967259141.20 | None |
| ashare-600276-2024-accounts_payable-2023 | ashare-600276-2024 | match | 1270418662.72 | 1270418662.72 | None |
| ashare-600276-2024-other_payables-2024 | ashare-600276-2024 | match | 1029985142.50 | 1029985142.50 | None |
| ashare-600276-2024-other_payables-2023 | ashare-600276-2024 | match | 608667928.16 | 608667928.16 | None |
| ashare-600276-2024-total_current_liabilities-2024 | ashare-600276-2024 | match | 3633595722.67 | 3633595722.67 | None |
| ashare-600276-2024-total_current_liabilities-2023 | ashare-600276-2024 | match | 2553658628.06 | 2553658628.06 | None |
| ashare-600276-2024-total_liabilities-2024 | ashare-600276-2024 | match | 4045394570.79 | 4045394570.79 | None |
| ashare-600276-2024-total_liabilities-2023 | ashare-600276-2024 | match | 2751420194.43 | 2751420194.43 | None |
| ashare-600031-2024-cash_and_equivalents-2024 | ashare-600031-2024 | match | 20383175 | 20383175 | None |
| ashare-600031-2024-cash_and_equivalents-2023 | ashare-600031-2024 | match | 18071827 | 18071827 | None |
| ashare-600031-2024-accounts_receivable_net-2024 | ashare-600031-2024 | match | 25516530 | 25516530 | None |
| ashare-600031-2024-accounts_receivable_net-2023 | ashare-600031-2024 | match | 24164729 | 24164729 | None |
| ashare-600031-2024-other_receivables-2024 | ashare-600031-2024 | match | 2942754 | 2942754 | None |
| ashare-600031-2024-other_receivables-2023 | ashare-600031-2024 | match | 3010898 | 3010898 | None |
| ashare-600031-2024-inventories-2024 | ashare-600031-2024 | match | 19947981 | 19947981 | None |
| ashare-600031-2024-inventories-2023 | ashare-600031-2024 | match | 19767762 | 19767762 | None |
| ashare-600031-2024-contract_assets-2024 | ashare-600031-2024 | match | 99206 | 99206 | None |
| ashare-600031-2024-contract_assets-2023 | ashare-600031-2024 | match | 67102 | 67102 | None |
| ashare-600031-2024-other_current_assets-2024 | ashare-600031-2024 | match | 8059789 | 8059789 | None |
| ashare-600031-2024-other_current_assets-2023 | ashare-600031-2024 | match | 7637688 | 7637688 | None |
| ashare-600031-2024-total_current_assets-2024 | ashare-600031-2024 | match | 101505319 | 101505319 | None |
| ashare-600031-2024-total_current_assets-2023 | ashare-600031-2024 | match | 97634345 | 97634345 | None |
| ashare-600031-2024-property_plant_equipment-2024 | ashare-600031-2024 | match | 22369348 | 22369348 | None |
| ashare-600031-2024-property_plant_equipment-2023 | ashare-600031-2024 | match | 23453244 | 23453244 | None |
| ashare-600031-2024-intangible_assets-2024 | ashare-600031-2024 | match | 4615277 | 4615277 | None |
| ashare-600031-2024-intangible_assets-2023 | ashare-600031-2024 | match | 4832179 | 4832179 | None |
| ashare-600031-2024-total_revenue-2024 | ashare-600031-2024 | match | 78383379 | 78383379 | None |
| ashare-600031-2024-total_revenue-2023 | ashare-600031-2024 | match | 74018936 | 74018936 | None |
| ashare-600031-2024-interest_income-2024 | ashare-600031-2024 | match | 609988 | 609988 | None |
| ashare-600031-2024-interest_income-2023 | ashare-600031-2024 | match | 797211 | 797211 | None |
| ashare-600031-2024-interest_expense-2024 | ashare-600031-2024 | match | 256435 | 256435 | None |
| ashare-600031-2024-interest_expense-2023 | ashare-600031-2024 | match | 377252 | 377252 | None |
| ashare-600031-2024-fee_commission_expense-2024 | ashare-600031-2024 | match | 6996 | 6996 | None |
| ashare-600031-2024-fee_commission_expense-2023 | ashare-600031-2024 | match | 14421 | 14421 | None |
| pg-2024-operating_income-2024-06-30 | pg-2024 | no_data | 18545 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-operating_income-2023-06-30 | pg-2024 | no_data | 18134 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-operating_income-2022-06-30 | pg-2024 | no_data | 17813 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-income_tax_expense-2024-06-30 | pg-2024 | no_data | 3787 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-income_tax_expense-2023-06-30 | pg-2024 | no_data | 3615 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-income_tax_expense-2022-06-30 | pg-2024 | no_data | 3202 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-basic_eps-2024-06-30 | pg-2024 | no_data | 6.18 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-basic_eps-2023-06-30 | pg-2024 | no_data | 6.07 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-basic_eps-2022-06-30 | pg-2024 | no_data | 6.00 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-diluted_eps-2024-06-30 | pg-2024 | no_data | 6.02 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-diluted_eps-2023-06-30 | pg-2024 | no_data | 5.90 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-diluted_eps-2022-06-30 | pg-2024 | no_data | 5.81 | None | 生产查询未返回相同指标/期间事实 |
| pg-2024-accounts_receivable_net-2024-06-30 | pg-2024 | match | 6118 | 6118 | None |
| pg-2024-accounts_receivable_net-2023-06-30 | pg-2024 | match | 5471 | 5471 | None |
| pg-2024-inventories-2024-06-30 | pg-2024 | match | 7016 | 7016 | None |
| pg-2024-inventories-2023-06-30 | pg-2024 | match | 7073 | 7073 | None |
| pg-2024-total_current_assets-2024-06-30 | pg-2024 | match | 24709 | 24709 | None |
| pg-2024-total_current_assets-2023-06-30 | pg-2024 | match | 22648 | 22648 | None |
| pg-2024-property_plant_equipment-2024-06-30 | pg-2024 | match | 22152 | 22152 | None |
| pg-2024-property_plant_equipment-2023-06-30 | pg-2024 | match | 21909 | 21909 | None |
| pg-2024-goodwill-2024-06-30 | pg-2024 | match | 40303 | 40303 | None |
| pg-2024-goodwill-2023-06-30 | pg-2024 | match | 40659 | 40659 | None |
| pg-2024-total_assets-2024-06-30 | pg-2024 | match | 122370 | 122370 | None |
| pg-2024-total_assets-2023-06-30 | pg-2024 | match | 120829 | 120829 | None |
| pg-2024-accounts_payable-2024-06-30 | pg-2024 | match | 15364 | 15364 | None |
| pg-2024-accounts_payable-2023-06-30 | pg-2024 | match | 14598 | 14598 | None |
| pg-2024-total_current_liabilities-2024-06-30 | pg-2024 | match | 33627 | 33627 | None |
| pg-2024-total_current_liabilities-2023-06-30 | pg-2024 | match | 35756 | 35756 | None |
| pg-2024-long_term_debt-2024-06-30 | pg-2024 | match | 25269 | 25269 | None |
| pg-2024-long_term_debt-2023-06-30 | pg-2024 | match | 24378 | 24378 | None |
| pg-2024-total_liabilities-2024-06-30 | pg-2024 | match | 71811 | 71811 | None |
| pg-2024-total_liabilities-2023-06-30 | pg-2024 | match | 73764 | 73764 | None |
| pg-2024-additional_paid_in_capital-2024-06-30 | pg-2024 | match | 67684 | 67684 | None |
| pg-2024-additional_paid_in_capital-2023-06-30 | pg-2024 | match | 66556 | 66556 | None |
| pg-2024-retained_earnings-2024-06-30 | pg-2024 | match | 123811 | 123811 | None |
| pg-2024-retained_earnings-2023-06-30 | pg-2024 | match | 118170 | 118170 | None |
| pg-2024-minority_interest-2024-06-30 | pg-2024 | match | 272 | 272 | None |
| pg-2024-minority_interest-2023-06-30 | pg-2024 | match | 288 | 288 | None |
| pg-2024-total_equity-2024-06-30 | pg-2024 | match | 50559 | 50559 | None |
| pg-2024-total_equity-2023-06-30 | pg-2024 | match | 47065 | 47065 | None |
| pg-2024-total_liabilities_and_equity-2024-06-30 | pg-2024 | match | 122370 | 122370 | None |
| pg-2024-total_liabilities_and_equity-2023-06-30 | pg-2024 | match | 120829 | 120829 | None |
| pg-2024-cfo_operating-2024-06-30 | pg-2024 | match | 19846 | 19846 | None |
| pg-2024-cfo_operating-2023-06-30 | pg-2024 | match | 16848 | 16848 | None |
| pg-2024-cfo_operating-2022-06-30 | pg-2024 | match | 16723 | 16723 | None |
| pg-2024-cfi_investing-2024-06-30 | pg-2024 | match | -3504 | -3504 | None |
| pg-2024-cfi_investing-2023-06-30 | pg-2024 | match | -3500 | -3500 | None |
| pg-2024-cfi_investing-2022-06-30 | pg-2024 | match | -4424 | -4424 | None |
| pg-2024-cff_financing-2024-06-30 | pg-2024 | match | -14855 | -14855 | None |
| pg-2024-cff_financing-2023-06-30 | pg-2024 | match | -12146 | -12146 | None |
| pg-2024-cff_financing-2022-06-30 | pg-2024 | match | -14876 | -14876 | None |
| pep-2024-operating_income-2024-12-28 | pep-2024 | match | 12887 | 12887 | None |
| pep-2024-operating_income-2023-12-30 | pep-2024 | match | 11986 | 11986 | None |
| pep-2024-operating_income-2022-12-31 | pep-2024 | match | 11512 | 11512 | None |
| pep-2024-income_tax_expense-2024-12-28 | pep-2024 | match | 2320 | 2320 | None |
| pep-2024-income_tax_expense-2023-12-30 | pep-2024 | match | 2262 | 2262 | None |
| pep-2024-income_tax_expense-2022-12-31 | pep-2024 | match | 1727 | 1727 | None |
| pep-2024-basic_eps-2024-12-28 | pep-2024 | match | 6.97 | 6.97 | None |
| pep-2024-basic_eps-2023-12-30 | pep-2024 | match | 6.59 | 6.59 | None |
| pep-2024-basic_eps-2022-12-31 | pep-2024 | match | 6.45 | 6.45 | None |
| pep-2024-diluted_eps-2024-12-28 | pep-2024 | match | 6.95 | 6.95 | None |
| pep-2024-diluted_eps-2023-12-30 | pep-2024 | match | 6.56 | 6.56 | None |
| pep-2024-diluted_eps-2022-12-31 | pep-2024 | match | 6.42 | 6.42 | None |
| pep-2024-cash_and_equivalents-2024-12-28 | pep-2024 | match | 8505 | 8505 | None |
| pep-2024-cash_and_equivalents-2023-12-30 | pep-2024 | match | 9711 | 9711 | None |
| pep-2024-short_term_investments-2024-12-28 | pep-2024 | match | 761 | 761 | None |
| pep-2024-short_term_investments-2023-12-30 | pep-2024 | match | 292 | 292 | None |
| pep-2024-inventories-2024-12-28 | pep-2024 | mismatch | 5306 | 2440 | 原格数值与 gold 不同 |
| pep-2024-inventories-2023-12-30 | pep-2024 | mismatch | 5334 | 2388 | 原格数值与 gold 不同 |
| pep-2024-total_current_assets-2024-12-28 | pep-2024 | match | 25826 | 25826 | None |
| pep-2024-total_current_assets-2023-12-30 | pep-2024 | match | 26950 | 26950 | None |
| pep-2024-property_plant_equipment-2024-12-28 | pep-2024 | match | 28008 | 28008 | None |
| pep-2024-property_plant_equipment-2023-12-30 | pep-2024 | match | 27039 | 27039 | None |
| pep-2024-intangible_assets-2024-12-28 | pep-2024 | match | 1102 | 1102 | None |
| pep-2024-intangible_assets-2023-12-30 | pep-2024 | match | 1199 | 1199 | None |
| pep-2024-goodwill-2024-12-28 | pep-2024 | match | 17534 | 17534 | None |
| pep-2024-goodwill-2023-12-30 | pep-2024 | match | 17728 | 17728 | None |
| pep-2024-total_assets-2024-12-28 | pep-2024 | match | 99467 | 99467 | None |
| pep-2024-total_assets-2023-12-30 | pep-2024 | match | 100495 | 100495 | None |
| pep-2024-total_current_liabilities-2024-12-28 | pep-2024 | match | 31536 | 31536 | None |
| pep-2024-total_current_liabilities-2023-12-30 | pep-2024 | match | 31647 | 31647 | None |
| pep-2024-long_term_debt-2024-12-28 | pep-2024 | match | 37224 | 37224 | None |
| pep-2024-long_term_debt-2023-12-30 | pep-2024 | match | 37595 | 37595 | None |
| pep-2024-total_liabilities-2024-12-28 | pep-2024 | match | 81296 | 81296 | None |
| pep-2024-total_liabilities-2023-12-30 | pep-2024 | match | 81858 | 81858 | None |
| pep-2024-retained_earnings-2024-12-28 | pep-2024 | match | 72266 | 72266 | None |
| pep-2024-retained_earnings-2023-12-30 | pep-2024 | match | 70035 | 70035 | None |
| pep-2024-minority_interest-2024-12-28 | pep-2024 | match | 130 | 130 | None |
| pep-2024-minority_interest-2023-12-30 | pep-2024 | match | 134 | 134 | None |
| pep-2024-total_equity-2024-12-28 | pep-2024 | match | 18171 | 18171 | None |
| pep-2024-total_equity-2023-12-30 | pep-2024 | match | 18637 | 18637 | None |
| pep-2024-total_liabilities_and_equity-2024-12-28 | pep-2024 | match | 99467 | 99467 | None |
| pep-2024-total_liabilities_and_equity-2023-12-30 | pep-2024 | match | 100495 | 100495 | None |
| ashare-600887-2024-cash_and_equivalents-2024 | ashare-600887-2024 | mismatch | 25404255558.60 | 8471582485.64 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-cash_and_equivalents-2023 | ashare-600887-2024 | mismatch | 43371541992.39 | 24010006919.26 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-accounts_receivable_net-2024 | ashare-600887-2024 | no_data | 2878402047.44 | None | 生产查询未返回相同指标/期间事实 |
| ashare-600887-2024-accounts_receivable_net-2023 | ashare-600887-2024 | no_data | 3084668398.14 | None | 生产查询未返回相同指标/期间事实 |
| ashare-600887-2024-other_receivables-2024 | ashare-600887-2024 | no_data | 125650067.32 | None | 生产查询未返回相同指标/期间事实 |
| ashare-600887-2024-other_receivables-2023 | ashare-600887-2024 | no_data | 194691604.87 | None | 生产查询未返回相同指标/期间事实 |
| ashare-600887-2024-inventories-2024 | ashare-600887-2024 | mismatch | 10744674420.37 | 3809752726.07 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-inventories-2023 | ashare-600887-2024 | mismatch | 12511775911.77 | 3266484998.35 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-other_current_assets-2024 | ashare-600887-2024 | mismatch | 17125476116.43 | 21640827728.00 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-other_current_assets-2023 | ashare-600887-2024 | mismatch | 6437519616.82 | 4865001869.44 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-total_current_assets-2024 | ashare-600887-2024 | match | 66619381426.38 | 66619381426.38 | None |
| ashare-600887-2024-total_current_assets-2023 | ashare-600887-2024 | match | 69355379950.11 | 69355379950.11 | None |
| ashare-600887-2024-property_plant_equipment-2024 | ashare-600887-2024 | mismatch | 34618503875.86 | 3546033781.62 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-property_plant_equipment-2023 | ashare-600887-2024 | mismatch | 35242168110.11 | 3668818445.52 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-intangible_assets-2024 | ashare-600887-2024 | mismatch | 4780055314.79 | 925430897.28 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-intangible_assets-2023 | ashare-600887-2024 | mismatch | 4729155819.58 | 888350027.66 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-goodwill-2024 | ashare-600887-2024 | no_data | 2336555144.44 | None | 生产查询未返回相同指标/期间事实 |
| ashare-600887-2024-goodwill-2023 | ashare-600887-2024 | no_data | 5160099488.23 | None | 生产查询未返回相同指标/期间事实 |
| ashare-600887-2024-deferred_tax_assets-2024 | ashare-600887-2024 | mismatch | 2074344858.28 | 583704835.59 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-deferred_tax_assets-2023 | ashare-600887-2024 | mismatch | 1699141666.44 | 496996457.19 | 返回事实的完整口径不匹配 |
| ashare-600887-2024-total_noncurrent_assets-2024 | ashare-600887-2024 | match | 87098622501.59 | 87098622501.59 | None |
| ashare-600887-2024-total_noncurrent_assets-2023 | ashare-600887-2024 | match | 82264872707.87 | 82264872707.87 | None |
| ashare-600887-2024-total_assets-2024 | ashare-600887-2024 | match | 153718003927.97 | 153718003927.97 | None |
| ashare-600887-2024-total_assets-2023 | ashare-600887-2024 | match | 151620252657.98 | 151620252657.98 | None |
| ashare-601088-2024-cash_and_equivalents-2024 | ashare-601088-2024 | match | 142415 | 142415 | None |
| ashare-601088-2024-cash_and_equivalents-2023 | ashare-601088-2024 | match | 149986 | 149986 | None |
| ashare-601088-2024-accounts_receivable_net-2024 | ashare-601088-2024 | match | 12466 | 12466 | None |
| ashare-601088-2024-accounts_receivable_net-2023 | ashare-601088-2024 | match | 11875 | 11875 | None |
| ashare-601088-2024-other_receivables-2024 | ashare-601088-2024 | match | 2378 | 2378 | None |
| ashare-601088-2024-other_receivables-2023 | ashare-601088-2024 | match | 2731 | 2731 | None |
| ashare-601088-2024-inventories-2024 | ashare-601088-2024 | match | 12482 | 12482 | None |
| ashare-601088-2024-inventories-2023 | ashare-601088-2024 | match | 12846 | 12846 | None |
| ashare-601088-2024-other_current_assets-2024 | ashare-601088-2024 | match | 7640 | 7640 | None |
| ashare-601088-2024-other_current_assets-2023 | ashare-601088-2024 | match | 7277 | 7277 | None |
| ashare-601088-2024-total_current_assets-2024 | ashare-601088-2024 | match | 205125 | 205125 | None |
| ashare-601088-2024-total_current_assets-2023 | ashare-601088-2024 | match | 198951 | 198951 | None |
| ashare-601088-2024-property_plant_equipment-2024 | ashare-601088-2024 | match | 257149 | 257149 | None |
| ashare-601088-2024-property_plant_equipment-2023 | ashare-601088-2024 | match | 256933 | 256933 | None |
| ashare-601088-2024-intangible_assets-2024 | ashare-601088-2024 | match | 64776 | 64776 | None |
| ashare-601088-2024-intangible_assets-2023 | ashare-601088-2024 | match | 61630 | 61630 | None |
| ashare-601088-2024-deferred_tax_assets-2024 | ashare-601088-2024 | match | 6165 | 6165 | None |
| ashare-601088-2024-deferred_tax_assets-2023 | ashare-601088-2024 | match | 5433 | 5433 | None |
| ashare-601088-2024-total_noncurrent_assets-2024 | ashare-601088-2024 | match | 452943 | 452943 | None |
| ashare-601088-2024-total_noncurrent_assets-2023 | ashare-601088-2024 | match | 431180 | 431180 | None |

## 真库提交、重放与回滚

```json
{
  "documents": [
    {
      "document_id": "aapl-2025",
      "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f",
      "pages": 1,
      "tables": 62,
      "active_facts": 88,
      "commit": {
        "written": 88,
        "superseded": 0,
        "rejected_conflicts": 2,
        "duplicates": 0,
        "gaps": 1,
        "unresolved_cells": 0,
        "conflict_details": [
          "marketable_securities 2025-09-27 'Marketable securities'：同批已有同口径事实（值 18763 ≠ 77723），保留先到者",
          "marketable_securities 2024-09-28 'Marketable securities'：同批已有同口径事实（值 35228 ≠ 91479），保留先到者"
        ],
        "duplicate_details": []
      },
      "extraction_gaps_written": 102,
      "gap_rows": 103,
      "accounted_gap_rows": 103,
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
        "duplicates": 88,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "marketable_securities: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "marketable_securities: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "net_sales 2025-09-27 'Total net sales'：库内已有同值事实，保留先到者",
          "net_sales 2024-09-28 'Total net sales'：库内已有同值事实，保留先到者",
          "net_sales 2023-09-30 'Total net sales'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2025-09-27 'Total cost of sales'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-09-28 'Total cost of sales'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-09-30 'Total cost of sales'：库内已有同值事实，保留先到者",
          "gross_profit 2025-09-27 'Gross margin'：库内已有同值事实，保留先到者",
          "gross_profit 2024-09-28 'Gross margin'：库内已有同值事实，保留先到者",
          "gross_profit 2023-09-30 'Gross margin'：库内已有同值事实，保留先到者",
          "research_and_development 2025-09-27 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2024-09-28 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2023-09-30 'Research and development'：库内已有同值事实，保留先到者",
          "general_and_administrative 2025-09-27 'Selling, general and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-09-28 'Selling, general and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-09-30 'Selling, general and administrative'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2025-09-27 'Total operating expenses'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2024-09-28 'Total operating expenses'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2023-09-30 'Total operating expenses'：库内已有同值事实，保留先到者",
          "operating_income 2025-09-27 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2024-09-28 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2023-09-30 'Operating income'：库内已有同值事实，保留先到者",
          "income_tax_expense 2025-09-27 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-09-28 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-09-30 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "net_income 2025-09-27 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2024-09-28 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2023-09-30 'Net income'：库内已有同值事实，保留先到者",
          "basic_eps 2025-09-27 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2024-09-28 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2023-09-30 'Basic'：库内已有同值事实，保留先到者",
          "diluted_eps 2025-09-27 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-09-28 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-09-30 'Diluted'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2025-09-27 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-09-28 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "marketable_securities 2025-09-27 'Marketable securities'：库内已有同值事实，保留先到者",
          "marketable_securities 2024-09-28 'Marketable securities'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2025-09-27 'Accounts receivable, net'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-09-28 'Accounts receivable, net'：库内已有同值事实，保留先到者",
          "inventories 2025-09-27 'Inventories'：库内已有同值事实，保留先到者",
          "inventories 2024-09-28 'Inventories'：库内已有同值事实，保留先到者",
          "other_current_assets 2025-09-27 'Other current assets'：库内已有同值事实，保留先到者",
          "other_current_assets 2024-09-28 'Other current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2025-09-27 'Total current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-09-28 'Total current assets'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2025-09-27 'Property, plant and equipment, net'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-09-28 'Property, plant and equipment, net'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2025-09-27 'Total non-current assets'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2024-09-28 'Total non-current assets'：库内已有同值事实，保留先到者",
          "total_assets 2025-09-27 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-09-28 'Total assets'：库内已有同值事实，保留先到者",
          "accounts_payable 2025-09-27 'Accounts payable'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-09-28 'Accounts payable'：库内已有同值事实，保留先到者",
          "deferred_revenue 2025-09-27 'Deferred revenue'：库内已有同值事实，保留先到者",
          "deferred_revenue 2024-09-28 'Deferred revenue'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2025-09-27 'Total current liabilities'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-09-28 'Total current liabilities'：库内已有同值事实，保留先到者",
          "long_term_debt 2025-09-27 'Term debt'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-09-28 'Term debt'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2025-09-27 'Total non-current liabilities'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2024-09-28 'Total non-current liabilities'：库内已有同值事实，保留先到者",
          "total_liabilities 2025-09-27 'Total liabilities'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-09-28 'Total liabilities'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2025-09-27 'Common stock and additional paid-in capital, $0.00001 par value: 50,400,000 shares authorized; 14,773,260 and 15,116,786 shares issued and outstanding, respectively'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-09-28 'Common stock and additional paid-in capital, $0.00001 par value: 50,400,000 shares authorized; 14,773,260 and 15,116,786 shares issued and outstanding, respectively'：库内已有同值事实，保留先到者",
          "retained_earnings 2025-09-27 'Accumulated deficit'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-09-28 'Accumulated deficit'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2025-09-27 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-09-28 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "total_equity 2025-09-27 \"Total shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2024-09-28 \"Total shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2025-09-27 \"Total liabilities and shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-09-28 \"Total liabilities and shareholders' equity\"：库内已有同值事实，保留先到者",
          "depreciation_amortization 2025-09-27 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2024-09-28 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2023-09-30 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "cfo_operating 2025-09-27 'Cash generated by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-09-28 'Cash generated by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-09-30 'Cash generated by operating activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2025-09-27 'Cash generated by investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-09-28 'Cash generated by investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-09-30 'Cash generated by investing activities'：库内已有同值事实，保留先到者",
          "share_repurchases 2025-09-27 'Repurchases of common stock'：库内已有同值事实，保留先到者",
          "share_repurchases 2024-09-28 'Repurchases of common stock'：库内已有同值事实，保留先到者",
          "share_repurchases 2023-09-30 'Repurchases of common stock'：库内已有同值事实，保留先到者",
          "cff_financing 2025-09-27 'Cash used in financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-09-28 'Cash used in financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-09-30 'Cash used in financing activities'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "HTML 唯一 inline XBRL 报告币种：USD",
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "msft-2025",
      "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5",
      "pages": 1,
      "tables": 83,
      "active_facts": 91,
      "commit": {
        "written": 91,
        "superseded": 0,
        "rejected_conflicts": 4,
        "duplicates": 0,
        "gaps": 2,
        "unresolved_cells": 0,
        "conflict_details": [
          "net_income 2024-06-30 'Net income'：同批已有同口径事实（值 88136 ≠ 88308），保留先到者",
          "net_income 2023-06-30 'Net income'：同批已有同口径事实（值 72361 ≠ 71383），保留先到者",
          "diluted_eps 2024-06-30 'Diluted earnings per share'：同批已有同口径事实（值 11.80 ≠ 11.82），保留先到者",
          "diluted_eps 2023-06-30 'Diluted earnings per share'：同批已有同口径事实（值 9.68 ≠ 9.55），保留先到者"
        ],
        "duplicate_details": []
      },
      "extraction_gaps_written": 138,
      "gap_rows": 140,
      "accounted_gap_rows": 140,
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
        "duplicates": 91,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "diluted_eps: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "diluted_eps: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "total_revenue 2025-06-30 'Total revenue'：库内已有同值事实，保留先到者",
          "total_revenue 2024-06-30 'Total revenue'：库内已有同值事实，保留先到者",
          "total_revenue 2023-06-30 'Total revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2025-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者",
          "gross_profit 2025-06-30 'Gross margin'：库内已有同值事实，保留先到者",
          "gross_profit 2024-06-30 'Gross margin'：库内已有同值事实，保留先到者",
          "gross_profit 2023-06-30 'Gross margin'：库内已有同值事实，保留先到者",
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
          "basic_eps 2025-06-30 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2024-06-30 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2023-06-30 'Basic'：库内已有同值事实，保留先到者",
          "diluted_eps 2025-06-30 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-06-30 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-06-30 'Diluted'：库内已有同值事实，保留先到者",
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
          "cfo_operating 2025-06-30 'Net cash from operations'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-06-30 'Net cash from operations'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-06-30 'Net cash from operations'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2025-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者",
          "cff_financing 2025-06-30 'Net cash used in financing'：库内已有同值事实，保留先到者",
          "cff_financing 2024-06-30 'Net cash used in financing'：库内已有同值事实，保留先到者",
          "cff_financing 2023-06-30 'Net cash used in financing'：库内已有同值事实，保留先到者",
          "cfi_investing 2025-06-30 'Net cash used in investing'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-06-30 'Net cash used in investing'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-06-30 'Net cash used in investing'：库内已有同值事实，保留先到者",
          "operating_income 2025-12-31 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 'Operating income'：库内已有同值事实，保留先到者",
          "net_income 2025-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者",
          "diluted_eps 2025-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "jpm-2025",
      "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d",
      "pages": 1,
      "tables": 679,
      "active_facts": 129,
      "commit": {
        "written": 129,
        "superseded": 0,
        "rejected_conflicts": 245,
        "duplicates": 36,
        "gaps": 118,
        "unresolved_cells": 0,
        "conflict_details": [
          "net_income 2025-12-31 'Net income applicable to common stockholders'：同批已有同口径事实（值 57048 ≠ 55681），保留先到者",
          "net_income 2024-12-31 'Net income applicable to common stockholders'：同批已有同口径事实（值 58471 ≠ 56868），保留先到者",
          "net_income 2023-12-31 'Net income applicable to common stockholders'：同批已有同口径事实（值 49552 ≠ 47760），保留先到者",
          "net_income 2025-12-31 'Net income per common share data Weighted-average basic shares'：同批已有同口径事实（值 57048 ≠ 2776.5），保留先到者",
          "net_income 2024-12-31 'Net income per common share data Weighted-average basic shares'：同批已有同口径事实（值 58471 ≠ 2873.9），保留先到者",
          "net_income 2023-12-31 'Net income per common share data Weighted-average basic shares'：同批已有同口径事实（值 49552 ≠ 2938.6），保留先到者",
          "net_income 2025-12-31 'Net income per common share data Weighted-average diluted shares'：同批已有同口径事实（值 57048 ≠ 2781.5），保留先到者",
          "net_income 2024-12-31 'Net income per common share data Weighted-average diluted shares'：同批已有同口径事实（值 58471 ≠ 2879.0），保留先到者",
          "net_income 2023-12-31 'Net income per common share data Weighted-average diluted shares'：同批已有同口径事实（值 49552 ≠ 2943.1），保留先到者",
          "deposits 2025-12-31 'Deposits (included $20,930 and $33,768 at fair value)'：同批已有同口径事实（值 321596 ≠ 2559320），保留先到者",
          "deposits 2024-12-31 'Deposits (included $20,930 and $33,768 at fair value)'：同批已有同口径事实（值 445945 ≠ 2406032），保留先到者",
          "deposits 2025-12-31 'Deposits with banks'：同批已有同口径事实（值 9751 ≠ 386384），保留先到者",
          "total_assets 2025-12-31 'Total assets'：同批已有同口径事实（值 710044 ≠ 4431624），保留先到者",
          "deposits 2025-12-31 'Interest-bearing deposits'：同批已有同口径事实（值 9751 ≠ 1902382），保留先到者",
          "short_term_borrowings 2025-12-31 'Short-term borrowings'：同批已有同口径事实（值 13656 ≠ 53612），保留先到者",
          "long_term_debt 2025-12-31 'Long-term debt'：同批已有同口径事实（值 254633 ≠ 350938），保留先到者",
          "deposits 2025-12-31 'Noninterest-bearing deposits'：同批已有同口径事实（值 9751 ≠ 604183），保留先到者",
          "total_liabilities 2025-12-31 'Total liabilities'：同批已有同口径事实（值 347606 ≠ 4078833），保留先到者",
          "total_equity 2025-12-31 \"Total stockholders' equity\"：同批已有同口径事实（值 362438 ≠ 352791），保留先到者",
          "total_liabilities_and_equity 2025-12-31 \"Total liabilities and stockholders' equity\"：同批已有同口径事实（值 710044 ≠ 4431624），保留先到者",
          "deposits 2025-12-31 'Deposits'：同批已有同口径事实（值 321596 ≠ 2559320），保留先到者",
          "deposits 2024-12-31 'Deposits'：同批已有同口径事实（值 445945 ≠ 2406032），保留先到者",
          "other_income 2024-12-31 'Other income'：同批已有同口径事实（值 12462 ≠ 8883），保留先到者",
          "other_income 2023-12-31 'Other income'：同批已有同口径事实（值 5609 ≠ 2560），保留先到者",
          "noninterest_revenue 2024-12-31 'Total noninterest revenue'：同批已有同口径事实（值 84973 ≠ 89713），保留先到者",
          "noninterest_revenue 2023-12-31 'Total noninterest revenue'：同批已有同口径事实（值 68837 ≠ 2560），保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批已有同口径事实（值 92583 ≠ 95868），保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：同批已有同口径事实（值 89267 ≠ 477），保留先到者",
          "total_revenue 2024-12-31 'Total net revenue'：同批已有同口径事实（值 177556 ≠ 185581），保留先到者",
          "total_revenue 2023-12-31 'Total net revenue'：同批已有同口径事实（值 158104 ≠ 3037），保留先到者",
          "total_noninterest_expense 2024-12-31 'Total noninterest expense'：同批已有同口径事实（值 91797 ≠ 95640），保留先到者",
          "total_noninterest_expense 2023-12-31 'Total noninterest expense'：同批已有同口径事实（值 87172 ≠ 91797），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 10678 ≠ 14212），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 9320 ≠ 10678），保留先到者",
          "income_before_tax 2024-12-31 'Income before income tax expense'：同批已有同口径事实（值 75081 ≠ 75729），保留先到者",
          "income_before_tax 2023-12-31 'Income before income tax expense'：同批已有同口径事实（值 61612 ≠ 3037），保留先到者",
          "income_tax_expense 2024-12-31 'Income tax expense'：同批已有同口径事实（值 16610 ≠ 18681），保留先到者",
          "income_tax_expense 2023-12-31 'Income tax expense'：同批已有同口径事实（值 12060 ≠ 3037），保留先到者",
          "net_income 2024-12-31 'Net income'：同批已有同口径事实（值 58471 ≠ 57048），保留先到者",
          "net_income 2023-12-31 'Net income'：同批已有同口径事实（值 49552 ≠ 58471），保留先到者",
          "total_revenue 2025-12-31 'Total net revenue'：同批已有同口径事实（值 182447 ≠ 76029），保留先到者",
          "total_revenue 2024-12-31 'Total net revenue'：同批已有同口径事实（值 177556 ≠ 71507），保留先到者",
          "total_revenue 2023-12-31 'Total net revenue'：同批已有同口径事实（值 158104 ≠ 70148），保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense'：同批已有同口径事实（值 95640 ≠ 40267），保留先到者",
          "total_noninterest_expense 2024-12-31 'Total noninterest expense'：同批已有同口径事实（值 91797 ≠ 38036），保留先到者",
          "total_noninterest_expense 2023-12-31 'Total noninterest expense'：同批已有同口径事实（值 87172 ≠ 34819），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 14212 ≠ 11493），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 10678 ≠ 9974），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 9320 ≠ 6899），保留先到者",
          "net_income 2025-12-31 'Net income'：同批已有同口径事实（值 57048 ≠ 18245），保留先到者",
          "net_income 2024-12-31 'Net income'：同批已有同口径事实（值 58471 ≠ 17603），保留先到者",
          "net_income 2023-12-31 'Net income'：同批已有同口径事实（值 49552 ≠ 21232），保留先到者",
          "total_revenue 2025-12-31 'Total net revenue'：同批已有同口径事实（值 182447 ≠ 7025），保留先到者",
          "total_revenue 2024-12-31 'Total net revenue'：同批已有同口径事实（值 177556 ≠ 17394），保留先到者",
          "total_revenue 2023-12-31 'Total net revenue'：同批已有同口径事实（值 158104 ≠ 8038），保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense'：同批已有同口径事实（值 95640 ≠ 1825），保留先到者",
          "total_noninterest_expense 2024-12-31 'Total noninterest expense'：同批已有同口径事实（值 91797 ≠ 3994），保留先到者",
          "total_noninterest_expense 2023-12-31 'Total noninterest expense'：同批已有同口径事实（值 87172 ≠ 5601），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 14212 ≠ 7），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 10678 ≠ 10），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 9320 ≠ 171），保留先到者",
          "net_income 2025-12-31 'Net income'：同批已有同口径事实（值 57048 ≠ 4520），保留先到者",
          "net_income 2024-12-31 'Net income'：同批已有同口径事实（值 58471 ≠ 10601），保留先到者",
          "net_income 2023-12-31 'Net income'：同批已有同口径事实（值 49552 ≠ 2821），保留先到者",
          "other_income 2025-12-31 'All other income(a)'：同批已有同口径事实（值 6174 ≠ 5901），保留先到者",
          "other_income 2024-12-31 'All other income(a)'：同批已有同口径事实（值 12462 ≠ 4731），保留先到者",
          "other_income 2023-12-31 'All other income(a)'：同批已有同口径事实（值 5609 ≠ 4773），保留先到者",
          "noninterest_revenue 2025-12-31 'Noninterest revenue'：同批已有同口径事实（值 87004 ≠ 17795），保留先到者",
          "noninterest_revenue 2024-12-31 'Noninterest revenue'：同批已有同口径事实（值 84973 ≠ 16649），保留先到者",
          "noninterest_revenue 2023-12-31 'Noninterest revenue'：同批已有同口径事实（值 68837 ≠ 15118），保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批已有同口径事实（值 95443 ≠ 58234），保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批已有同口径事实（值 92583 ≠ 54858），保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：同批已有同口径事实（值 89267 ≠ 55030），保留先到者",
          "total_revenue 2025-12-31 'Total net revenue'：同批已有同口径事实（值 182447 ≠ 76029），保留先到者",
          "total_revenue 2024-12-31 'Total net revenue'：同批已有同口径事实（值 177556 ≠ 71507），保留先到者",
          "total_revenue 2023-12-31 'Total net revenue'：同批已有同口径事实（值 158104 ≠ 70148），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 14212 ≠ 11493），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 10678 ≠ 9974），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 9320 ≠ 6899），保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense'：同批已有同口径事实（值 95640 ≠ 40267），保留先到者",
          "total_noninterest_expense 2024-12-31 'Total noninterest expense'：同批已有同口径事实（值 91797 ≠ 38036），保留先到者",
          "total_noninterest_expense 2023-12-31 'Total noninterest expense'：同批已有同口径事实（值 87172 ≠ 34819），保留先到者",
          "income_before_tax 2025-12-31 'Income before income tax expense'：同批已有同口径事实（值 72595 ≠ 24269），保留先到者",
          "income_before_tax 2024-12-31 'Income before income tax expense'：同批已有同口径事实（值 75081 ≠ 23497），保留先到者",
          "income_before_tax 2023-12-31 'Income before income tax expense'：同批已有同口径事实（值 61612 ≠ 28430），保留先到者",
          "income_tax_expense 2025-12-31 'Income tax expense'：同批已有同口径事实（值 15547 ≠ 6024），保留先到者",
          "income_tax_expense 2024-12-31 'Income tax expense'：同批已有同口径事实（值 16610 ≠ 5894），保留先到者",
          "income_tax_expense 2023-12-31 'Income tax expense'：同批已有同口径事实（值 12060 ≠ 7198），保留先到者",
          "net_income 2025-12-31 'Net income'：同批已有同口径事实（值 57048 ≠ 18245），保留先到者",
          "net_income 2024-12-31 'Net income'：同批已有同口径事实（值 58471 ≠ 17603），保留先到者",
          "net_income 2023-12-31 'Net income'：同批已有同口径事实（值 49552 ≠ 21232），保留先到者",
          "other_income 2025-12-31 'All other income'：同批已有同口径事实（值 6174 ≠ 3207），保留先到者",
          "other_income 2024-12-31 'All other income'：同批已有同口径事实（值 12462 ≠ 3253），保留先到者",
          "other_income 2023-12-31 'All other income'：同批已有同口径事实（值 5609 ≠ 2869），保留先到者",
          "noninterest_revenue 2025-12-31 'Noninterest revenue'：同批已有同口径事实（值 87004 ≠ 53766），保留先到者",
          "noninterest_revenue 2024-12-31 'Noninterest revenue'：同批已有同口径事实（值 84973 ≠ 48253），保留先到者",
          "noninterest_revenue 2023-12-31 'Noninterest revenue'：同批已有同口径事实（值 68837 ≠ 43809），保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批已有同口径事实（值 95443 ≠ 24688），保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批已有同口径事实（值 92583 ≠ 21861），保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：同批已有同口径事实（值 89267 ≠ 20544），保留先到者",
          "total_revenue 2025-12-31 'Total net revenue(a)'：同批已有同口径事实（值 182447 ≠ 78454），保留先到者",
          "total_revenue 2024-12-31 'Total net revenue(a)'：同批已有同口径事实（值 177556 ≠ 70114），保留先到者",
          "total_revenue 2023-12-31 'Total net revenue(a)'：同批已有同口径事实（值 158104 ≠ 64353），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 14212 ≠ 2615），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 10678 ≠ 762），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 9320 ≠ 2091），保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense'：同批已有同口径事实（值 95640 ≠ 38216），保留先到者",
          "total_noninterest_expense 2024-12-31 'Total noninterest expense'：同批已有同口径事实（值 91797 ≠ 35353），保留先到者",
          "total_noninterest_expense 2023-12-31 'Total noninterest expense'：同批已有同口径事实（值 87172 ≠ 33972），保留先到者",
          "income_before_tax 2025-12-31 'Income before income tax expense'：同批已有同口径事实（值 72595 ≠ 37623），保留先到者",
          "income_before_tax 2024-12-31 'Income before income tax expense'：同批已有同口径事实（值 75081 ≠ 33999），保留先到者",
          "income_before_tax 2023-12-31 'Income before income tax expense'：同批已有同口径事实（值 61612 ≠ 28290），保留先到者",
          "income_tax_expense 2025-12-31 'Income tax expense'：同批已有同口径事实（值 15547 ≠ 9862），保留先到者",
          "income_tax_expense 2024-12-31 'Income tax expense'：同批已有同口径事实（值 16610 ≠ 9153），保留先到者",
          "income_tax_expense 2023-12-31 'Income tax expense'：同批已有同口径事实（值 12060 ≠ 8018），保留先到者",
          "net_income 2025-12-31 'Net income'：同批已有同口径事实（值 57048 ≠ 27761），保留先到者",
          "net_income 2024-12-31 'Net income'：同批已有同口径事实（值 58471 ≠ 24846），保留先到者",
          "net_income 2023-12-31 'Net income'：同批已有同口径事实（值 49552 ≠ 20272），保留先到者",
          "other_income 2025-12-31 'All other income(a)'：同批已有同口径事实（值 6174 ≠ 563），保留先到者",
          "other_income 2024-12-31 'All other income(a)'：同批已有同口径事实（值 12462 ≠ 456），保留先到者",
          "other_income 2023-12-31 'All other income(a)'：同批已有同口径事实（值 5609 ≠ 1037），保留先到者",
          "noninterest_revenue 2025-12-31 'Noninterest revenue'：同批已有同口径事实（值 87004 ≠ 17241），保留先到者",
          "noninterest_revenue 2024-12-31 'Noninterest revenue'：同批已有同口径事实（值 84973 ≠ 15023），保留先到者",
          "noninterest_revenue 2023-12-31 'Noninterest revenue'：同批已有同口径事实（值 68837 ≠ 13560），保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批已有同口径事实（值 95443 ≠ 6832），保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批已有同口径事实（值 92583 ≠ 6555），保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：同批已有同口径事实（值 89267 ≠ 6267），保留先到者",
          "total_revenue 2025-12-31 'Total net revenue'：同批已有同口径事实（值 182447 ≠ 24073），保留先到者",
          "total_revenue 2024-12-31 'Total net revenue'：同批已有同口径事实（值 177556 ≠ 21578），保留先到者",
          "total_revenue 2023-12-31 'Total net revenue'：同批已有同口径事实（值 158104 ≠ 19827），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 14212 ≠ 97），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 10678 ≠ -68），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 9320 ≠ 159），保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense'：同批已有同口径事实（值 95640 ≠ 15332），保留先到者",
          "total_noninterest_expense 2024-12-31 'Total noninterest expense'：同批已有同口径事实（值 91797 ≠ 14414），保留先到者",
          "total_noninterest_expense 2023-12-31 'Total noninterest expense'：同批已有同口径事实（值 87172 ≠ 12780），保留先到者",
          "income_before_tax 2025-12-31 'Income before income tax expense'：同批已有同口径事实（值 72595 ≠ 8644），保留先到者",
          "income_before_tax 2024-12-31 'Income before income tax expense'：同批已有同口径事实（值 75081 ≠ 7232），保留先到者",
          "income_before_tax 2023-12-31 'Income before income tax expense'：同批已有同口径事实（值 61612 ≠ 6888），保留先到者",
          "income_tax_expense 2025-12-31 'Income tax expense'：同批已有同口径事实（值 15547 ≠ 2122），保留先到者",
          "income_tax_expense 2024-12-31 'Income tax expense'：同批已有同口径事实（值 16610 ≠ 1811），保留先到者",
          "income_tax_expense 2023-12-31 'Income tax expense'：同批已有同口径事实（值 12060 ≠ 1661），保留先到者",
          "net_income 2025-12-31 'Net income'：同批已有同口径事实（值 57048 ≠ 6522），保留先到者",
          "net_income 2024-12-31 'Net income'：同批已有同口径事实（值 58471 ≠ 5421），保留先到者",
          "net_income 2023-12-31 'Net income'：同批已有同口径事实（值 49552 ≠ 5227），保留先到者",
          "other_income 2025-12-31 'All other income'：同批已有同口径事实（值 6174 ≠ 1308），保留先到者",
          "other_income 2024-12-31 'All other income'：同批已有同口径事实（值 12462 ≠ 8476），保留先到者",
          "other_income 2023-12-31 'All other income'：同批已有同口径事实（值 5609 ≠ 3010），保留先到者",
          "noninterest_revenue 2025-12-31 'Noninterest revenue'：同批已有同口径事实（值 87004 ≠ 911），保留先到者",
          "noninterest_revenue 2024-12-31 'Noninterest revenue'：同批已有同口径事实（值 84973 ≠ 7608），保留先到者",
          "noninterest_revenue 2023-12-31 'Noninterest revenue'：同批已有同口径事实（值 68837 ≠ 132），保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批已有同口径事实（值 95443 ≠ 6114），保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批已有同口径事实（值 92583 ≠ 9786），保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：同批已有同口径事实（值 89267 ≠ 7906），保留先到者",
          "total_revenue 2025-12-31 'Total net revenue(a)'：同批已有同口径事实（值 182447 ≠ 7025），保留先到者",
          "total_revenue 2024-12-31 'Total net revenue(a)'：同批已有同口径事实（值 177556 ≠ 17394），保留先到者",
          "total_revenue 2023-12-31 'Total net revenue(a)'：同批已有同口径事实（值 158104 ≠ 8038），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 14212 ≠ 7），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 10678 ≠ 10），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 9320 ≠ 171），保留先到者",
          "income_before_tax 2025-12-31 'Income before income tax expense'：同批已有同口径事实（值 72595 ≠ 5193），保留先到者",
          "income_before_tax 2024-12-31 'Income before income tax expense'：同批已有同口径事实（值 75081 ≠ 13390），保留先到者",
          "income_before_tax 2023-12-31 'Income before income tax expense'：同批已有同口径事实（值 61612 ≠ 2266），保留先到者",
          "income_tax_expense 2025-12-31 'Income tax expense/(benefit)'：同批已有同口径事实（值 15547 ≠ 673），保留先到者",
          "income_tax_expense 2024-12-31 'Income tax expense/(benefit)'：同批已有同口径事实（值 16610 ≠ 2789），保留先到者",
          "income_tax_expense 2023-12-31 'Income tax expense/(benefit)'：同批已有同口径事实（值 12060 ≠ -555），保留先到者",
          "net_income 2025-12-31 'Total net income'：同批已有同口径事实（值 57048 ≠ 4520），保留先到者",
          "net_income 2024-12-31 'Total net income'：同批已有同口径事实（值 58471 ≠ 10601），保留先到者",
          "net_income 2023-12-31 'Total net income'：同批已有同口径事实（值 49552 ≠ 2821），保留先到者",
          "noninterest_revenue 2025-12-31 'Noninterest revenue'：同批已有同口径事实（值 87004 ≠ 17795），保留先到者",
          "noninterest_revenue 2024-12-31 'Noninterest revenue'：同批已有同口径事实（值 84973 ≠ 16649），保留先到者",
          "noninterest_revenue 2023-12-31 'Noninterest revenue'：同批已有同口径事实（值 68837 ≠ 15118），保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批已有同口径事实（值 95443 ≠ 58234），保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批已有同口径事实（值 92583 ≠ 54858），保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：同批已有同口径事实（值 89267 ≠ 55030），保留先到者",
          "total_revenue 2025-12-31 'Total net revenue'：同批已有同口径事实（值 182447 ≠ 76029），保留先到者",
          "total_revenue 2024-12-31 'Total net revenue'：同批已有同口径事实（值 177556 ≠ 71507），保留先到者",
          "total_revenue 2023-12-31 'Total net revenue'：同批已有同口径事实（值 158104 ≠ 70148），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 14212 ≠ 11493），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 10678 ≠ 9974），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 9320 ≠ 6899），保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense'：同批已有同口径事实（值 95640 ≠ 40267），保留先到者",
          "total_noninterest_expense 2024-12-31 'Total noninterest expense'：同批已有同口径事实（值 91797 ≠ 38036），保留先到者",
          "total_noninterest_expense 2023-12-31 'Total noninterest expense'：同批已有同口径事实（值 87172 ≠ 34819），保留先到者",
          "income_tax_expense 2025-12-31 'Income tax expense/(benefit)'：同批已有同口径事实（值 15547 ≠ 6024），保留先到者",
          "income_tax_expense 2024-12-31 'Income tax expense/(benefit)'：同批已有同口径事实（值 16610 ≠ 5894），保留先到者",
          "income_tax_expense 2023-12-31 'Income tax expense/(benefit)'：同批已有同口径事实（值 12060 ≠ 7198），保留先到者",
          "net_income 2025-12-31 'Net income'：同批已有同口径事实（值 57048 ≠ 18245），保留先到者",
          "net_income 2024-12-31 'Net income'：同批已有同口径事实（值 58471 ≠ 17603），保留先到者",
          "net_income 2023-12-31 'Net income'：同批已有同口径事实（值 49552 ≠ 21232），保留先到者",
          "total_loans 2025-12-31 'Loans'：同批已有同口径事实（值 1493429 ≠ 11782），保留先到者",
          "total_loans 2025-12-31 'Loans'：同批已有同口径事实（值 1493429 ≠ 67622），保留先到者",
          "other_assets 2025-12-31 'Other assets(e)'：同批已有同口径事实（值 198775 ≠ 6864），保留先到者",
          "deposits 2025-12-31 'Deposits'：同批已有同口径事实（值 321596 ≠ 18574），保留先到者",
          "short_term_borrowings 2025-12-31 'Short-term borrowings'：同批已有同口径事实（值 64776 ≠ 26902），保留先到者",
          "accounts_payable 2025-12-31 'Accounts payable and other liabilities'：同批已有同口径事实（值 316794 ≠ 3967），保留先到者",
          "long_term_debt 2025-12-31 'Long-term debt'：同批已有同口径事实（值 435206 ≠ 87886），保留先到者",
          "total_loans 2024-12-31 'Loans'：同批已有同口径事实（值 1347988 ≠ 10228），保留先到者",
          "total_loans 2024-12-31 'Loans'：同批已有同口径事实（值 1347988 ≠ 38934），保留先到者",
          "other_assets 2024-12-31 'Other assets(e)'：同批已有同口径事实（值 178197 ≠ 5732），保留先到者",
          "deposits 2024-12-31 'Deposits'：同批已有同口径事实（值 445945 ≠ 31583），保留先到者",
          "short_term_borrowings 2024-12-31 'Short-term borrowings'：同批已有同口径事实（值 52893 ≠ 23045），保留先到者",
          "accounts_payable 2024-12-31 'Accounts payable and other liabilities'：同批已有同口径事实（值 280672 ≠ 3100），保留先到者",
          "long_term_debt 2024-12-31 'Long-term debt'：同批已有同口径事实（值 401418 ≠ 66216），保留先到者",
          "total_loans 2025-12-31 'Loans'：同批已有同口径事实（值 1493429 ≠ 618），保留先到者",
          "other_assets 2025-12-31 'Other assets(a)'：同批已有同口径事实（值 198775 ≠ 8），保留先到者",
          "accounts_payable 2025-12-31 'Accounts payable and other liabilities'：同批已有同口径事实（值 316794 ≠ 5），保留先到者",
          "total_loans 2024-12-31 'Loans'：同批已有同口径事实（值 1347988 ≠ 738），保留先到者",
          "other_assets 2024-12-31 'Other assets'：同批已有同口径事实（值 178197 ≠ 9），保留先到者",
          "total_revenue 2025-12-31 'Europe/Middle East/Africa'：同批已有同口径事实（值 182447 ≠ 24478），保留先到者",
          "total_revenue 2025-12-31 'Asia-Pacific'：同批已有同口径事实（值 182447 ≠ 14065），保留先到者",
          "total_revenue 2025-12-31 'Latin America/Caribbean'：同批已有同口径事实（值 182447 ≠ 4215），保留先到者",
          "total_revenue 2025-12-31 'Total international'：同批已有同口径事实（值 182447 ≠ 42758），保留先到者",
          "total_revenue 2025-12-31 'North America(a)'：同批已有同口径事实（值 182447 ≠ 139689），保留先到者",
          "total_revenue 2024-12-31 'Europe/Middle East/Africa'：同批已有同口径事实（值 177556 ≠ 22353），保留先到者",
          "total_revenue 2024-12-31 'Asia-Pacific'：同批已有同口径事实（值 177556 ≠ 11995），保留先到者",
          "total_revenue 2024-12-31 'Latin America/Caribbean'：同批已有同口径事实（值 177556 ≠ 3885），保留先到者",
          "total_revenue 2024-12-31 'Total international'：同批已有同口径事实（值 177556 ≠ 38233），保留先到者",
          "total_revenue 2024-12-31 'North America(a)'：同批已有同口径事实（值 177556 ≠ 139323），保留先到者",
          "total_revenue 2023-12-31 'Europe/Middle East/Africa'：同批已有同口径事实（值 158104 ≠ 20974），保留先到者",
          "total_revenue 2023-12-31 'Asia-Pacific'：同批已有同口径事实（值 158104 ≠ 10605），保留先到者",
          "total_revenue 2023-12-31 'Latin America/Caribbean'：同批已有同口径事实（值 158104 ≠ 3294），保留先到者",
          "total_revenue 2023-12-31 'Total international'：同批已有同口径事实（值 158104 ≠ 34873），保留先到者",
          "total_revenue 2023-12-31 'North America(a)'：同批已有同口径事实（值 158104 ≠ 123231），保留先到者",
          "noninterest_revenue 2025-12-31 'Noninterest revenue'：同批已有同口径事实（值 87004 ≠ 911），保留先到者",
          "noninterest_revenue 2024-12-31 'Noninterest revenue'：同批已有同口径事实（值 84973 ≠ 7608），保留先到者",
          "noninterest_revenue 2023-12-31 'Noninterest revenue'：同批已有同口径事实（值 68837 ≠ 132），保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批已有同口径事实（值 95443 ≠ 6114），保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批已有同口径事实（值 92583 ≠ 9786），保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：同批已有同口径事实（值 89267 ≠ 7906），保留先到者",
          "total_revenue 2025-12-31 'Total net revenue'：同批已有同口径事实（值 182447 ≠ 7025），保留先到者",
          "total_revenue 2024-12-31 'Total net revenue'：同批已有同口径事实（值 177556 ≠ 17394），保留先到者",
          "total_revenue 2023-12-31 'Total net revenue'：同批已有同口径事实（值 158104 ≠ 8038），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 14212 ≠ 7），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 10678 ≠ 10），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 9320 ≠ 171），保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense(d)'：同批已有同口径事实（值 95640 ≠ 1825），保留先到者",
          "total_noninterest_expense 2024-12-31 'Total noninterest expense(d)'：同批已有同口径事实（值 91797 ≠ 3994），保留先到者",
          "total_noninterest_expense 2023-12-31 'Total noninterest expense(d)'：同批已有同口径事实（值 87172 ≠ 5601），保留先到者",
          "income_tax_expense 2025-12-31 'Income tax expense/(benefit)'：同批已有同口径事实（值 15547 ≠ 673），保留先到者",
          "income_tax_expense 2024-12-31 'Income tax expense/(benefit)'：同批已有同口径事实（值 16610 ≠ 2789），保留先到者",
          "income_tax_expense 2023-12-31 'Income tax expense/(benefit)'：同批已有同口径事实（值 12060 ≠ -555），保留先到者",
          "net_income 2025-12-31 'Net income'：同批已有同口径事实（值 57048 ≠ 4520），保留先到者",
          "net_income 2024-12-31 'Net income'：同批已有同口径事实（值 58471 ≠ 10601），保留先到者",
          "net_income 2023-12-31 'Net income'：同批已有同口径事实（值 49552 ≠ 2821），保留先到者"
        ],
        "duplicate_details": [
          "total_loans 2025-12-31 'Loans'：同批同值重复，保留先到者",
          "total_loans 2024-12-31 'Loans'：同批同值重复，保留先到者",
          "total_assets 2025-12-31 'Total assets'：同批同值重复，保留先到者",
          "total_assets 2024-12-31 'Total assets'：同批同值重复，保留先到者",
          "long_term_debt 2025-12-31 'Long-term debt'：同批同值重复，保留先到者",
          "long_term_debt 2024-12-31 'Long-term debt'：同批同值重复，保留先到者",
          "total_equity 2025-12-31 \"Total stockholders' equity\"：同批同值重复，保留先到者",
          "total_equity 2024-12-31 \"Total stockholders' equity\"：同批同值重复，保留先到者",
          "noninterest_revenue 2025-12-31 'Noninterest revenue'：同批同值重复，保留先到者",
          "noninterest_revenue 2024-12-31 'Noninterest revenue'：同批同值重复，保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批同值重复，保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批同值重复，保留先到者",
          "total_revenue 2025-12-31 'Total net revenue'：同批同值重复，保留先到者",
          "total_revenue 2024-12-31 'Total net revenue'：同批同值重复，保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense'：同批同值重复，保留先到者",
          "total_noninterest_expense 2024-12-31 'Total noninterest expense'：同批同值重复，保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批同值重复，保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批同值重复，保留先到者",
          "net_income 2025-12-31 'Net income'：同批同值重复，保留先到者",
          "net_income 2024-12-31 'Net income'：同批同值重复，保留先到者",
          "diluted_eps 2025-12-31 'Diluted earnings per share'：同批同值重复，保留先到者",
          "diluted_eps 2024-12-31 'Diluted earnings per share'：同批同值重复，保留先到者",
          "fx_effect_on_cash 2025-12-31 'Effect of exchange rate changes on cash'：同批同值重复，保留先到者",
          "fx_effect_on_cash 2024-12-31 'Effect of exchange rate changes on cash'：同批同值重复，保留先到者",
          "other_income 2025-12-31 'Other income'：同批同值重复，保留先到者",
          "noninterest_revenue 2025-12-31 'Total noninterest revenue'：同批同值重复，保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批同值重复，保留先到者",
          "total_revenue 2025-12-31 'Total net revenue'：同批同值重复，保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense'：同批同值重复，保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批同值重复，保留先到者",
          "income_before_tax 2025-12-31 'Income before income tax expense'：同批同值重复，保留先到者",
          "income_tax_expense 2025-12-31 'Income tax expense'：同批同值重复，保留先到者",
          "net_income 2025-12-31 'Net income'：同批同值重复，保留先到者",
          "total_revenue 2025-12-31 'Total'：同批同值重复，保留先到者",
          "total_revenue 2024-12-31 'Total'：同批同值重复，保留先到者",
          "total_revenue 2023-12-31 'Total'：同批同值重复，保留先到者"
        ]
      },
      "extraction_gaps_written": 1100,
      "gap_rows": 1218,
      "accounted_gap_rows": 1218,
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
        "rejected_conflicts": 245,
        "duplicates": 165,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deposits: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deposits: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deposits: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deposits: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "short_term_borrowings: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deposits: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_liabilities: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_equity: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_liabilities_and_equity: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deposits: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deposits: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_loans: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_loans: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deposits: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "short_term_borrowings: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "accounts_payable: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_loans: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_loans: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deposits: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "short_term_borrowings: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "accounts_payable: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_loans: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "accounts_payable: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_loans: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "other_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "noninterest_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_noninterest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_tax_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "other_income 2025-12-31 'Other income'：库内已有同值事实，保留先到者",
          "other_income 2024-12-31 'Other income'：库内已有同值事实，保留先到者",
          "other_income 2023-12-31 'Other income'：库内已有同值事实，保留先到者",
          "noninterest_revenue 2025-12-31 'Noninterest revenue'：库内已有同值事实，保留先到者",
          "noninterest_revenue 2024-12-31 'Noninterest revenue'：库内已有同值事实，保留先到者",
          "noninterest_revenue 2023-12-31 'Noninterest revenue'：库内已有同值事实，保留先到者",
          "interest_income 2025-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_expense 2025-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "total_revenue 2025-12-31 'Total net revenue'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 'Total net revenue'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 'Total net revenue'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "marketing 2025-12-31 'Marketing'：库内已有同值事实，保留先到者",
          "marketing 2024-12-31 'Marketing'：库内已有同值事实，保留先到者",
          "marketing 2023-12-31 'Marketing'：库内已有同值事实，保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense'：库内已有同值事实，保留先到者",
          "total_noninterest_expense 2024-12-31 'Total noninterest expense'：库内已有同值事实，保留先到者",
          "total_noninterest_expense 2023-12-31 'Total noninterest expense'：库内已有同值事实，保留先到者",
          "income_before_tax 2025-12-31 'Income before income tax expense'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 'Income before income tax expense'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 'Income before income tax expense'：库内已有同值事实，保留先到者",
          "income_tax_expense 2025-12-31 'Income tax expense'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-31 'Income tax expense'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-31 'Income tax expense'：库内已有同值事实，保留先到者",
          "net_income 2025-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 'Net income'：库内已有同值事实，保留先到者",
          "basic_eps 2025-12-31 'Basic earnings per share'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 'Basic earnings per share'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 'Basic earnings per share'：库内已有同值事实，保留先到者",
          "diluted_eps 2025-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "deposits 2025-12-31 'Deposits with banks'：库内已有同值事实，保留先到者",
          "deposits 2024-12-31 'Deposits with banks'：库内已有同值事实，保留先到者",
          "total_loans 2025-12-31 'Loans (included $70,684 and $41,350 at fair value)'：库内已有同值事实，保留先到者",
          "total_loans 2024-12-31 'Loans (included $70,684 and $41,350 at fair value)'：库内已有同值事实，保留先到者",
          "other_assets 2025-12-31 'Other assets (included $15,849 and $15,122 at fair value and assets pledged of $11,984 and $6,288)'：库内已有同值事实，保留先到者",
          "other_assets 2024-12-31 'Other assets (included $15,849 and $15,122 at fair value and assets pledged of $11,984 and $6,288)'：库内已有同值事实，保留先到者",
          "total_assets 2025-12-31 'Total assets(a)'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 'Total assets(a)'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2025-12-31 'Short-term borrowings (included $32,460 and $26,521 at fair value)'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2024-12-31 'Short-term borrowings (included $32,460 and $26,521 at fair value)'：库内已有同值事实，保留先到者",
          "accounts_payable 2025-12-31 'Accounts payable and other liabilities (included $6,660 and $5,893 at fair value)'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 'Accounts payable and other liabilities (included $6,660 and $5,893 at fair value)'：库内已有同值事实，保留先到者",
          "long_term_debt 2025-12-31 'Long-term debt (included $134,559 and $100,780 at fair value)'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 'Long-term debt (included $134,559 and $100,780 at fair value)'：库内已有同值事实，保留先到者",
          "total_liabilities 2025-12-31 'Total liabilities(a)'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 'Total liabilities(a)'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2025-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "retained_earnings 2025-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2025-12-31 'Accumulated other comprehensive losses'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 'Accumulated other comprehensive losses'：库内已有同值事实，保留先到者",
          "total_equity 2025-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2025-12-31 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-12-31 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者",
          "depreciation_amortization 2025-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2024-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2023-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "cfo_operating 2025-12-31 'Net cash (used in)/provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash (used in)/provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 'Net cash (used in)/provided by operating activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2025-12-31 'Net cash (used in)/provided by investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 'Net cash (used in)/provided by investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 'Net cash (used in)/provided by investing activities'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2025-12-31 'Dividends paid'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 'Dividends paid'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 'Dividends paid'：库内已有同值事实，保留先到者",
          "cff_financing 2025-12-31 'Net cash provided by/(used in) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 'Net cash provided by/(used in) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 'Net cash provided by/(used in) financing activities'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2025-12-31 'Effect of exchange rate changes on cash and due from banks and deposits with banks'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 'Effect of exchange rate changes on cash and due from banks and deposits with banks'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 'Effect of exchange rate changes on cash and due from banks and deposits with banks'：库内已有同值事实，保留先到者",
          "deposits 2025-12-31 'Deposits with banking subsidiaries(b)'：库内已有同值事实，保留先到者",
          "deposits 2024-12-31 'Deposits with banking subsidiaries(b)'：库内已有同值事实，保留先到者",
          "other_assets 2025-12-31 'Other assets'：库内已有同值事实，保留先到者",
          "other_assets 2024-12-31 'Other assets'：库内已有同值事实，保留先到者",
          "total_assets 2025-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2025-12-31 'Short-term borrowings Other liabilities'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2024-12-31 'Short-term borrowings Other liabilities'：库内已有同值事实，保留先到者",
          "long_term_debt 2025-12-31 'Long-term debt(c)(d)'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 'Long-term debt(c)(d)'：库内已有同值事实，保留先到者",
          "total_liabilities 2025-12-31 'Total liabilities(d)'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 'Total liabilities(d)'：库内已有同值事实，保留先到者",
          "total_equity 2025-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2025-12-31 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-12-31 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者",
          "cfo_operating 2025-12-31 'Net cash provided by/(used in) operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash provided by/(used in) operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 'Net cash provided by/(used in) operating activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2025-12-31 'Net cash provided by/(used in) investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 'Net cash provided by/(used in) investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 'Net cash provided by/(used in) investing activities'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2025-12-31 'Dividends paid'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 'Dividends paid'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 'Dividends paid'：库内已有同值事实，保留先到者",
          "cff_financing 2025-12-31 'Net cash provided by/(used in) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 'Net cash provided by/(used in) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 'Net cash provided by/(used in) financing activities'：库内已有同值事实，保留先到者",
          "total_loans 2025-12-31 'Loans'：库内已有同值事实，保留先到者",
          "total_loans 2025-12-31 'Loans'：库内已有同值事实，保留先到者",
          "total_loans 2024-12-31 'Loans'：库内已有同值事实，保留先到者",
          "total_loans 2023-12-31 'Loans'：库内已有同值事实，保留先到者",
          "total_assets 2025-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "deposits 2023-12-31 'Deposits'：库内已有同值事实，保留先到者",
          "long_term_debt 2025-12-31 'Long-term debt'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 'Long-term debt'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 'Long-term debt'：库内已有同值事实，保留先到者",
          "total_equity 2025-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "noninterest_revenue 2025-12-31 'Noninterest revenue'：库内已有同值事实，保留先到者",
          "noninterest_revenue 2024-12-31 'Noninterest revenue'：库内已有同值事实，保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "total_revenue 2025-12-31 'Total net revenue'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 'Total net revenue'：库内已有同值事实，保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense'：库内已有同值事实，保留先到者",
          "total_noninterest_expense 2024-12-31 'Total noninterest expense'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "net_income 2025-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者",
          "diluted_eps 2025-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2025-12-31 'Effect of exchange rate changes on cash'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 'Effect of exchange rate changes on cash'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 'Effect of exchange rate changes on cash'：库内已有同值事实，保留先到者",
          "other_income 2025-12-31 'Other income'：库内已有同值事实，保留先到者",
          "noninterest_revenue 2025-12-31 'Total noninterest revenue'：库内已有同值事实，保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "total_revenue 2025-12-31 'Total net revenue'：库内已有同值事实，保留先到者",
          "total_noninterest_expense 2025-12-31 'Total noninterest expense'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "income_before_tax 2025-12-31 'Income before income tax expense'：库内已有同值事实，保留先到者",
          "income_tax_expense 2025-12-31 'Income tax expense'：库内已有同值事实，保留先到者",
          "net_income 2025-12-31 'Net income'：库内已有同值事实，保留先到者",
          "total_revenue 2025-12-31 'Total'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 'Total'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 'Total'：库内已有同值事实，保留先到者",
          "total_loans 2023-05-01 'Loans'：库内已有同值事实，保留先到者",
          "other_assets 2023-05-01 'Accounts receivable and other assets(d)'：库内已有同值事实，保留先到者",
          "deposits 2023-05-01 'Deposits'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-05-01 'Accounts payable and other liabilities(d)'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2023-05-01 'Deferred tax liabilities'：库内已有同值事实，保留先到者",
          "noninterest_revenue 2023-12-31 'Noninterest revenue'：库内已有同值事实，保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 'Net income'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "HTML 唯一 inline XBRL 报告币种：USD",
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "tsla-2024",
      "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff",
      "pages": 1,
      "tables": 86,
      "active_facts": 98,
      "commit": {
        "written": 98,
        "superseded": 0,
        "rejected_conflicts": 20,
        "duplicates": 9,
        "gaps": 10,
        "unresolved_cells": 0,
        "conflict_details": [
          "deferred_revenue 2024-12-31 'Deferred revenue, net of current portion'：同批已有同口径事实（值 3168 ≠ 3317），保留先到者",
          "deferred_revenue 2023-12-31 'Deferred revenue, net of current portion'：同批已有同口径事实（值 2864 ≠ 3251），保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents'：同批已有同口径事实（值 16139 ≠ 49），保留先到者",
          "cash_and_equivalents 2023-12-31 'Cash and cash equivalents'：同批已有同口径事实（值 16398 ≠ 66），保留先到者",
          "accounts_receivable_net 2024-12-31 'Accounts receivable, net'：同批已有同口径事实（值 4418 ≠ 18），保留先到者",
          "accounts_receivable_net 2023-12-31 'Accounts receivable, net'：同批已有同口径事实（值 3508 ≠ 13），保留先到者",
          "prepaid_and_other_current_assets 2024-12-31 'Prepaid expenses and other current assets'：同批已有同口径事实（值 5362 ≠ 276），保留先到者",
          "prepaid_and_other_current_assets 2023-12-31 'Prepaid expenses and other current assets'：同批已有同口径事实（值 3388 ≠ 361），保留先到者",
          "total_current_assets 2024-12-31 'Total current assets'：同批已有同口径事实（值 58360 ≠ 343），保留先到者",
          "total_current_assets 2023-12-31 'Total current assets'：同批已有同口径事实（值 49616 ≠ 440），保留先到者",
          "total_assets 2024-12-31 'Total assets'：同批已有同口径事实（值 122070 ≠ 3228），保留先到者",
          "total_assets 2023-12-31 'Total assets'：同批已有同口径事实（值 106618 ≠ 4087），保留先到者",
          "deferred_revenue 2024-12-31 'Deferred revenue'：同批已有同口径事实（值 3168 ≠ 6），保留先到者",
          "deferred_revenue 2023-12-31 'Deferred revenue'：同批已有同口径事实（值 2864 ≠ 6），保留先到者",
          "total_current_liabilities 2024-12-31 'Total current liabilities'：同批已有同口径事实（值 28821 ≠ 2152），保留先到者",
          "total_current_liabilities 2023-12-31 'Total current liabilities'：同批已有同口径事实（值 28748 ≠ 1637），保留先到者",
          "deferred_revenue 2024-12-31 'Deferred revenue, net of current portion'：同批已有同口径事实（值 3168 ≠ 71），保留先到者",
          "deferred_revenue 2023-12-31 'Deferred revenue, net of current portion'：同批已有同口径事实（值 2864 ≠ 99），保留先到者",
          "total_liabilities 2024-12-31 'Total liabilities'：同批已有同口径事实（值 48390 ≠ 4057），保留先到者",
          "total_liabilities 2023-12-31 'Total liabilities'：同批已有同口径事实（值 43009 ≠ 3777），保留先到者"
        ],
        "duplicate_details": [
          "cfo_operating 2024-12-31 'Net cash provided by operating activities'：同批同值重复，保留先到者",
          "cfo_operating 2023-12-31 'Net cash provided by operating activities'：同批同值重复，保留先到者",
          "cfo_operating 2022-12-31 'Net cash provided by operating activities'：同批同值重复，保留先到者",
          "cfi_investing 2024-12-31 'Net cash used in investing activities'：同批同值重复，保留先到者",
          "cfi_investing 2023-12-31 'Net cash used in investing activities'：同批同值重复，保留先到者",
          "cfi_investing 2022-12-31 'Net cash used in investing activities'：同批同值重复，保留先到者",
          "cff_financing 2024-12-31 'Net cash provided by (used in) financing activities'：同批同值重复，保留先到者",
          "cff_financing 2023-12-31 'Net cash provided by (used in) financing activities'：同批同值重复，保留先到者",
          "cff_financing 2022-12-31 'Net cash provided by (used in) financing activities'：同批同值重复，保留先到者"
        ]
      },
      "extraction_gaps_written": 162,
      "gap_rows": 172,
      "accounted_gap_rows": 172,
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
        "rejected_conflicts": 20,
        "duplicates": 107,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "deferred_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deferred_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "accounts_receivable_net: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "accounts_receivable_net: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "prepaid_and_other_current_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "prepaid_and_other_current_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_current_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_current_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deferred_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deferred_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_current_liabilities: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_current_liabilities: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deferred_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "deferred_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_liabilities: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_liabilities: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "short_term_investments 2024-12-31 'Short-term investments'：库内已有同值事实，保留先到者",
          "short_term_investments 2023-12-31 'Short-term investments'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-12-31 'Accounts receivable, net'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 'Accounts receivable, net'：库内已有同值事实，保留先到者",
          "inventories 2024-12-31 'Inventory'：库内已有同值事实，保留先到者",
          "inventories 2023-12-31 'Inventory'：库内已有同值事实，保留先到者",
          "prepaid_and_other_current_assets 2024-12-31 'Prepaid expenses and other current assets'：库内已有同值事实，保留先到者",
          "prepaid_and_other_current_assets 2023-12-31 'Prepaid expenses and other current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-31 'Total current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-31 'Total current assets'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-31 'Property, plant and equipment, net'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-31 'Property, plant and equipment, net'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-12-31 'Intangible assets, net'：库内已有同值事实，保留先到者",
          "intangible_assets 2023-12-31 'Intangible assets, net'：库内已有同值事实，保留先到者",
          "goodwill 2024-12-31 'Goodwill'：库内已有同值事实，保留先到者",
          "goodwill 2023-12-31 'Goodwill'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2024-12-31 'Deferred tax assets'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2023-12-31 'Deferred tax assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 'Accounts payable'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 'Accounts payable'：库内已有同值事实，保留先到者",
          "deferred_revenue 2024-12-31 'Deferred revenue'：库内已有同值事实，保留先到者",
          "deferred_revenue 2023-12-31 'Deferred revenue'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 'Total current liabilities'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 'Total current liabilities'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2024-12-31 'Other long-term liabilities'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2023-12-31 'Other long-term liabilities'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 'Total liabilities'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-31 'Total liabilities'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2023-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2023-12-31 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "minority_interest 2024-12-31 'Noncontrolling interests in subsidiaries'：库内已有同值事实，保留先到者",
          "minority_interest 2023-12-31 'Noncontrolling interests in subsidiaries'：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-12-31 'Total liabilities and equity'：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2023-12-31 'Total liabilities and equity'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 'Total revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 'Total revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2022-12-31 'Total revenues'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-31 'Total cost of revenues'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-31 'Total cost of revenues'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2022-12-31 'Total cost of revenues'：库内已有同值事实，保留先到者",
          "gross_profit 2024-12-31 'Gross profit'：库内已有同值事实，保留先到者",
          "gross_profit 2023-12-31 'Gross profit'：库内已有同值事实，保留先到者",
          "gross_profit 2022-12-31 'Gross profit'：库内已有同值事实，保留先到者",
          "research_and_development 2024-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2023-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2022-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-12-31 'Selling, general and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-12-31 'Selling, general and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2022-12-31 'Selling, general and administrative'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2024-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2023-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2022-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "operating_income 2022-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2022-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "interest_expense 2022-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-31 'Provision for (benefit from) income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-31 'Provision for (benefit from) income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2022-12-31 'Provision for (benefit from) income taxes'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2022-12-31 'Net income'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2022-12-31 'Basic'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-31 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2022-12-31 'Diluted'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2022-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 'Purchases of property and equipment excluding finance leases, net of sales'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 'Purchases of property and equipment excluding finance leases, net of sales'：库内已有同值事实，保留先到者",
          "capital_expenditure 2022-12-31 'Purchases of property and equipment excluding finance leases, net of sales'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2022-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 'Net cash provided by (used in) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 'Net cash provided by (used in) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2022-12-31 'Net cash provided by (used in) financing activities'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 'Effect of exchange rate changes on cash and cash equivalents and restricted cash'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 'Effect of exchange rate changes on cash and cash equivalents and restricted cash'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2022-12-31 'Effect of exchange rate changes on cash and cash equivalents and restricted cash'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2022-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2022-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 'Net cash provided by (used in) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 'Net cash provided by (used in) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2022-12-31 'Net cash provided by (used in) financing activities'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "amzn-2025",
      "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3",
      "pages": 1,
      "tables": 92,
      "active_facts": 93,
      "commit": {
        "written": 93,
        "superseded": 0,
        "rejected_conflicts": 2,
        "duplicates": 6,
        "gaps": 1,
        "unresolved_cells": 0,
        "conflict_details": [
          "capital_expenditure 2024-12-31 'Purchases of property and equipment, net of proceeds from sales and incentives'：同批已有同口径事实（值 -82999 ≠ -77658），保留先到者",
          "capital_expenditure 2025-12-31 'Purchases of property and equipment, net of proceeds from sales and incentives'：同批已有同口径事实（值 -131819 ≠ -128320），保留先到者"
        ],
        "duplicate_details": [
          "cfo_operating 2024-12-31 'Net cash provided by (used in) operating activities'：同批同值重复，保留先到者",
          "cfo_operating 2025-12-31 'Net cash provided by (used in) operating activities'：同批同值重复，保留先到者",
          "cfi_investing 2024-12-31 'Net cash provided by (used in) investing activities'：同批同值重复，保留先到者",
          "cfi_investing 2025-12-31 'Net cash provided by (used in) investing activities'：同批同值重复，保留先到者",
          "cff_financing 2024-12-31 'Net cash provided by (used in) financing activities'：同批同值重复，保留先到者",
          "cff_financing 2025-12-31 'Net cash provided by (used in) financing activities'：同批同值重复，保留先到者"
        ]
      },
      "extraction_gaps_written": 136,
      "gap_rows": 137,
      "accounted_gap_rows": 137,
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
        "duplicates": 99,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "capital_expenditure: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "capital_expenditure: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "depreciation_amortization 2023-12-31 'Depreciation and amortization of property and equipment and capitalized content costs, operating lease assets, and other'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2024-12-31 'Depreciation and amortization of property and equipment and capitalized content costs, operating lease assets, and other'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2025-12-31 'Depreciation and amortization of property and equipment and capitalized content costs, operating lease assets, and other'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 'Net cash provided by (used in) operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash provided by (used in) operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2025-12-31 'Net cash provided by (used in) operating activities'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 'Purchases of property and equipment'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 'Purchases of property and equipment'：库内已有同值事实，保留先到者",
          "capital_expenditure 2025-12-31 'Purchases of property and equipment'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 'Net cash provided by (used in) investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 'Net cash provided by (used in) investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2025-12-31 'Net cash provided by (used in) investing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 'Net cash provided by (used in) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 'Net cash provided by (used in) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2025-12-31 'Net cash provided by (used in) financing activities'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2023-12-31 'Net increase (decrease) in cash, cash equivalents, and restricted cash'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2024-12-31 'Net increase (decrease) in cash, cash equivalents, and restricted cash'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2025-12-31 'Net increase (decrease) in cash, cash equivalents, and restricted cash'：库内已有同值事实，保留先到者",
          "net_sales 2023-12-31 'Total net sales'：库内已有同值事实，保留先到者",
          "net_sales 2024-12-31 'Total net sales'：库内已有同值事实，保留先到者",
          "net_sales 2025-12-31 'Total net sales'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-31 'Cost of sales'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-31 'Cost of sales'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2025-12-31 'Cost of sales'：库内已有同值事实，保留先到者",
          "fulfillment 2023-12-31 'Fulfillment'：库内已有同值事实，保留先到者",
          "fulfillment 2024-12-31 'Fulfillment'：库内已有同值事实，保留先到者",
          "fulfillment 2025-12-31 'Fulfillment'：库内已有同值事实，保留先到者",
          "marketing 2023-12-31 'Sales and marketing'：库内已有同值事实，保留先到者",
          "marketing 2024-12-31 'Sales and marketing'：库内已有同值事实，保留先到者",
          "marketing 2025-12-31 'Sales and marketing'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2025-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2023-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2024-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2025-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2025-12-31 'Operating income'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2025-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "interest_expense 2025-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2025-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2025-12-31 'Net income'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 'Basic earnings per share'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 'Basic earnings per share'：库内已有同值事实，保留先到者",
          "basic_eps 2025-12-31 'Basic earnings per share'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "diluted_eps 2025-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2025-12-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "marketable_securities 2024-12-31 'Marketable securities'：库内已有同值事实，保留先到者",
          "marketable_securities 2025-12-31 'Marketable securities'：库内已有同值事实，保留先到者",
          "inventories 2024-12-31 'Inventories'：库内已有同值事实，保留先到者",
          "inventories 2025-12-31 'Inventories'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-12-31 'Accounts receivable, net and other'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2025-12-31 'Accounts receivable, net and other'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-31 'Total current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2025-12-31 'Total current assets'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-31 'Property and equipment, net'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2025-12-31 'Property and equipment, net'：库内已有同值事实，保留先到者",
          "goodwill 2024-12-31 'Goodwill'：库内已有同值事实，保留先到者",
          "goodwill 2025-12-31 'Goodwill'：库内已有同值事实，保留先到者",
          "other_assets 2024-12-31 'Other assets'：库内已有同值事实，保留先到者",
          "other_assets 2025-12-31 'Other assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2025-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 'Accounts payable'：库内已有同值事实，保留先到者",
          "accounts_payable 2025-12-31 'Accounts payable'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 'Total current liabilities'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2025-12-31 'Total current liabilities'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 'Long-term debt'：库内已有同值事实，保留先到者",
          "long_term_debt 2025-12-31 'Long-term debt'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2024-12-31 'Other long-term liabilities'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2025-12-31 'Other long-term liabilities'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2025-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 'Accumulated other comprehensive income (loss)'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2025-12-31 'Accumulated other comprehensive income (loss)'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "retained_earnings 2025-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2025-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-12-31 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2025-12-31 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash provided by (used in) operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2025-12-31 'Net cash provided by (used in) operating activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 'Net cash provided by (used in) investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2025-12-31 'Net cash provided by (used in) investing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 'Net cash provided by (used in) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2025-12-31 'Net cash provided by (used in) financing activities'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "gs-2025",
      "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141",
      "pages": 1,
      "tables": 493,
      "active_facts": 119,
      "commit": {
        "written": 119,
        "superseded": 0,
        "rejected_conflicts": 82,
        "duplicates": 24,
        "gaps": 31,
        "unresolved_cells": 0,
        "conflict_details": [
          "cash_and_equivalents 2025-12-31 'Cash and cash equivalents With subsidiary bank'：同批已有同口径事实（值 28 ≠ 4），保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents With subsidiary bank'：同批已有同口径事实（值 19 ≠ 2），保留先到者",
          "cash_and_equivalents 2025-12-31 'Cash and cash equivalents Bank'：同批已有同口径事实（值 28 ≠ 4504），保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents Bank'：同批已有同口径事实（值 19 ≠ 5738），保留先到者",
          "cash_and_equivalents 2025-12-31 'Cash and cash equivalents Nonbank ($17,782 and $15,494 at fair value)'：同批已有同口径事实（值 28 ≠ 319511），保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents Nonbank ($17,782 and $15,494 at fair value)'：同批已有同口径事实（值 19 ≠ 282580），保留先到者",
          "cash_and_equivalents 2025-12-31 'Cash and cash equivalents Bank'：同批已有同口径事实（值 28 ≠ 65856），保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents Bank'：同批已有同口径事实（值 19 ≠ 63427），保留先到者",
          "cash_and_equivalents 2025-12-31 'Cash and cash equivalents Nonbank'：同批已有同口径事实（值 28 ≠ 77257），保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents Nonbank'：同批已有同口径事实（值 19 ≠ 77362），保留先到者",
          "cash_and_equivalents 2025-12-31 'Cash and cash equivalents Trading assets (at fair value)'：同批已有同口径事实（值 28 ≠ 246），保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents Trading assets (at fair value)'：同批已有同口径事实（值 19 ≠ 438），保留先到者",
          "cash_and_equivalents 2025-12-31 'Cash and cash equivalents Investments ($41,036 and $35,205 at fair value)'：同批已有同口径事实（值 28 ≠ 73270），保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents Investments ($41,036 and $35,205 at fair value)'：同批已有同口径事实（值 19 ≠ 80697），保留先到者",
          "short_term_borrowings 2025-12-31 'Unsecured short-term borrowings With subsidiaries'：同批已有同口径事实（值 17436 ≠ 7039），保留先到者",
          "short_term_borrowings 2024-12-31 'Unsecured short-term borrowings With subsidiaries'：同批已有同口径事实（值 22409 ≠ 3526），保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents, beginning balance'：同批已有同口径事实（值 19 ≠ 21），保留先到者",
          "cash_and_equivalents 2025-12-31 'Cash and cash equivalents, ending balance'：同批已有同口径事实（值 28 ≠ 32），保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents, ending balance'：同批已有同口径事实（值 19 ≠ 21），保留先到者",
          "total_revenue 2025-12-31 'Net revenues'：同批已有同口径事实（值 58283 ≠ 41453），保留先到者",
          "total_revenue 2024-12-31 'Net revenues'：同批已有同口径事实（值 53512 ≠ 35067），保留先到者",
          "total_revenue 2023-12-31 'Net revenues'：同批已有同口径事实（值 46254 ≠ 29994），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 -1113 ≠ 378），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 1348 ≠ 84），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 1028 ≠ 430），保留先到者",
          "total_operating_expenses 2025-12-31 'Total operating expenses'：同批已有同口径事实（值 37544 ≠ 23501），保留先到者",
          "total_operating_expenses 2024-12-31 'Total operating expenses'：同批已有同口径事实（值 33767 ≠ 20454），保留先到者",
          "total_operating_expenses 2023-12-31 'Total operating expenses'：同批已有同口径事实（值 34487 ≠ 18564），保留先到者",
          "total_revenue 2025-12-31 'Net revenues'：同批已有同口径事实（值 58283 ≠ 16679），保留先到者",
          "total_revenue 2024-12-31 'Net revenues'：同批已有同口径事实（值 53512 ≠ 16316），保留先到者",
          "total_revenue 2023-12-31 'Net revenues'：同批已有同口径事实（值 46254 ≠ 14202），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 -1113 ≠ -111），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 1348 ≠ -280），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 1028 ≠ -539），保留先到者",
          "total_revenue 2025-12-31 'Net revenues'：同批已有同口径事实（值 58283 ≠ 151），保留先到者",
          "total_revenue 2024-12-31 'Net revenues'：同批已有同口径事实（值 53512 ≠ 2129），保留先到者",
          "total_revenue 2023-12-31 'Net revenues'：同批已有同口径事实（值 46254 ≠ 2058），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 -1113 ≠ -1380），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 1348 ≠ 1544），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 1028 ≠ 1137），保留先到者",
          "total_revenue 2025-12-31 'Total net revenues'：同批已有同口径事实（值 58283 ≠ 41453），保留先到者",
          "total_revenue 2024-12-31 'Total net revenues'：同批已有同口径事实（值 53512 ≠ 35067），保留先到者",
          "total_revenue 2023-12-31 'Total net revenues'：同批已有同口径事实（值 46254 ≠ 29994），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 -1113 ≠ 378），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 1348 ≠ 84），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 1028 ≠ 430），保留先到者",
          "total_operating_expenses 2025-12-31 'Total operating expenses'：同批已有同口径事实（值 37544 ≠ 23501），保留先到者",
          "total_operating_expenses 2024-12-31 'Total operating expenses'：同批已有同口径事实（值 33767 ≠ 20454），保留先到者",
          "total_operating_expenses 2023-12-31 'Total operating expenses'：同批已有同口径事实（值 34487 ≠ 18564），保留先到者",
          "total_revenue 2025-12-31 'Total net revenues'：同批已有同口径事实（值 58283 ≠ 16679），保留先到者",
          "total_revenue 2024-12-31 'Total net revenues'：同批已有同口径事实（值 53512 ≠ 16316），保留先到者",
          "total_revenue 2023-12-31 'Total net revenues'：同批已有同口径事实（值 46254 ≠ 14202），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 -1113 ≠ -111），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 1348 ≠ -280），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 1028 ≠ -539），保留先到者",
          "total_operating_expenses 2025-12-31 'Total operating expenses'：同批已有同口径事实（值 37544 ≠ 12663），保留先到者",
          "total_operating_expenses 2024-12-31 'Total operating expenses'：同批已有同口径事实（值 33767 ≠ 11731），保留先到者",
          "total_operating_expenses 2023-12-31 'Total operating expenses'：同批已有同口径事实（值 34487 ≠ 12978），保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批已有同口径事实（值 13559 ≠ 7219），保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批已有同口径事实（值 8056 ≠ 2559），保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：同批已有同口径事实（值 6351 ≠ 915），保留先到者",
          "total_revenue 2025-12-31 'Total net revenues'：同批已有同口径事实（值 58283 ≠ 41453），保留先到者",
          "total_revenue 2024-12-31 'Total net revenues'：同批已有同口径事实（值 53512 ≠ 35067），保留先到者",
          "total_revenue 2023-12-31 'Total net revenues'：同批已有同口径事实（值 46254 ≠ 29994），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 -1113 ≠ 378），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 1348 ≠ 84），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 1028 ≠ 430），保留先到者",
          "total_operating_expenses 2025-12-31 'Total operating expenses'：同批已有同口径事实（值 37544 ≠ 23501），保留先到者",
          "total_operating_expenses 2024-12-31 'Total operating expenses'：同批已有同口径事实（值 33767 ≠ 20454），保留先到者",
          "total_operating_expenses 2023-12-31 'Total operating expenses'：同批已有同口径事实（值 34487 ≠ 18564），保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批已有同口径事实（值 13559 ≠ 3474），保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批已有同口径事实（值 8056 ≠ 2936），保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：同批已有同口径事实（值 6351 ≠ 3219），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 -1113 ≠ -111），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 1348 ≠ -280），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 1028 ≠ -539），保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批已有同口径事实（值 13559 ≠ 2866），保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批已有同口径事实（值 8056 ≠ 2561），保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：同批已有同口径事实（值 6351 ≠ 2217），保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批已有同口径事实（值 -1113 ≠ -1380），保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批已有同口径事实（值 1348 ≠ 1544），保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批已有同口径事实（值 1028 ≠ 1137），保留先到者"
        ],
        "duplicate_details": [
          "cash_and_equivalents 2023-12-31 'Cash and cash equivalents, ending balance'：同批同值重复，保留先到者",
          "total_revenue 2025-12-31 'Net revenues'：同批同值重复，保留先到者",
          "total_revenue 2024-12-31 'Net revenues'：同批同值重复，保留先到者",
          "total_revenue 2023-12-31 'Net revenues'：同批同值重复，保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批同值重复，保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批同值重复，保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批同值重复，保留先到者",
          "total_assets 2025-12-31 'Total assets'：同批同值重复，保留先到者",
          "total_assets 2024-12-31 'Total assets'：同批同值重复，保留先到者",
          "total_equity 2025-12-31 \"Total shareholders' equity\"：同批同值重复，保留先到者",
          "total_equity 2024-12-31 \"Total shareholders' equity\"：同批同值重复，保留先到者",
          "total_assets 2025-12-31 'Total assets'：同批同值重复，保留先到者",
          "total_assets 2024-12-31 'Total assets'：同批同值重复，保留先到者",
          "total_liabilities 2025-12-31 'Total liabilities'：同批同值重复，保留先到者",
          "total_liabilities 2024-12-31 'Total liabilities'：同批同值重复，保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：同批同值重复，保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：同批同值重复，保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：同批同值重复，保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：同批同值重复，保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：同批同值重复，保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：同批同值重复，保留先到者",
          "total_revenue 2025-12-31 'Total net revenues'：同批同值重复，保留先到者",
          "total_revenue 2024-12-31 'Total net revenues'：同批同值重复，保留先到者",
          "total_revenue 2023-12-31 'Total net revenues'：同批同值重复，保留先到者"
        ]
      },
      "extraction_gaps_written": 758,
      "gap_rows": 789,
      "accounted_gap_rows": 789,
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
        "rejected_conflicts": 82,
        "duplicates": 143,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "short_term_borrowings: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "short_term_borrowings: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_and_equivalents: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "interest_income 2025-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_expense 2025-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "total_revenue 2025-12-31 'Total net revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 'Total net revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 'Total net revenues'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2025-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2024-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2023-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "income_tax_expense 2025-12-31 'Provision for taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-31 'Provision for taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-31 'Provision for taxes'：库内已有同值事实，保留先到者",
          "basic_eps 2025-12-31 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 'Basic'：库内已有同值事实，保留先到者",
          "diluted_eps 2025-12-31 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-31 'Diluted'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2025-12-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "other_receivables 2025-12-31 'Customer and other receivables (includes $315 and $23 at fair value)'：库内已有同值事实，保留先到者",
          "other_receivables 2024-12-31 'Customer and other receivables (includes $315 and $23 at fair value)'：库内已有同值事实，保留先到者",
          "total_loans 2025-12-31 'Loans (net of allowance of $2,148 and $4,666, and includes $4,905 and $5,460 at fair value)'：库内已有同值事实，保留先到者",
          "total_loans 2024-12-31 'Loans (net of allowance of $2,148 and $4,666, and includes $4,905 and $5,460 at fair value)'：库内已有同值事实，保留先到者",
          "other_assets 2025-12-31 'Other assets (includes $180 and $194 at fair value)'：库内已有同值事实，保留先到者",
          "other_assets 2024-12-31 'Other assets (includes $180 and $194 at fair value)'：库内已有同值事实，保留先到者",
          "total_assets 2025-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "deposits 2025-12-31 'Deposits (includes $76,569 and $44,855 at fair value)'：库内已有同值事实，保留先到者",
          "deposits 2024-12-31 'Deposits (includes $76,569 and $44,855 at fair value)'：库内已有同值事实，保留先到者",
          "other_payables 2025-12-31 'Customer and other payables'：库内已有同值事实，保留先到者",
          "other_payables 2024-12-31 'Customer and other payables'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2025-12-31 'Unsecured short-term borrowings (includes $59,758 and $50,367 at fair value)'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2024-12-31 'Unsecured short-term borrowings (includes $59,758 and $50,367 at fair value)'：库内已有同值事实，保留先到者",
          "total_liabilities 2025-12-31 'Total liabilities'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 'Total liabilities'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2025-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "retained_earnings 2025-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2025-12-31 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "total_equity 2025-12-31 \"Total shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 \"Total shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2025-12-31 \"Total liabilities and shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-12-31 \"Total liabilities and shareholders' equity\"：库内已有同值事实，保留先到者",
          "depreciation_amortization 2025-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2024-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2023-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "cfo_operating 2025-12-31 'Net cash used for operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash used for operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 'Net cash used for operating activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2025-12-31 'Net cash used for investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 'Net cash used for investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 'Net cash used for investing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2025-12-31 'Net cash provided by financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 'Net cash provided by financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 'Net cash provided by financing activities'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2025-12-31 'Effect of exchange rate changes on cash and cash equivalents'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 'Effect of exchange rate changes on cash and cash equivalents'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 'Effect of exchange rate changes on cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2025-12-31 'Cash and cash equivalents With third-party banks'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents With third-party banks'：库内已有同值事实，保留先到者",
          "other_assets 2025-12-31 'Other assets'：库内已有同值事实，保留先到者",
          "other_assets 2024-12-31 'Other assets'：库内已有同值事实，保留先到者",
          "total_assets 2025-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2025-12-31 'With third parties ($7,562 and $4,583 at fair value)'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2024-12-31 'With third parties ($7,562 and $4,583 at fair value)'：库内已有同值事实，保留先到者",
          "total_liabilities 2025-12-31 'Total liabilities'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 'Total liabilities'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2025-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "retained_earnings 2025-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2025-12-31 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "total_equity 2025-12-31 \"Total shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 \"Total shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2025-12-31 \"Total liabilities and shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-12-31 \"Total liabilities and shareholders' equity\"：库内已有同值事实，保留先到者",
          "depreciation_amortization 2025-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2024-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2023-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "cfo_operating 2025-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2025-12-31 'Net cash used for investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 'Net cash used for investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 'Net cash used for investing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2025-12-31 'Net cash provided by/(used for) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 'Net cash provided by/(used for) financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 'Net cash provided by/(used for) financing activities'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 'Cash and cash equivalents, beginning balance'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2022-12-31 'Cash and cash equivalents, beginning balance'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 'Cash and cash equivalents, ending balance'：库内已有同值事实，保留先到者",
          "total_revenue 2025-12-31 'Net revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 'Net revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 'Net revenues'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "total_assets 2025-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_equity 2025-12-31 \"Total shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 \"Total shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_assets 2025-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_liabilities 2025-12-31 'Total liabilities'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 'Total liabilities'：库内已有同值事实，保留先到者",
          "net_interest_income 2025-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "net_interest_income 2024-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "net_interest_income 2023-12-31 'Net interest income'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2025-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2024-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2023-12-31 'Provision for credit losses'：库内已有同值事实，保留先到者",
          "total_revenue 2025-12-31 'Total net revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 'Total net revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 'Total net revenues'：库内已有同值事实，保留先到者",
          "interest_income 2025-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_expense 2025-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 'Interest expense'：库内已有同值事实，保留先到者",
          "total_revenue 2025-12-31 'Total net revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 'Total net revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 'Total net revenues'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2025-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2024-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2023-12-31 'Total operating expenses'：库内已有同值事实，保留先到者",
          "income_tax_expense 2025-12-31 'Benefit for taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-31 'Benefit for taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-31 'Benefit for taxes'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "HTML 唯一 inline XBRL 报告币种：USD",
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "meta-2024",
      "sha256": "a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff",
      "pages": 1,
      "tables": 71,
      "active_facts": 106,
      "commit": {
        "written": 106,
        "superseded": 0,
        "rejected_conflicts": 0,
        "duplicates": 32,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": [
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents'：同批同值重复，保留先到者",
          "cash_and_equivalents 2023-12-31 'Cash and cash equivalents'：同批同值重复，保留先到者",
          "cost_of_revenue 2024-12-31 'Cost of revenue'：同批同值重复，保留先到者",
          "cost_of_revenue 2023-12-31 'Cost of revenue'：同批同值重复，保留先到者",
          "cost_of_revenue 2022-12-31 'Cost of revenue'：同批同值重复，保留先到者",
          "research_and_development 2024-12-31 'Research and development'：同批同值重复，保留先到者",
          "research_and_development 2023-12-31 'Research and development'：同批同值重复，保留先到者",
          "research_and_development 2022-12-31 'Research and development'：同批同值重复，保留先到者",
          "marketing 2024-12-31 'Marketing and sales'：同批同值重复，保留先到者",
          "marketing 2023-12-31 'Marketing and sales'：同批同值重复，保留先到者",
          "marketing 2022-12-31 'Marketing and sales'：同批同值重复，保留先到者",
          "general_and_administrative 2024-12-31 'General and administrative'：同批同值重复，保留先到者",
          "general_and_administrative 2023-12-31 'General and administrative'：同批同值重复，保留先到者",
          "general_and_administrative 2022-12-31 'General and administrative'：同批同值重复，保留先到者",
          "operating_income 2024-12-31 'Income from operations'：同批同值重复，保留先到者",
          "operating_income 2023-12-31 'Income from operations'：同批同值重复，保留先到者",
          "operating_income 2022-12-31 'Income from operations'：同批同值重复，保留先到者",
          "income_tax_expense 2024-12-31 'Provision for income taxes'：同批同值重复，保留先到者",
          "income_tax_expense 2023-12-31 'Provision for income taxes'：同批同值重复，保留先到者",
          "income_tax_expense 2022-12-31 'Provision for income taxes'：同批同值重复，保留先到者",
          "net_income 2024-12-31 'Net income'：同批同值重复，保留先到者",
          "net_income 2023-12-31 'Net income'：同批同值重复，保留先到者",
          "net_income 2022-12-31 'Net income'：同批同值重复，保留先到者",
          "cfo_operating 2024-12-31 'Net cash provided by operating activities'：同批同值重复，保留先到者",
          "cfo_operating 2023-12-31 'Net cash provided by operating activities'：同批同值重复，保留先到者",
          "cfo_operating 2022-12-31 'Net cash provided by operating activities'：同批同值重复，保留先到者",
          "cfi_investing 2024-12-31 'Net cash used in investing activities'：同批同值重复，保留先到者",
          "cfi_investing 2023-12-31 'Net cash used in investing activities'：同批同值重复，保留先到者",
          "cfi_investing 2022-12-31 'Net cash used in investing activities'：同批同值重复，保留先到者",
          "cff_financing 2024-12-31 'Net cash used in financing activities'：同批同值重复，保留先到者",
          "cff_financing 2023-12-31 'Net cash used in financing activities'：同批同值重复，保留先到者",
          "cff_financing 2022-12-31 'Net cash used in financing activities'：同批同值重复，保留先到者"
        ]
      },
      "extraction_gaps_written": 119,
      "gap_rows": 119,
      "accounted_gap_rows": 119,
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
        "duplicates": 138,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": [
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "marketable_securities 2024-12-31 'Marketable securities'：库内已有同值事实，保留先到者",
          "marketable_securities 2023-12-31 'Marketable securities'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-12-31 'Accounts receivable, net'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 'Accounts receivable, net'：库内已有同值事实，保留先到者",
          "prepaid_and_other_current_assets 2024-12-31 'Prepaid expenses and other current assets'：库内已有同值事实，保留先到者",
          "prepaid_and_other_current_assets 2023-12-31 'Prepaid expenses and other current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-31 'Total current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-31 'Total current assets'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-31 'Property and equipment, net'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-31 'Property and equipment, net'：库内已有同值事实，保留先到者",
          "goodwill 2024-12-31 'Goodwill'：库内已有同值事实，保留先到者",
          "goodwill 2023-12-31 'Goodwill'：库内已有同值事实，保留先到者",
          "other_assets 2024-12-31 'Other assets'：库内已有同值事实，保留先到者",
          "other_assets 2023-12-31 'Other assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 'Total assets'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 'Accounts payable'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 'Accounts payable'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 'Total current liabilities'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 'Total current liabilities'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 'Long-term debt'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 'Long-term debt'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 'Total liabilities'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-31 'Total liabilities'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2023-12-31 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2023-12-31 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-12-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 \"Total stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-12-31 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2023-12-31 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-31 'Cost of revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-31 'Cost of revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2022-12-31 'Cost of revenue'：库内已有同值事实，保留先到者",
          "research_and_development 2024-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2023-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2022-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "marketing 2024-12-31 'Marketing and sales'：库内已有同值事实，保留先到者",
          "marketing 2023-12-31 'Marketing and sales'：库内已有同值事实，保留先到者",
          "marketing 2022-12-31 'Marketing and sales'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2022-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "operating_income 2022-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2022-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2022-12-31 'Net income'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2022-12-31 'Basic'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-31 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2022-12-31 'Diluted'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2024-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2023-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2022-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2022-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 'Purchases of property and equipment'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 'Purchases of property and equipment'：库内已有同值事实，保留先到者",
          "capital_expenditure 2022-12-31 'Purchases of property and equipment'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2022-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2022-12-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 'Effect of exchange rate changes on cash, cash equivalents, and restricted cash'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 'Effect of exchange rate changes on cash, cash equivalents, and restricted cash'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2022-12-31 'Effect of exchange rate changes on cash, cash equivalents, and restricted cash'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2024-12-31 'Net increase (decrease) in cash, cash equivalents, and restricted cash'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2023-12-31 'Net increase (decrease) in cash, cash equivalents, and restricted cash'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2022-12-31 'Net increase (decrease) in cash, cash equivalents, and restricted cash'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-12-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2022-12-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-31 'Cost of revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-31 'Cost of revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2022-12-31 'Cost of revenue'：库内已有同值事实，保留先到者",
          "research_and_development 2024-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2023-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2022-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "marketing 2024-12-31 'Marketing and sales'：库内已有同值事实，保留先到者",
          "marketing 2023-12-31 'Marketing and sales'：库内已有同值事实，保留先到者",
          "marketing 2022-12-31 'Marketing and sales'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2022-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "operating_income 2022-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2022-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2022-12-31 'Net income'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-31 'Cost of revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-31 'Cost of revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2022-12-31 'Cost of revenue'：库内已有同值事实，保留先到者",
          "research_and_development 2024-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2023-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "research_and_development 2022-12-31 'Research and development'：库内已有同值事实，保留先到者",
          "marketing 2024-12-31 'Marketing and sales'：库内已有同值事实，保留先到者",
          "marketing 2023-12-31 'Marketing and sales'：库内已有同值事实，保留先到者",
          "marketing 2022-12-31 'Marketing and sales'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "general_and_administrative 2022-12-31 'General and administrative'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "operating_income 2022-12-31 'Income from operations'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2022-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2022-12-31 'Net income'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2022-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2022-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2022-12-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "wmt-2025",
      "sha256": "9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893",
      "pages": 1,
      "tables": 110,
      "active_facts": 92,
      "commit": {
        "written": 92,
        "superseded": 0,
        "rejected_conflicts": 30,
        "duplicates": 24,
        "gaps": 10,
        "unresolved_cells": 0,
        "conflict_details": [
          "interest_income 2025-01-31 'Interest Income before income taxes'：同批已有同口径事实（值 -483 ≠ 26309），保留先到者",
          "interest_income 2024-01-31 'Interest Income before income taxes'：同批已有同口径事实（值 -546 ≠ 21848），保留先到者",
          "interest_income 2023-01-31 'Interest Income before income taxes'：同批已有同口径事实（值 -254 ≠ 17016），保留先到者",
          "net_income 2025-01-31 'Net income per common share Basic'：同批已有同口径事实（值 20157 ≠ 8041），保留先到者",
          "net_income 2024-01-31 'Net income per common share Basic'：同批已有同口径事实（值 16270 ≠ 8077），保留先到者",
          "net_income 2023-01-31 'Net income per common share Basic'：同批已有同口径事实（值 11292 ≠ 8171），保留先到者",
          "net_income 2025-01-31 'Net income per common share Diluted'：同批已有同口径事实（值 20157 ≠ 8081），保留先到者",
          "net_income 2024-01-31 'Net income per common share Diluted'：同批已有同口径事实（值 16270 ≠ 8108），保留先到者",
          "net_income 2023-01-31 'Net income per common share Diluted'：同批已有同口径事实（值 11292 ≠ 8202），保留先到者",
          "net_income 2025-01-31 'Net income per common share Dividends declared per common share'：同批已有同口径事实（值 20157 ≠ 0.8300），保留先到者",
          "net_income 2024-01-31 'Net income per common share Dividends declared per common share'：同批已有同口径事实（值 16270 ≠ 0.7600），保留先到者",
          "net_income 2023-01-31 'Net income per common share Dividends declared per common share'：同批已有同口径事实（值 11292 ≠ 0.7467），保留先到者",
          "cash_dividends_paid 2025-01-31 'Dividends paid to noncontrolling interest'：同批已有同口径事实（值 -6688 ≠ -576），保留先到者",
          "cash_dividends_paid 2024-01-31 'Dividends paid to noncontrolling interest'：同批已有同口径事实（值 -6140 ≠ -763），保留先到者",
          "cash_dividends_paid 2023-01-31 'Dividends paid to noncontrolling interest'：同批已有同口径事实（值 -6114 ≠ -444），保留先到者",
          "gross_profit 2025-01-31 'Gross profit'：同批已有同口径事实（值 162785 ≠ 24.1），保留先到者",
          "gross_profit 2024-01-31 'Gross profit'：同批已有同口径事实（值 152495 ≠ 23.7），保留先到者",
          "gross_profit 2023-01-31 'Gross profit'：同批已有同口径事实（值 142160 ≠ 23.5），保留先到者",
          "total_operating_expenses 2025-01-31 'Operating expenses'：同批已有同口径事实（值 139884 ≠ 20.7），保留先到者",
          "total_operating_expenses 2024-01-31 'Operating expenses'：同批已有同口径事实（值 130971 ≠ 20.4），保留先到者",
          "total_operating_expenses 2023-01-31 'Operating expenses'：同批已有同口径事实（值 127140 ≠ 21.0），保留先到者",
          "operating_income 2025-01-31 'Operating income'：同批已有同口径事实（值 29348 ≠ 4.4），保留先到者",
          "operating_income 2024-01-31 'Operating income'：同批已有同口径事实（值 27012 ≠ 4.2），保留先到者",
          "operating_income 2023-01-31 'Operating income'：同批已有同口径事实（值 20428 ≠ 3.4），保留先到者",
          "net_sales 2025-01-31 'Percentage of net sales Unit counts at period end'：同批已有同口径事实（值 674538 ≠ 10771），保留先到者",
          "net_sales 2024-01-31 'Percentage of net sales Unit counts at period end'：同批已有同口径事实（值 642637 ≠ 10616），保留先到者",
          "net_sales 2023-01-31 'Percentage of net sales Unit counts at period end'：同批已有同口径事实（值 605881 ≠ 10623），保留先到者",
          "net_sales 2025-01-31 'Percentage of net sales Retail square feet at period end'：同批已有同口径事实（值 674538 ≠ 1053），保留先到者",
          "net_sales 2024-01-31 'Percentage of net sales Retail square feet at period end'：同批已有同口径事实（值 642637 ≠ 1053），保留先到者",
          "net_sales 2023-01-31 'Percentage of net sales Retail square feet at period end'：同批已有同口径事实（值 605881 ≠ 1056），保留先到者"
        ],
        "duplicate_details": [
          "cfo_operating 2025-01-31 'Net cash provided by operating activities'：同批同值重复，保留先到者",
          "cfo_operating 2024-01-31 'Net cash provided by operating activities'：同批同值重复，保留先到者",
          "cfo_operating 2023-01-31 'Net cash provided by operating activities'：同批同值重复，保留先到者",
          "cfi_investing 2025-01-31 'Net cash used in investing activities(1)'：同批同值重复，保留先到者",
          "cfi_investing 2024-01-31 'Net cash used in investing activities(1)'：同批同值重复，保留先到者",
          "cfi_investing 2023-01-31 'Net cash used in investing activities(1)'：同批同值重复，保留先到者",
          "cff_financing 2025-01-31 'Net cash used in financing activities'：同批同值重复，保留先到者",
          "cff_financing 2024-01-31 'Net cash used in financing activities'：同批同值重复，保留先到者",
          "cff_financing 2023-01-31 'Net cash used in financing activities'：同批同值重复，保留先到者",
          "net_sales 2025-01-31 'Net sales'：同批同值重复，保留先到者",
          "net_sales 2024-01-31 'Net sales'：同批同值重复，保留先到者",
          "net_sales 2023-01-31 'Net sales'：同批同值重复，保留先到者",
          "other_income 2025-01-31 'Membership and other income(1)'：同批同值重复，保留先到者",
          "other_income 2024-01-31 'Membership and other income(1)'：同批同值重复，保留先到者",
          "other_income 2023-01-31 'Membership and other income(1)'：同批同值重复，保留先到者",
          "total_revenue 2025-01-31 'Total revenues'：同批同值重复，保留先到者",
          "total_revenue 2024-01-31 'Total revenues'：同批同值重复，保留先到者",
          "total_revenue 2023-01-31 'Total revenues'：同批同值重复，保留先到者",
          "operating_income 2025-01-31 'Operating income'：同批同值重复，保留先到者",
          "operating_income 2024-01-31 'Operating income'：同批同值重复，保留先到者",
          "operating_income 2023-01-31 'Operating income'：同批同值重复，保留先到者",
          "net_income 2025-01-31 'Consolidated net income'：同批同值重复，保留先到者",
          "net_income 2024-01-31 'Consolidated net income'：同批同值重复，保留先到者",
          "net_income 2023-01-31 'Consolidated net income'：同批同值重复，保留先到者"
        ]
      },
      "extraction_gaps_written": 170,
      "gap_rows": 180,
      "accounted_gap_rows": 180,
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
        "rejected_conflicts": 30,
        "duplicates": 116,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_dividends_paid: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_dividends_paid: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cash_dividends_paid: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "gross_profit: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "gross_profit: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "gross_profit: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_operating_expenses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "operating_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "operating_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "operating_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_sales: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_sales: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_sales: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_sales: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_sales: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_sales: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "net_sales 2025-01-31 'Net sales'：库内已有同值事实，保留先到者",
          "net_sales 2024-01-31 'Net sales'：库内已有同值事实，保留先到者",
          "net_sales 2023-01-31 'Net sales'：库内已有同值事实，保留先到者",
          "other_income 2025-01-31 'Membership and other income'：库内已有同值事实，保留先到者",
          "other_income 2024-01-31 'Membership and other income'：库内已有同值事实，保留先到者",
          "other_income 2023-01-31 'Membership and other income'：库内已有同值事实，保留先到者",
          "total_revenue 2025-01-31 'Total revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2024-01-31 'Total revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2023-01-31 'Total revenues'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2025-01-31 'Cost of sales'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-01-31 'Cost of sales'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-01-31 'Cost of sales'：库内已有同值事实，保留先到者",
          "general_and_administrative 2025-01-31 'Operating, selling, general and administrative expenses'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-01-31 'Operating, selling, general and administrative expenses'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-01-31 'Operating, selling, general and administrative expenses'：库内已有同值事实，保留先到者",
          "operating_income 2025-01-31 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2024-01-31 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2023-01-31 'Operating income'：库内已有同值事实，保留先到者",
          "interest_income 2025-01-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2024-01-31 'Interest income'：库内已有同值事实，保留先到者",
          "interest_income 2023-01-31 'Interest income'：库内已有同值事实，保留先到者",
          "income_tax_expense 2025-01-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-01-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-01-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "net_income 2025-01-31 'Consolidated net income'：库内已有同值事实，保留先到者",
          "net_income 2024-01-31 'Consolidated net income'：库内已有同值事实，保留先到者",
          "net_income 2023-01-31 'Consolidated net income'：库内已有同值事实，保留先到者",
          "basic_eps 2025-01-31 'Basic net income per common share attributable to Walmart'：库内已有同值事实，保留先到者",
          "basic_eps 2024-01-31 'Basic net income per common share attributable to Walmart'：库内已有同值事实，保留先到者",
          "basic_eps 2023-01-31 'Basic net income per common share attributable to Walmart'：库内已有同值事实，保留先到者",
          "diluted_eps 2025-01-31 'Diluted net income per common share attributable to Walmart'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-01-31 'Diluted net income per common share attributable to Walmart'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-01-31 'Diluted net income per common share attributable to Walmart'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2025-01-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-01-31 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "inventories 2025-01-31 'Inventories'：库内已有同值事实，保留先到者",
          "inventories 2024-01-31 'Inventories'：库内已有同值事实，保留先到者",
          "total_current_assets 2025-01-31 'Total current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-01-31 'Total current assets'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2025-01-31 'Property and equipment, net'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-01-31 'Property and equipment, net'：库内已有同值事实，保留先到者",
          "goodwill 2025-01-31 'Goodwill'：库内已有同值事实，保留先到者",
          "goodwill 2024-01-31 'Goodwill'：库内已有同值事实，保留先到者",
          "total_assets 2025-01-31 'Total assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-01-31 'Total assets'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2025-01-31 'Short-term borrowings'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2024-01-31 'Short-term borrowings'：库内已有同值事实，保留先到者",
          "accounts_payable 2025-01-31 'Accounts payable'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-01-31 'Accounts payable'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2025-01-31 'Total current liabilities'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-01-31 'Total current liabilities'：库内已有同值事实，保留先到者",
          "long_term_debt 2025-01-31 'Long-term debt'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-01-31 'Long-term debt'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2025-01-31 'Capital in excess of par value'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-01-31 'Capital in excess of par value'：库内已有同值事实，保留先到者",
          "retained_earnings 2025-01-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-01-31 'Retained earnings'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2025-01-31 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-01-31 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "minority_interest 2025-01-31 'Nonredeemable noncontrolling interest'：库内已有同值事实，保留先到者",
          "minority_interest 2024-01-31 'Nonredeemable noncontrolling interest'：库内已有同值事实，保留先到者",
          "total_equity 2025-01-31 \"Total shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_equity 2024-01-31 \"Total shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2025-01-31 \"Total liabilities, redeemable noncontrolling interest, and shareholders' equity\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-01-31 \"Total liabilities, redeemable noncontrolling interest, and shareholders' equity\"：库内已有同值事实，保留先到者",
          "depreciation_amortization 2025-01-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2024-01-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2023-01-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "cfo_operating 2025-01-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-01-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-01-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2025-01-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-01-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-01-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2025-01-31 'Dividends paid'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-01-31 'Dividends paid'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-01-31 'Dividends paid'：库内已有同值事实，保留先到者",
          "cff_financing 2025-01-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-01-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-01-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2025-01-31 'Effect of exchange rates on cash, cash equivalents and restricted cash'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-01-31 'Effect of exchange rates on cash, cash equivalents and restricted cash'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-01-31 'Effect of exchange rates on cash, cash equivalents and restricted cash'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2025-01-31 'Net increase (decrease) in cash, cash equivalents and restricted cash'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2024-01-31 'Net increase (decrease) in cash, cash equivalents and restricted cash'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2023-01-31 'Net increase (decrease) in cash, cash equivalents and restricted cash'：库内已有同值事实，保留先到者",
          "cfo_operating 2025-01-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-01-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-01-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2025-01-31 'Net cash used in investing activities(1)'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-01-31 'Net cash used in investing activities(1)'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-01-31 'Net cash used in investing activities(1)'：库内已有同值事实，保留先到者",
          "cff_financing 2025-01-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-01-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-01-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "net_sales 2025-01-31 'Net sales'：库内已有同值事实，保留先到者",
          "net_sales 2024-01-31 'Net sales'：库内已有同值事实，保留先到者",
          "net_sales 2023-01-31 'Net sales'：库内已有同值事实，保留先到者",
          "other_income 2025-01-31 'Membership and other income(1)'：库内已有同值事实，保留先到者",
          "other_income 2024-01-31 'Membership and other income(1)'：库内已有同值事实，保留先到者",
          "other_income 2023-01-31 'Membership and other income(1)'：库内已有同值事实，保留先到者",
          "total_revenue 2025-01-31 'Total revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2024-01-31 'Total revenues'：库内已有同值事实，保留先到者",
          "total_revenue 2023-01-31 'Total revenues'：库内已有同值事实，保留先到者",
          "gross_profit 2025-01-31 'Gross profit(2)'：库内已有同值事实，保留先到者",
          "gross_profit 2024-01-31 'Gross profit(2)'：库内已有同值事实，保留先到者",
          "gross_profit 2023-01-31 'Gross profit(2)'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2025-01-31 'Operating expenses(2)'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2024-01-31 'Operating expenses(2)'：库内已有同值事实，保留先到者",
          "total_operating_expenses 2023-01-31 'Operating expenses(2)'：库内已有同值事实，保留先到者",
          "operating_income 2025-01-31 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2024-01-31 'Operating income'：库内已有同值事实，保留先到者",
          "operating_income 2023-01-31 'Operating income'：库内已有同值事实，保留先到者",
          "net_income 2025-01-31 'Consolidated net income'：库内已有同值事实，保留先到者",
          "net_income 2024-01-31 'Consolidated net income'：库内已有同值事实，保留先到者",
          "net_income 2023-01-31 'Consolidated net income'：库内已有同值事实，保留先到者"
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
      "active_facts": 104,
      "commit": {
        "written": 104,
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
      "extraction_gaps_written": 733,
      "gap_rows": 741,
      "accounted_gap_rows": 741,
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
        "duplicates": 108,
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
          "total_revenue 2024-12-31 '营业收入合计'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 '营业收入合计'：库内已有同值事实，保留先到者",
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
          "total_revenue 2024-12-31 '营业收入合计'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 '营业收入合计'：库内已有同值事实，保留先到者",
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
        "PDF 报告级币种声明明确为 CNY；已用于无明确表内币种的表",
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
      "active_facts": 162,
      "commit": {
        "written": 162,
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
      "extraction_gaps_written": 525,
      "gap_rows": 528,
      "accounted_gap_rows": 528,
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
        "duplicates": 162,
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
          "accounts_receivable_net 2024-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 '应收账款'：库内已有同值事实，保留先到者",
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
          "accounts_receivable_net 2024-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 '应收账款'：库内已有同值事实，保留先到者",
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
      "active_facts": 64,
      "commit": {
        "written": 64,
        "superseded": 0,
        "rejected_conflicts": 2,
        "duplicates": 0,
        "gaps": 26,
        "unresolved_cells": 0,
        "conflict_details": [
          "long_term_debt 2024-12-31 '应付债券'：同批已有同口径事实（值 122040 ≠ 967042），保留先到者",
          "long_term_debt 2023-12-31 '应付债券'：同批已有同口径事实（值 135161 ≠ 964007），保留先到者"
        ],
        "duplicate_details": []
      },
      "extraction_gaps_written": 502,
      "gap_rows": 528,
      "accounted_gap_rows": 528,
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
        "duplicates": 64,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 '应收账款'：库内已有同值事实，保留先到者",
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
          "accumulated_other_comprehensive 2024-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2023-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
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
          "total_revenue 2024-12-31 '营业收入合计'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 '营业收入合计'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2024-12-31 '信用减值损失'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2023-12-31 '信用减值损失'：库内已有同值事实，保留先到者",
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
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者",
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
    },
    {
      "document_id": "ashare-600036-2024",
      "sha256": "44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3",
      "pages": 362,
      "tables": 258,
      "active_facts": 50,
      "commit": {
        "written": 50,
        "superseded": 0,
        "rejected_conflicts": 24,
        "duplicates": 2,
        "gaps": 15,
        "unresolved_cells": 0,
        "conflict_details": [
          "interest_income 2024-12-31 '利息收入'：同批已有同口径事实（值 374271 ≠ 347786），保留先到者",
          "interest_income 2023-12-31 '利息收入'：同批已有同口径事实（值 375610 ≠ 351273），保留先到者",
          "interest_expense 2024-12-31 '利息支出'：同批已有同口径事实（值 -162994 ≠ -142293），保留先到者",
          "interest_expense 2023-12-31 '利息支出'：同批已有同口径事实（值 -160941 ≠ -143568），保留先到者",
          "net_interest_income 2024-12-31 '净利息收入'：同批已有同口径事实（值 211277 ≠ 205493），保留先到者",
          "net_interest_income 2023-12-31 '净利息收入'：同批已有同口径事实（值 214669 ≠ 207705），保留先到者",
          "fee_commission_income 2024-12-31 '手续费及佣金收入'：同批已有同口径事实（值 81040 ≠ 67938），保留先到者",
          "fee_commission_income 2023-12-31 '手续费及佣金收入'：同批已有同口径事实（值 92834 ≠ 79279），保留先到者",
          "fee_commission_expense 2024-12-31 '手续费及佣金支出'：同批已有同口径事实（值 -8946 ≠ -7580），保留先到者",
          "fee_commission_expense 2023-12-31 '手续费及佣金支出'：同批已有同口径事实（值 -8726 ≠ -7423），保留先到者",
          "net_fee_commission_income 2024-12-31 '净手续费及佣金收入'：同批已有同口径事实（值 72094 ≠ 60358），保留先到者",
          "net_fee_commission_income 2023-12-31 '净手续费及佣金收入'：同批已有同口径事实（值 84108 ≠ 71856），保留先到者",
          "investment_income 2024-12-31 '投资收益'：同批已有同口径事实（值 29880 ≠ 26468），保留先到者",
          "investment_income 2023-12-31 '投资收益'：同批已有同口径事实（值 22176 ≠ 20316），保留先到者",
          "total_revenue 2024-12-31 '营业收入合计'：同批已有同口径事实（值 337488 ≠ 305385），保留先到者",
          "total_revenue 2023-12-31 '营业收入合计'：同批已有同口径事实（值 339123 ≠ 307441），保留先到者",
          "provision_for_credit_losses 2024-12-31 '信用减值损失'：同批已有同口径事实（值 -39976 ≠ -36466），保留先到者",
          "provision_for_credit_losses 2023-12-31 '信用减值损失'：同批已有同口径事实（值 -41278 ≠ -36775），保留先到者",
          "operating_income 2024-12-31 '营业利润'：同批已有同口径事实（值 179019 ≠ 165547），保留先到者",
          "operating_income 2023-12-31 '营业利润'：同批已有同口径事实（值 176663 ≠ 163225），保留先到者",
          "income_before_tax 2024-12-31 '利润总额'：同批已有同口径事实（值 178652 ≠ 165173），保留先到者",
          "income_before_tax 2023-12-31 '利润总额'：同批已有同口径事实（值 176618 ≠ 163167），保留先到者",
          "net_income 2024-12-31 '净利润'：同批已有同口径事实（值 149559 ≠ 139148），保留先到者",
          "net_income 2023-12-31 '净利润'：同批已有同口径事实（值 148006 ≠ 137521），保留先到者"
        ],
        "duplicate_details": [
          "net_income 2024-12-31 '净利润'：同批同值重复，保留先到者",
          "net_income 2023-12-31 '净利润'：同批同值重复，保留先到者"
        ]
      },
      "extraction_gaps_written": 475,
      "gap_rows": 490,
      "accounted_gap_rows": 490,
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
        "rejected_conflicts": 24,
        "duplicates": 52,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "fee_commission_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "fee_commission_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "fee_commission_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "fee_commission_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_fee_commission_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_fee_commission_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "investment_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "investment_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "total_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "provision_for_credit_losses: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "operating_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "operating_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "income_before_tax: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "total_loans 2024-12-31 '贷款和垫款'：库内已有同值事实，保留先到者",
          "total_loans 2023-12-31 '贷款和垫款'：库内已有同值事实，保留先到者",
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
          "total_assets 2024-12-31 '资产合计'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 '资产合计'：库内已有同值事实，保留先到者",
          "deposits 2024-12-31 '客户存款'：库内已有同值事实，保留先到者",
          "deposits 2023-12-31 '客户存款'：库内已有同值事实，保留先到者",
          "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 '应付债券'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 '应付债券'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 '利息支出'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 '利息支出'：库内已有同值事实，保留先到者",
          "net_interest_income 2024-12-31 '净利息收入'：库内已有同值事实，保留先到者",
          "net_interest_income 2023-12-31 '净利息收入'：库内已有同值事实，保留先到者",
          "fee_commission_income 2024-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者",
          "fee_commission_income 2023-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者",
          "fee_commission_expense 2024-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者",
          "fee_commission_expense 2023-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者",
          "net_fee_commission_income 2024-12-31 '净手续费及佣金收入'：库内已有同值事实，保留先到者",
          "net_fee_commission_income 2023-12-31 '净手续费及佣金收入'：库内已有同值事实，保留先到者",
          "investment_income 2024-12-31 '投资收益'：库内已有同值事实，保留先到者",
          "investment_income 2023-12-31 '投资收益'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 '营业收入合计'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 '营业收入合计'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2024-12-31 '信用减值损失'：库内已有同值事实，保留先到者",
          "provision_for_credit_losses 2023-12-31 '信用减值损失'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "跨页续表合并：表86 → 表85，页[139]",
        "跨页续表合并：表87 → 表85，页[140]",
        "跨页续表合并：表88 → 表85，页[141]",
        "LLM 补充通道未启用",
        "未提供独立来源，交叉校验结果为 no_data"
      ]
    },
    {
      "document_id": "ashare-000333-2024",
      "sha256": "b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9",
      "pages": 295,
      "tables": 323,
      "active_facts": 100,
      "commit": {
        "written": 100,
        "superseded": 0,
        "rejected_conflicts": 4,
        "duplicates": 0,
        "gaps": 4,
        "unresolved_cells": 0,
        "conflict_details": [
          "long_term_debt 2024-12-31 '应付债券'：同批已有同口径事实（值 10491757 ≠ 3266775），保留先到者",
          "long_term_debt 2023-12-31 '应付债券'：同批已有同口径事实（值 46138736 ≠ 3217969），保留先到者",
          "interest_income 2024-12-31 '利息收入'：同批已有同口径事实（值 1934090 ≠ 7200991），保留先到者",
          "interest_income 2023-12-31 '利息收入'：同批已有同口径事实（值 1671908 ≠ 6951446），保留先到者"
        ],
        "duplicate_details": []
      },
      "extraction_gaps_written": 535,
      "gap_rows": 539,
      "accounted_gap_rows": 539,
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
        "duplicates": 100,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "contract_assets 2024-12-31 '合同资产'：库内已有同值事实，保留先到者",
          "contract_assets 2023-12-31 '合同资产'：库内已有同值事实，保留先到者",
          "other_receivables 2024-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "other_receivables 2023-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "other_receivables 2024-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "other_receivables 2023-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "inventories 2024-12-31 '存货'：库内已有同值事实，保留先到者",
          "inventories 2023-12-31 '存货'：库内已有同值事实，保留先到者",
          "other_current_assets 2024-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "other_current_assets 2023-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "other_current_assets 2024-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "other_current_assets 2023-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "goodwill 2024-12-31 '商誉'：库内已有同值事实，保留先到者",
          "goodwill 2023-12-31 '商誉'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2024-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2023-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2024-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2023-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "deferred_revenue 2024-12-31 '递延收益'：库内已有同值事实，保留先到者",
          "deferred_revenue 2023-12-31 '递延收益'：库内已有同值事实，保留先到者",
          "deferred_revenue 2024-12-31 '递延收益'：库内已有同值事实，保留先到者",
          "deferred_revenue 2023-12-31 '递延收益'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2024-12-31 '其他非流动负债'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2023-12-31 '其他非流动负债'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2023-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2023-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "minority_interest 2024-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2023-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 '营业收入'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 '营业收入'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 '营业收入'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 '营业收入'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "fee_commission_income 2024-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者",
          "fee_commission_income 2023-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者",
          "fee_commission_expense 2024-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者",
          "fee_commission_expense 2023-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2024-12-31 '归属于母公司股东的 净利润'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2023-12-31 '归属于母公司股东的 净利润'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2024-12-31 '归属于母公司股东的 净利润'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2023-12-31 '归属于母公司股东的 净利润'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "跨页续表合并：表11 → 表9，页[10]",
        "跨页续表合并：表196 → 表195，页[157]",
        "跨页续表合并：表198 → 表197，页[159]",
        "LLM 补充通道未启用",
        "未提供独立来源，交叉校验结果为 no_data"
      ]
    },
    {
      "document_id": "ashare-002594-2024",
      "sha256": "e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3",
      "pages": 290,
      "tables": 442,
      "active_facts": 66,
      "commit": {
        "written": 66,
        "superseded": 0,
        "rejected_conflicts": 0,
        "duplicates": 0,
        "gaps": 13,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": []
      },
      "extraction_gaps_written": 652,
      "gap_rows": 665,
      "accounted_gap_rows": 665,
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
        "duplicates": 66,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": [
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "other_receivables 2024-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "other_receivables 2023-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "inventories 2024-12-31 '存货'：库内已有同值事实，保留先到者",
          "inventories 2023-12-31 '存货'：库内已有同值事实，保留先到者",
          "contract_assets 2024-12-31 '合同资产'：库内已有同值事实，保留先到者",
          "contract_assets 2023-12-31 '合同资产'：库内已有同值事实，保留先到者",
          "other_current_assets 2024-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "other_current_assets 2023-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "goodwill 2024-12-31 '商誉'：库内已有同值事实，保留先到者",
          "goodwill 2023-12-31 '商誉'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2024-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2023-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2024-12-31 '其他非流动负债'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2023-12-31 '其他非流动负债'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 '营业收入'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 '营业收入'：库内已有同值事实，保留先到者",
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
          "investment_income 2024-12-31 '投资收益'：库内已有同值事实，保留先到者",
          "investment_income 2023-12-31 '投资收益'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 '基本每股收益'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 '基本每股收益'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 '稀释每股收益'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-31 '稀释每股收益'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "PDF 报告级币种声明明确为 CNY；已用于无明确表内币种的表",
        "跨页续表合并：表230 → 表229，页[143]",
        "跨页续表合并：表233 → 表232，页[146]",
        "LLM 补充通道未启用",
        "未提供独立来源，交叉校验结果为 no_data"
      ]
    },
    {
      "document_id": "ashare-600276-2024",
      "sha256": "7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc",
      "pages": 249,
      "tables": 448,
      "active_facts": 164,
      "commit": {
        "written": 164,
        "superseded": 0,
        "rejected_conflicts": 0,
        "duplicates": 0,
        "gaps": 4,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": []
      },
      "extraction_gaps_written": 756,
      "gap_rows": 760,
      "accounted_gap_rows": 760,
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
        "duplicates": 164,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": [
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 '应收账款'：库内已有同值事实，保留先到者",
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
          "deferred_revenue 2024-12-31 '递延收益'：库内已有同值事实，保留先到者",
          "deferred_revenue 2023-12-31 '递延收益'：库内已有同值事实，保留先到者",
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
          "total_equity 2024-12-31 '所有者权益（或股东 权益）合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '所有者权益（或股东 权益）合计'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 '应收账款'：库内已有同值事实，保留先到者",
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
          "deferred_revenue 2024-12-31 '递延收益'：库内已有同值事实，保留先到者",
          "deferred_revenue 2023-12-31 '递延收益'：库内已有同值事实，保留先到者",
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
          "total_equity 2024-12-31 '所有者权益（或股东 权益）合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '所有者权益（或股东 权益）合计'：库内已有同值事实，保留先到者",
          "total_operating_revenue 2024-12-31 '一、营业总收入'：库内已有同值事实，保留先到者",
          "total_operating_revenue 2023-12-31 '一、营业总收入'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 '其中：营业收入'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 '其中：营业收入'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-31 '其中：营业成本'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-31 '其中：营业成本'：库内已有同值事实，保留先到者",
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
          "operating_income 2024-12-31 '三、营业利润（亏损以 \"－\"号填列）'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '三、营业利润（亏损以 \"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '四、利润总额（亏损总 额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '四、利润总额（亏损总 额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '五、净利润（净亏损以 \"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '五、净利润（净亏损以 \"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2024-12-31 '1.归属于母公司股 东的净利润（净亏损以 \"-\"号填列）'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2023-12-31 '1.归属于母公司股 东的净利润（净亏损以 \"-\"号填列）'：库内已有同值事实，保留先到者",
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
          "operating_income 2024-12-31 '二、营业利润（亏损以 \"－\"号填列）'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '二、营业利润（亏损以 \"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '三、利润总额（亏损总额 以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '三、利润总额（亏损总额 以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '四、净利润（净亏损以 \"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '四、净利润（净亏损以 \"－\"号填列）'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他 长期资产支付的现金'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他 长期资产支付的现金'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付 的现金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付 的现金'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 '四、汇率变动对现金及现金等价物 的影响'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 '四、汇率变动对现金及现金等价物 的影响'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2024-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2023-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净 额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净 额'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和 其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和 其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流 量净额'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流 量净额'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息 支付的现金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息 支付的现金'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 '筹资活动产生的现金流 量净额'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 '筹资活动产生的现金流 量净额'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 '四、汇率变动对现金及现金等 价物的影响'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 '四、汇率变动对现金及现金等 价物的影响'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2024-12-31 '五、现金及现金等价物净增加 额'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2023-12-31 '五、现金及现金等价物净增加 额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2024-12-31 '六、期末现金及现金等价物余 额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2023-12-31 '六、期末现金及现金等价物余 额'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "跨页续表合并：表15 → 表13，页[7]",
        "跨页续表合并：表196 → 表194，页[145]",
        "跨页续表合并：表198 → 表195，页[145]",
        "跨页续表合并：表199 → 表197，页[146]",
        "跨页续表合并：表201 → 表195，页[146]",
        "跨页续表合并：表202 → 表200，页[147]",
        "跨页续表合并：表210 → 表208，页[151]",
        "LLM 补充通道未启用",
        "未提供独立来源，交叉校验结果为 no_data"
      ]
    },
    {
      "document_id": "ashare-600031-2024",
      "sha256": "09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a",
      "pages": 255,
      "tables": 569,
      "active_facts": 190,
      "commit": {
        "written": 190,
        "superseded": 0,
        "rejected_conflicts": 10,
        "duplicates": 0,
        "gaps": 36,
        "unresolved_cells": 0,
        "conflict_details": [
          "interest_expense 2024-12-31 '其中：利息费用'：同批已有同口径事实（值 256435 ≠ 845080），保留先到者",
          "interest_expense 2023-12-31 '其中：利息费用'：同批已有同口径事实（值 377252 ≠ 1013550），保留先到者",
          "interest_income 2024-12-31 '利息收入'：同批已有同口径事实（值 609988 ≠ 1009363），保留先到者",
          "interest_income 2023-12-31 '利息收入'：同批已有同口径事实（值 797211 ≠ 980320），保留先到者",
          "cost_of_revenue 2024-12-31 '营业成本'：同批已有同口径事实（值 57216959 ≠ 1084472），保留先到者",
          "cost_of_revenue 2023-12-31 '营业成本'：同批已有同口径事实（值 54051053 ≠ 1116357），保留先到者",
          "marketing 2024-12-31 '销售费用'：同批已有同口径事实（值 5464214 ≠ -1084472），保留先到者",
          "marketing 2023-12-31 '销售费用'：同批已有同口径事实（值 5101926 ≠ -1116357），保留先到者",
          "marketing 2024-12-31 '销售费用'：同批已有同口径事实（值 80273 ≠ -8430），保留先到者",
          "marketing 2023-12-31 '销售费用'：同批已有同口径事实（值 72145 ≠ -441），保留先到者"
        ],
        "duplicate_details": []
      },
      "extraction_gaps_written": 831,
      "gap_rows": 867,
      "accounted_gap_rows": 867,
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
        "rejected_conflicts": 10,
        "duplicates": 190,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "interest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cost_of_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "cost_of_revenue: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "marketing: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "marketing: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "marketing: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "marketing: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "other_receivables 2024-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "other_receivables 2023-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "inventories 2024-12-31 '存货'：库内已有同值事实，保留先到者",
          "inventories 2023-12-31 '存货'：库内已有同值事实，保留先到者",
          "contract_assets 2024-12-31 '合同资产'：库内已有同值事实，保留先到者",
          "contract_assets 2023-12-31 '合同资产'：库内已有同值事实，保留先到者",
          "other_current_assets 2024-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "other_current_assets 2023-12-31 '其他流动资产'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者",
          "goodwill 2024-12-31 '商誉'：库内已有同值事实，保留先到者",
          "goodwill 2023-12-31 '商誉'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2024-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2023-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2024-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2023-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "deferred_revenue 2024-12-31 '递延收益'：库内已有同值事实，保留先到者",
          "deferred_revenue 2023-12-31 '递延收益'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2024-12-31 '其他非流动负债'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2023-12-31 '其他非流动负债'：库内已有同值事实，保留先到者",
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
          "accounts_receivable_net 2024-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "other_receivables 2024-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "other_receivables 2023-12-31 '其他应收款'：库内已有同值事实，保留先到者",
          "inventories 2024-12-31 '存货'：库内已有同值事实，保留先到者",
          "inventories 2023-12-31 '存货'：库内已有同值事实，保留先到者",
          "contract_assets 2024-12-31 '合同资产'：库内已有同值事实，保留先到者",
          "contract_assets 2023-12-31 '合同资产'：库内已有同值事实，保留先到者",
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
          "short_term_borrowings 2024-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2023-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "deferred_revenue 2024-12-31 '递延收益'：库内已有同值事实，保留先到者",
          "deferred_revenue 2023-12-31 '递延收益'：库内已有同值事实，保留先到者",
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
          "income_before_tax 2024-12-31 '四、利润总额（亏损总额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '四、利润总额（亏损总额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '五、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '五、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2024-12-31 '1.归属于母公司股东的净利润（净亏损 以\"-\"号填列）'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2023-12-31 '1.归属于母公司股东的净利润（净亏损 以\"-\"号填列）'：库内已有同值事实，保留先到者",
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
          "income_before_tax 2024-12-31 '三、利润总额（亏损总额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '三、利润总额（亏损总额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '四、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '四、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期资产支 付的现金'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期资产支 付的现金'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 '四、汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 '四、汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2024-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2023-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2024-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2023-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者",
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
          "fx_effect_on_cash 2024-12-31 '四、汇率变动对现金及现金等价物的影 响'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 '四、汇率变动对现金及现金等价物的影 响'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2024-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2023-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2024-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2023-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-31 '营业成本'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-31 '营业成本'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "跨页续表合并：表162 → 表160，页[91]",
        "跨页续表合并：表164 → 表160，页[92]",
        "跨页续表合并：表167 → 表165，页[93]",
        "跨页续表合并：表169 → 表165，页[94]",
        "跨页续表合并：表172 → 表170，页[95]",
        "跨页续表合并：表174 → 表170，页[96]",
        "跨页续表合并：表177 → 表175，页[97]",
        "跨页续表合并：表180 → 表178，页[98]",
        "跨页续表合并：表184 → 表182，页[100]",
        "LLM 补充通道未启用",
        "未提供独立来源，交叉校验结果为 no_data"
      ]
    },
    {
      "document_id": "pg-2024",
      "sha256": "7cd7ba09e0daa204f8df02215d011218e28e934ab2f1e0f87312124d380e5d39",
      "pages": 1,
      "tables": 84,
      "active_facts": 57,
      "commit": {
        "written": 57,
        "superseded": 0,
        "rejected_conflicts": 0,
        "duplicates": 0,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": []
      },
      "extraction_gaps_written": 126,
      "gap_rows": 126,
      "accounted_gap_rows": 126,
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
        "duplicates": 57,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": [
          "cash_and_equivalents 2024-06-30 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-06-30 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-06-30 'Accounts receivable'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-06-30 'Accounts receivable'：库内已有同值事实，保留先到者",
          "inventories 2024-06-30 'Total inventories'：库内已有同值事实，保留先到者",
          "inventories 2023-06-30 'Total inventories'：库内已有同值事实，保留先到者",
          "prepaid_and_other_current_assets 2024-06-30 'Prepaid expenses and other current assets'：库内已有同值事实，保留先到者",
          "prepaid_and_other_current_assets 2023-06-30 'Prepaid expenses and other current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-06-30 'TOTAL CURRENT ASSETS'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-06-30 'TOTAL CURRENT ASSETS'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-06-30 'PROPERTY, PLANT AND EQUIPMENT, NET'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-06-30 'PROPERTY, PLANT AND EQUIPMENT, NET'：库内已有同值事实，保留先到者",
          "goodwill 2024-06-30 'GOODWILL'：库内已有同值事实，保留先到者",
          "goodwill 2023-06-30 'GOODWILL'：库内已有同值事实，保留先到者",
          "total_assets 2024-06-30 'TOTAL ASSETS'：库内已有同值事实，保留先到者",
          "total_assets 2023-06-30 'TOTAL ASSETS'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-06-30 'Accounts payable'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-06-30 'Accounts payable'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-06-30 'TOTAL CURRENT LIABILITIES'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-06-30 'TOTAL CURRENT LIABILITIES'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-06-30 'LONG-TERM DEBT'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-06-30 'LONG-TERM DEBT'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-06-30 'TOTAL LIABILITIES'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-06-30 'TOTAL LIABILITIES'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-06-30 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2023-06-30 'Additional paid-in capital'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-06-30 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2023-06-30 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-06-30 'Retained earnings'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-06-30 'Retained earnings'：库内已有同值事实，保留先到者",
          "minority_interest 2024-06-30 'Noncontrolling interest'：库内已有同值事实，保留先到者",
          "minority_interest 2023-06-30 'Noncontrolling interest'：库内已有同值事实，保留先到者",
          "total_equity 2024-06-30 \"TOTAL SHAREHOLDERS' EQUITY\"：库内已有同值事实，保留先到者",
          "total_equity 2023-06-30 \"TOTAL SHAREHOLDERS' EQUITY\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-06-30 \"TOTAL LIABILITIES AND SHAREHOLDERS' EQUITY\"：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2023-06-30 \"TOTAL LIABILITIES AND SHAREHOLDERS' EQUITY\"：库内已有同值事实，保留先到者",
          "depreciation_amortization 2024-06-30 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2023-06-30 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2022-06-30 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-06-30 'TOTAL OPERATING ACTIVITIES'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-06-30 'TOTAL OPERATING ACTIVITIES'：库内已有同值事实，保留先到者",
          "cfo_operating 2022-06-30 'TOTAL OPERATING ACTIVITIES'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-06-30 'TOTAL INVESTING ACTIVITIES'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-06-30 'TOTAL INVESTING ACTIVITIES'：库内已有同值事实，保留先到者",
          "cfi_investing 2022-06-30 'TOTAL INVESTING ACTIVITIES'：库内已有同值事实，保留先到者",
          "cff_financing 2024-06-30 'TOTAL FINANCING ACTIVITIES'：库内已有同值事实，保留先到者",
          "cff_financing 2023-06-30 'TOTAL FINANCING ACTIVITIES'：库内已有同值事实，保留先到者",
          "cff_financing 2022-06-30 'TOTAL FINANCING ACTIVITIES'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-06-30 'EFFECT OF EXCHANGE RATE CHANGES ON CASH, CASH EQUIVALENTS AND RESTRICTED CASH'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-06-30 'EFFECT OF EXCHANGE RATE CHANGES ON CASH, CASH EQUIVALENTS AND RESTRICTED CASH'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2022-06-30 'EFFECT OF EXCHANGE RATE CHANGES ON CASH, CASH EQUIVALENTS AND RESTRICTED CASH'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 'Net cash used in investing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 'Net cash used in financing activities'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "HTML 唯一 inline XBRL 报告币种：USD",
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "pep-2024",
      "sha256": "8b193be29130137d159eb2d4d00ec028243212b08dfdf370e040f5fc5e41d1ff",
      "pages": 1,
      "tables": 115,
      "active_facts": 79,
      "commit": {
        "written": 79,
        "superseded": 0,
        "rejected_conflicts": 6,
        "duplicates": 0,
        "gaps": 3,
        "unresolved_cells": 0,
        "conflict_details": [
          "inventories 2024-12-28 'Inventories Work-in-process'：同批已有同口径事实（值 2440 ≠ 104），保留先到者",
          "inventories 2023-12-30 'Inventories Work-in-process'：同批已有同口径事实（值 2388 ≠ 104），保留先到者",
          "inventories 2024-12-28 'Inventories Finished goods'：同批已有同口径事实（值 2440 ≠ 2762），保留先到者",
          "inventories 2023-12-30 'Inventories Finished goods'：同批已有同口径事实（值 2388 ≠ 2842），保留先到者",
          "intangible_assets 2024-12-28 'Other Indefinite-Lived Intangible Assets'：同批已有同口径事实（值 1102 ≠ 13699），保留先到者",
          "intangible_assets 2023-12-30 'Other Indefinite-Lived Intangible Assets'：同批已有同口径事实（值 1199 ≠ 13730），保留先到者"
        ],
        "duplicate_details": []
      },
      "extraction_gaps_written": 162,
      "gap_rows": 165,
      "accounted_gap_rows": 165,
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
        "rejected_conflicts": 6,
        "duplicates": 79,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "inventories: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "inventories: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "inventories: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "inventories: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "intangible_assets: 异值冲突：现有来源权威度更高或相同，拒收候选",
          "intangible_assets: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "total_revenue 2024-12-28 'Net Revenue'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-30 'Net Revenue'：库内已有同值事实，保留先到者",
          "total_revenue 2022-12-31 'Net Revenue'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-28 'Cost of sales'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-30 'Cost of sales'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2022-12-31 'Cost of sales'：库内已有同值事实，保留先到者",
          "gross_profit 2024-12-28 'Gross profit'：库内已有同值事实，保留先到者",
          "gross_profit 2023-12-30 'Gross profit'：库内已有同值事实，保留先到者",
          "gross_profit 2022-12-31 'Gross profit'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-12-28 'Selling, general and administrative expenses'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-12-30 'Selling, general and administrative expenses'：库内已有同值事实，保留先到者",
          "general_and_administrative 2022-12-31 'Selling, general and administrative expenses'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-28 'Operating Profit'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-30 'Operating Profit'：库内已有同值事实，保留先到者",
          "operating_income 2022-12-31 'Operating Profit'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-28 'Net interest expense and other'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-30 'Net interest expense and other'：库内已有同值事实，保留先到者",
          "interest_expense 2022-12-31 'Net interest expense and other'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-28 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-30 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "income_tax_expense 2022-12-31 'Provision for income taxes'：库内已有同值事实，保留先到者",
          "net_income 2024-12-28 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2023-12-30 'Net income'：库内已有同值事实，保留先到者",
          "net_income 2022-12-31 'Net income'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-28 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-30 'Basic'：库内已有同值事实，保留先到者",
          "basic_eps 2022-12-31 'Basic'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-28 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-30 'Diluted'：库内已有同值事实，保留先到者",
          "diluted_eps 2022-12-31 'Diluted'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2024-12-28 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2023-12-30 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "depreciation_amortization 2022-12-31 'Depreciation and amortization'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-28 'Net Cash Provided by Operating Activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-30 'Net Cash Provided by Operating Activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2022-12-31 'Net Cash Provided by Operating Activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-28 'Net Cash Used for Investing Activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-30 'Net Cash Used for Investing Activities'：库内已有同值事实，保留先到者",
          "cfi_investing 2022-12-31 'Net Cash Used for Investing Activities'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-12-28 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-30 'Cash and cash equivalents'：库内已有同值事实，保留先到者",
          "short_term_investments 2024-12-28 'Short-term investments'：库内已有同值事实，保留先到者",
          "short_term_investments 2023-12-30 'Short-term investments'：库内已有同值事实，保留先到者",
          "inventories 2024-12-28 'Inventories Raw materials and packaging'：库内已有同值事实，保留先到者",
          "inventories 2023-12-30 'Inventories Raw materials and packaging'：库内已有同值事实，保留先到者",
          "prepaid_and_other_current_assets 2024-12-28 'Prepaid expenses and other current assets'：库内已有同值事实，保留先到者",
          "prepaid_and_other_current_assets 2023-12-30 'Prepaid expenses and other current assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-28 'Total Current Assets'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-30 'Total Current Assets'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2024-12-28 'Property, Plant and Equipment, net'：库内已有同值事实，保留先到者",
          "property_plant_equipment 2023-12-30 'Property, Plant and Equipment, net'：库内已有同值事实，保留先到者",
          "intangible_assets 2024-12-28 'Amortizable Intangible Assets, net'：库内已有同值事实，保留先到者",
          "intangible_assets 2023-12-30 'Amortizable Intangible Assets, net'：库内已有同值事实，保留先到者",
          "goodwill 2024-12-28 'Goodwill'：库内已有同值事实，保留先到者",
          "goodwill 2023-12-30 'Goodwill'：库内已有同值事实，保留先到者",
          "other_assets 2024-12-28 'Other Assets'：库内已有同值事实，保留先到者",
          "other_assets 2023-12-30 'Other Assets'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-28 'Total Assets'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-30 'Total Assets'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-28 'Accounts payable and other current liabilities'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-30 'Accounts payable and other current liabilities'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-28 'Total Current Liabilities'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-30 'Total Current Liabilities'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-28 'Long-Term Debt Obligations'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-30 'Long-Term Debt Obligations'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-28 'Total Liabilities'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-30 'Total Liabilities'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-28 'Retained earnings'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-12-30 'Retained earnings'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-28 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2023-12-30 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者",
          "minority_interest 2024-12-28 'Noncontrolling interests'：库内已有同值事实，保留先到者",
          "minority_interest 2023-12-30 'Noncontrolling interests'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-28 'Total Equity'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-30 'Total Equity'：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2024-12-28 'Total Liabilities and Equity'：库内已有同值事实，保留先到者",
          "total_liabilities_and_equity 2023-12-30 'Total Liabilities and Equity'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 'Net cash provided by operating activities'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "HTML 唯一 inline XBRL 报告币种：USD",
        "LLM 补充通道未启用"
      ]
    },
    {
      "document_id": "ashare-600887-2024",
      "sha256": "a82a81e52f52da3cd1b7f38ded08625dc18e3d4522b15d3ef76bf921e54c1f43",
      "pages": 270,
      "tables": 495,
      "active_facts": 130,
      "commit": {
        "written": 130,
        "superseded": 0,
        "rejected_conflicts": 0,
        "duplicates": 46,
        "gaps": 1,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": [
          "interest_expense 2024-12-31 '其中：利息费用'：同批同值重复，保留先到者",
          "interest_expense 2023-12-31 '其中：利息费用'：同批同值重复，保留先到者",
          "interest_income 2024-12-31 '利息收入'：同批同值重复，保留先到者",
          "interest_income 2023-12-31 '利息收入'：同批同值重复，保留先到者",
          "net_income_attributable_parent 2024-12-31 '1.归属于母公司股东的净利润（净亏损以\"-\"号填列）'：同批同值重复，保留先到者",
          "net_income_attributable_parent 2023-12-31 '1.归属于母公司股东的净利润（净亏损以\"-\"号填列）'：同批同值重复，保留先到者",
          "basic_eps 2024-12-31 '（一）基本每股收益(元/股)'：同批同值重复，保留先到者",
          "basic_eps 2023-12-31 '（一）基本每股收益(元/股)'：同批同值重复，保留先到者",
          "diluted_eps 2024-12-31 '（二）稀释每股收益(元/股)'：同批同值重复，保留先到者",
          "diluted_eps 2023-12-31 '（二）稀释每股收益(元/股)'：同批同值重复，保留先到者",
          "marketing 2024-12-31 '销售费用'：同批同值重复，保留先到者",
          "marketing 2023-12-31 '销售费用'：同批同值重复，保留先到者",
          "general_and_administrative 2024-12-31 '管理费用'：同批同值重复，保留先到者",
          "general_and_administrative 2023-12-31 '管理费用'：同批同值重复，保留先到者",
          "research_and_development 2024-12-31 '研发费用'：同批同值重复，保留先到者",
          "research_and_development 2023-12-31 '研发费用'：同批同值重复，保留先到者",
          "interest_expense 2024-12-31 '其中：利息费用'：同批同值重复，保留先到者",
          "interest_expense 2023-12-31 '其中：利息费用'：同批同值重复，保留先到者",
          "interest_income 2024-12-31 '利息收入'：同批同值重复，保留先到者",
          "interest_income 2023-12-31 '利息收入'：同批同值重复，保留先到者",
          "operating_income 2024-12-31 '营业利润（亏损以\"－\"号填列）'：同批同值重复，保留先到者",
          "operating_income 2023-12-31 '营业利润（亏损以\"－\"号填列）'：同批同值重复，保留先到者",
          "income_before_tax 2024-12-31 '利润总额（亏损总额以\"－\"号填列）'：同批同值重复，保留先到者",
          "income_before_tax 2023-12-31 '利润总额（亏损总额以\"－\"号填列）'：同批同值重复，保留先到者",
          "net_income 2024-12-31 '净利润（净亏损以\"－\"号填列）'：同批同值重复，保留先到者",
          "net_income 2023-12-31 '净利润（净亏损以\"－\"号填列）'：同批同值重复，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：同批同值重复，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：同批同值重复，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现金'：同批同值重复，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现金'：同批同值重复，保留先到者",
          "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：同批同值重复，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：同批同值重复，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现金'：同批同值重复，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现金'：同批同值重复，保留先到者",
          "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：同批同值重复，保留先到者",
          "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：同批同值重复，保留先到者"
        ]
      },
      "extraction_gaps_written": 838,
      "gap_rows": 839,
      "accounted_gap_rows": 839,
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
        "duplicates": 176,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [],
        "duplicate_details": [
          "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2024-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2023-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "minority_interest 2024-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2023-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 '所有者权益（或股东权益）合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '所有者权益（或股东权益）合计'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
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
          "short_term_borrowings 2024-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2023-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "deferred_revenue 2024-12-31 '递延收益'：库内已有同值事实，保留先到者",
          "deferred_revenue 2023-12-31 '递延收益'：库内已有同值事实，保留先到者",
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
          "total_equity 2024-12-31 '所有者权益（或股东权益）合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '所有者权益（或股东权益）合计'：库内已有同值事实，保留先到者",
          "total_operating_revenue 2024-12-31 '一、营业总收入'：库内已有同值事实，保留先到者",
          "total_operating_revenue 2023-12-31 '一、营业总收入'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 '其中：利息费用'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 '其中：利息费用'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '三、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '三、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '四、利润总额（亏损总额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '四、利润总额（亏损总额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '五、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '五、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2024-12-31 '1.归属于母公司股东的净利润（净亏损以\"-\"号填列）'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2023-12-31 '1.归属于母公司股东的净利润（净亏损以\"-\"号填列）'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 '其中：利息费用'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 '其中：利息费用'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2024-12-31 '1.归属于母公司股东的净利润（净亏损以\"-\"号填列）'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2023-12-31 '1.归属于母公司股东的净利润（净亏损以\"-\"号填列）'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者",
          "diluted_eps 2024-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者",
          "diluted_eps 2023-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者",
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
          "income_before_tax 2024-12-31 '三、利润总额（亏损总额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '三、利润总额（亏损总额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '四、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '四、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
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
          "other_income 2024-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "other_income 2023-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '利润总额（亏损总额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '利润总额（亏损总额以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 '四、汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 '四、汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2024-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2023-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2024-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2023-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2024-12-31 '四、汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "fx_effect_on_cash 2023-12-31 '四、汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2024-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "net_change_in_cash 2023-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2024-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者",
          "cash_at_end_of_period 2023-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者",
          "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期资产支付的现金'：库内已有同值事实，保留先到者",
          "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者",
          "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "跨页续表合并：表151 → 表149，页[88]",
        "跨页续表合并：表155 → 表153，页[90]",
        "跨页续表合并：表159 → 表157，页[92]",
        "跨页续表合并：表160 → 表158，页[92]",
        "跨页续表合并：表165 → 表163，页[95]",
        "跨页续表合并：表166 → 表164，页[95]",
        "LLM 补充通道未启用",
        "未提供独立来源，交叉校验结果为 no_data"
      ]
    },
    {
      "document_id": "ashare-601088-2024",
      "sha256": "4b3a8db26ae2fb07083966fadea0f92535cfbe6d0791c3318c6511113b138e8f",
      "pages": 291,
      "tables": 346,
      "active_facts": 229,
      "commit": {
        "written": 229,
        "superseded": 0,
        "rejected_conflicts": 1,
        "duplicates": 56,
        "gaps": 4,
        "unresolved_cells": 0,
        "conflict_details": [
          "long_term_debt 2023-12-31 '应付债券'：同批已有同口径事实（值 29636 ≠ 2972），保留先到者"
        ],
        "duplicate_details": [
          "marketing 2021-12-31 '销售费用'：同批同值重复，保留先到者",
          "marketing 2022-12-31 '销售费用'：同批同值重复，保留先到者",
          "marketing 2023-12-31 '销售费用'：同批同值重复，保留先到者",
          "marketing 2024-12-31 '销售费用'：同批同值重复，保留先到者",
          "general_and_administrative 2021-12-31 '管理费用'：同批同值重复，保留先到者",
          "general_and_administrative 2022-12-31 '管理费用'：同批同值重复，保留先到者",
          "general_and_administrative 2023-12-31 '管理费用'：同批同值重复，保留先到者",
          "general_and_administrative 2024-12-31 '管理费用'：同批同值重复，保留先到者",
          "research_and_development 2021-12-31 '研发费用'：同批同值重复，保留先到者",
          "research_and_development 2022-12-31 '研发费用'：同批同值重复，保留先到者",
          "research_and_development 2023-12-31 '研发费用'：同批同值重复，保留先到者",
          "research_and_development 2024-12-31 '研发费用'：同批同值重复，保留先到者",
          "basic_eps 2021-12-31 '基本每股收益（元/股）'：同批同值重复，保留先到者",
          "basic_eps 2022-12-31 '基本每股收益（元/股）'：同批同值重复，保留先到者",
          "basic_eps 2023-12-31 '基本每股收益（元/股）'：同批同值重复，保留先到者",
          "basic_eps 2024-12-31 '基本每股收益（元/股）'：同批同值重复，保留先到者",
          "total_current_assets 2020-12-31 '流动资产合计'：同批同值重复，保留先到者",
          "total_current_assets 2021-12-31 '流动资产合计'：同批同值重复，保留先到者",
          "total_current_assets 2022-12-31 '流动资产合计'：同批同值重复，保留先到者",
          "total_current_assets 2023-12-31 '流动资产合计'：同批同值重复，保留先到者",
          "total_current_assets 2024-12-31 '流动资产合计'：同批同值重复，保留先到者",
          "total_noncurrent_assets 2020-12-31 '非流动资产合计'：同批同值重复，保留先到者",
          "total_noncurrent_assets 2021-12-31 '非流动资产合计'：同批同值重复，保留先到者",
          "total_noncurrent_assets 2022-12-31 '非流动资产合计'：同批同值重复，保留先到者",
          "total_noncurrent_assets 2023-12-31 '非流动资产合计'：同批同值重复，保留先到者",
          "total_noncurrent_assets 2024-12-31 '非流动资产合计'：同批同值重复，保留先到者",
          "total_assets 2020-12-31 '资产总计'：同批同值重复，保留先到者",
          "total_assets 2021-12-31 '资产总计'：同批同值重复，保留先到者",
          "total_assets 2022-12-31 '资产总计'：同批同值重复，保留先到者",
          "total_assets 2023-12-31 '资产总计'：同批同值重复，保留先到者",
          "total_assets 2024-12-31 '资产总计'：同批同值重复，保留先到者",
          "total_current_liabilities 2020-12-31 '流动负债合计'：同批同值重复，保留先到者",
          "total_current_liabilities 2021-12-31 '流动负债合计'：同批同值重复，保留先到者",
          "total_current_liabilities 2022-12-31 '流动负债合计'：同批同值重复，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：同批同值重复，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：同批同值重复，保留先到者",
          "total_noncurrent_liabilities 2020-12-31 '非流动负债合计'：同批同值重复，保留先到者",
          "total_noncurrent_liabilities 2021-12-31 '非流动负债合计'：同批同值重复，保留先到者",
          "total_noncurrent_liabilities 2022-12-31 '非流动负债合计'：同批同值重复，保留先到者",
          "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：同批同值重复，保留先到者",
          "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：同批同值重复，保留先到者",
          "total_liabilities 2020-12-31 '负债合计'：同批同值重复，保留先到者",
          "total_liabilities 2021-12-31 '负债合计'：同批同值重复，保留先到者",
          "total_liabilities 2022-12-31 '负债合计'：同批同值重复，保留先到者",
          "total_liabilities 2023-12-31 '负债合计'：同批同值重复，保留先到者",
          "total_liabilities 2024-12-31 '负债合计'：同批同值重复，保留先到者",
          "minority_interest 2020-12-31 '少数股东权益'：同批同值重复，保留先到者",
          "minority_interest 2021-12-31 '少数股东权益'：同批同值重复，保留先到者",
          "minority_interest 2022-12-31 '少数股东权益'：同批同值重复，保留先到者",
          "minority_interest 2023-12-31 '少数股东权益'：同批同值重复，保留先到者",
          "minority_interest 2024-12-31 '少数股东权益'：同批同值重复，保留先到者",
          "total_equity 2020-12-31 '股东权益合计'：同批同值重复，保留先到者",
          "total_equity 2021-12-31 '股东权益合计'：同批同值重复，保留先到者",
          "total_equity 2022-12-31 '股东权益合计'：同批同值重复，保留先到者",
          "total_equity 2023-12-31 '股东权益合计'：同批同值重复，保留先到者",
          "total_equity 2024-12-31 '股东权益合计'：同批同值重复，保留先到者"
        ]
      },
      "extraction_gaps_written": 695,
      "gap_rows": 699,
      "accounted_gap_rows": 699,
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
        "rejected_conflicts": 1,
        "duplicates": 285,
        "gaps": 0,
        "unresolved_cells": 0,
        "conflict_details": [
          "long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选"
        ],
        "duplicate_details": [
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 '应收账款'：库内已有同值事实，保留先到者",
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
          "short_term_borrowings 2024-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "short_term_borrowings 2023-12-31 '短期借款'：库内已有同值事实，保留先到者",
          "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2024-12-31 '其他非流动负债'：库内已有同值事实，保留先到者",
          "other_long_term_liabilities 2023-12-31 '其他非流动负债'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "minority_interest 2024-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2023-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2024-12-31 '应收账款'：库内已有同值事实，保留先到者",
          "accounts_receivable_net 2023-12-31 '应收账款'：库内已有同值事实，保留先到者",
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
          "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者",
          "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者",
          "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "long_term_debt 2024-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "long_term_debt 2023-12-31 '长期借款'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2024-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "accumulated_other_comprehensive 2023-12-31 '其他综合收益'：库内已有同值事实，保留先到者",
          "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-31 '营业成本'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-31 '营业成本'：库内已有同值事实，保留先到者",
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
          "other_income 2024-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "other_income 2023-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-31 '所得税费用'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-31 '所得税费用'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2024-12-31 '1. 归属于母公司股东的净利润'：库内已有同值事实，保留先到者",
          "net_income_attributable_parent 2023-12-31 '1. 归属于母公司股东的净利润'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-31 '营业成本'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-31 '营业成本'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "research_and_development 2024-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "research_and_development 2023-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "interest_expense 2024-12-31 '其中：利息费用'：库内已有同值事实，保留先到者",
          "interest_expense 2023-12-31 '其中：利息费用'：库内已有同值事实，保留先到者",
          "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者",
          "other_income 2024-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "other_income 2023-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-31 '所得税费用'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-31 '所得税费用'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现金'：库内已有同值事实，保留先到者",
          "total_revenue 2020-12-31 '营业收入'：库内已有同值事实，保留先到者",
          "total_revenue 2021-12-31 '营业收入'：库内已有同值事实，保留先到者",
          "total_revenue 2022-12-31 '营业收入'：库内已有同值事实，保留先到者",
          "total_revenue 2023-12-31 '营业收入'：库内已有同值事实，保留先到者",
          "total_revenue 2024-12-31 '营业收入'：库内已有同值事实，保留先到者",
          "marketing 2020-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "marketing 2021-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "marketing 2022-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "marketing 2023-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "marketing 2024-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2020-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2021-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2022-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "research_and_development 2020-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "research_and_development 2021-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "research_and_development 2022-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "research_and_development 2023-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "research_and_development 2024-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "operating_income 2020-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "operating_income 2021-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "operating_income 2022-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "operating_income 2023-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "operating_income 2024-12-31 '营业利润'：库内已有同值事实，保留先到者",
          "income_before_tax 2020-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_before_tax 2021-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_before_tax 2022-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_before_tax 2023-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "income_before_tax 2024-12-31 '利润总额'：库内已有同值事实，保留先到者",
          "net_income 2020-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2021-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2022-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者",
          "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者",
          "basic_eps 2020-12-31 '基本每股收益（元/股）'：库内已有同值事实，保留先到者",
          "basic_eps 2021-12-31 '基本每股收益（元/股）'：库内已有同值事实，保留先到者",
          "basic_eps 2022-12-31 '基本每股收益（元/股）'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 '基本每股收益（元/股）'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 '基本每股收益（元/股）'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2020-12-31 '营业成本'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2021-12-31 '营业成本'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2022-12-31 '营业成本'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2023-12-31 '营业成本'：库内已有同值事实，保留先到者",
          "cost_of_revenue 2024-12-31 '营业成本'：库内已有同值事实，保留先到者",
          "marketing 2020-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "marketing 2021-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "marketing 2022-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "marketing 2023-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "marketing 2024-12-31 '销售费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2020-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2021-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2022-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2023-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "general_and_administrative 2024-12-31 '管理费用'：库内已有同值事实，保留先到者",
          "research_and_development 2020-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "research_and_development 2021-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "research_and_development 2022-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "research_and_development 2023-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "research_and_development 2024-12-31 '研发费用'：库内已有同值事实，保留先到者",
          "other_income 2020-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "other_income 2021-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "other_income 2022-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "other_income 2023-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "other_income 2024-12-31 '其他收益'：库内已有同值事实，保留先到者",
          "income_tax_expense 2020-12-31 '所得税费用'：库内已有同值事实，保留先到者",
          "income_tax_expense 2021-12-31 '所得税费用'：库内已有同值事实，保留先到者",
          "income_tax_expense 2022-12-31 '所得税费用'：库内已有同值事实，保留先到者",
          "income_tax_expense 2023-12-31 '所得税费用'：库内已有同值事实，保留先到者",
          "income_tax_expense 2024-12-31 '所得税费用'：库内已有同值事实，保留先到者",
          "basic_eps 2020-12-31 '基本每股收益（元/股）'：库内已有同值事实，保留先到者",
          "basic_eps 2021-12-31 '基本每股收益（元/股）'：库内已有同值事实，保留先到者",
          "basic_eps 2022-12-31 '基本每股收益（元/股）'：库内已有同值事实，保留先到者",
          "basic_eps 2023-12-31 '基本每股收益（元/股）'：库内已有同值事实，保留先到者",
          "basic_eps 2024-12-31 '基本每股收益（元/股）'：库内已有同值事实，保留先到者",
          "total_current_assets 2020-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2021-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2022-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2020-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2021-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2022-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2023-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2024-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_assets 2020-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2021-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2022-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2020-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2021-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2022-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2020-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2021-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2022-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2020-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2021-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2022-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "minority_interest 2020-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2021-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2022-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2023-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2024-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "total_equity 2020-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2021-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2022-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2020-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2021-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2022-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2020-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2021-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2022-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2023-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_assets 2024-12-31 '非流动资产合计'：库内已有同值事实，保留先到者",
          "total_assets 2020-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2021-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2022-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2020-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2021-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2022-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2020-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2021-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2022-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2020-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2021-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2022-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者",
          "minority_interest 2020-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2021-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2022-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2023-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "minority_interest 2024-12-31 '少数股东权益'：库内已有同值事实，保留先到者",
          "total_equity 2020-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2021-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2022-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2023-12-31 '股东权益合计'：库内已有同值事实，保留先到者",
          "total_equity 2024-12-31 '股东权益合计'：库内已有同值事实，保留先到者"
        ]
      },
      "warnings": [
        "跨页续表合并：表219 → 表218，页[137]",
        "跨页续表合并：表220 → 表218，页[138]",
        "跨页续表合并：表222 → 表221，页[140]",
        "跨页续表合并：表223 → 表221，页[141]",
        "跨页续表合并：表231 → 表230，页[149]",
        "LLM 补充通道未启用",
        "未提供独立来源，交叉校验结果为 no_data"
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
{"case": "pdf-01", "human_label": "healthy", "needs_review": false, "rule_candidates": 46, "llm_candidates": 44, "independent_suggestions": 136, "rejected_suggestions": 92, "example": [{"metric": "cash_and_equivalents", "value": "59295822956.89", "source_cell": [2, 2]}, {"metric": "cash_and_equivalents", "value": "69070136376.12", "source_cell": [2, 3]}]}
{"case": "pdf-02", "human_label": "healthy", "needs_review": false, "rule_candidates": 42, "llm_candidates": 40, "independent_suggestions": 79, "rejected_suggestions": 39, "example": [{"metric": "cash_and_equivalents", "value": "77252079198.82", "source_cell": [2, 2]}, {"metric": "cash_and_equivalents", "value": "72639127443.08", "source_cell": [2, 3]}]}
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
{"case": "pdf-29", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 15, "rejected_suggestions": 15, "example": []}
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
39 passed, 1091 deselected, 1 warning in 21.88s

```

