# P2 核心报告准备与未见保留集冻结

本轮承接已授权的数据验收、修复与分阶段本地提交。依据 ADR-0027，先冻结原报告级成员和集合，再独立建立事实标签；不调用生产解析器制造真值，不创建人工事实审批。

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-10-03T04:53:06+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 巨潮新主体正式年报来源查询 v1 | 退出 0 |
| 2026-10-03T04:54:47+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 抽取前固定核心报告成员与原文目录基线 | 退出 0 |
| 2026-10-03T04:56:58+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 核心成员与四份新报告原文准备 v1 | 退出 0 |
| 2026-10-03T04:58:44+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 冻结成员、原文与未见下载时间顺序复验 | 退出 0 |
| 2026-10-03T04:59:59+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 新核心成员准备代码 Ruff 初验 | 退出 1 |
| 2026-10-03T04:59:59+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 真实冻结成员与误用防线单测 | 退出 0 |
| 2026-10-03T05:00:23+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 新脚本与回归用例格式归一 | 退出 0 |
| 2026-10-03T05:00:25+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 核心报告准备全范围 Ruff 复验 | 退出 0 |
| 2026-10-03T05:00:25+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 核心报告准备全范围格式复验 | 退出 0 |
| 2026-10-03T05:00:26+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 核心报告准备类型检查 | 退出 1 |
| 2026-10-03T05:01:44+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 修正类型标注后全范围 mypy 复验 | 退出 0 |
| 2026-10-03T05:01:44+00:00 | `dca31cb2923d6c6b007af1dfee3cd7670e0a48c7` + 工作树 | 最终核对脚本重验冻结原文 | 退出 0 |

## 范围与选样依据

旧报告沿用已有来源、字节摘要和消费历史。新保留集使用未出现在既有归档清单及消费记录中的新主体，覆盖 SEC 和 A 股；先核对原文身份，再冻结下载字节与文档集合。成员选择不参考生产抽取成绩。

SEC 新候选的官方原报告链接：

- [宝洁 2024 Form 10-K](https://www.sec.gov/Archives/edgar/data/80424/000008042424000083/pg-20240630.htm)。
- [百事 2024 Form 10-K](https://www.sec.gov/Archives/edgar/data/77476/000007747625000007/pep-20241228.htm)。

IBM 2024 主申报将财务报表通过引用纳入，单个 HTML 并非完整财务原文，因此未选作本批核心原报告；没有根据生产评分替换样本。

本轮完成的报告成员冻结与后续包含事实的 `p2-gold-v1` manifest 属于不同制品。成员冻结不能替代事实标签、人类审阅、官方同口径对照或阶段退出验收。

## 巨潮新主体正式年报来源查询 v1

- 开始时间（UTC）：`2026-10-03T04:53:06+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/core-source-probe.py`
- 退出码：`0`

```text
600887 {"title": "内蒙古伊利实业集团股份有限公司2024年年度报告", "url": "https://static.cninfo.com.cn/finalpage/2025-04-30/1223421123.PDF"}
601088 {"title": "中国神华2024年度报告", "url": "https://static.cninfo.com.cn/finalpage/2025-03-22/1222870380.PDF"}

```

## 抽取前固定核心报告成员与原文目录基线

- 开始时间（UTC）：`2026-10-03T04:54:47+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/create-core-selection.py`
- 退出码：`0`

```text
成员选择 SHA256 9123c9c7f9507ddf069b27e3f0a4e276b9144300d3058d772211dd0b52ff783d
完整原文目录基线 53 候选成员 20 生产指纹 f47fb427be3355c213455eafba2df621c537bf981956d35edec7413f5e4a0cd4

```

## 核心成员与四份新报告原文准备 v1

- 开始时间（UTC）：`2026-10-03T04:56:58+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_prepare_core_data.py --selection backend/tests/fixtures/p2/p2-core-selection-v1.json --out-dir backend/var/p2-data/core-originals-v1`
- 退出码：`0`

```text
aapl-2025 development ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f 原文身份通过
msft-2025 development e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5 原文身份通过
jpm-2025 development 590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d 原文身份通过
tsla-2024 development e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff 原文身份通过
amzn-2025 development c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3 原文身份通过
gs-2025 development 451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141 原文身份通过
meta-2024 development a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff 原文身份通过
wmt-2025 development 9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893 原文身份通过
ashare-000001-2024 development 77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1 原文身份通过
ashare-600519-2024 development 5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30 原文身份通过
ashare-601318-2024 development 6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2 原文身份通过
ashare-600036-2024 development 44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3 原文身份通过
ashare-000333-2024 development b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9 原文身份通过
ashare-002594-2024 development e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3 原文身份通过
ashare-600276-2024 development 7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc 原文身份通过
ashare-600031-2024 development 09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a 原文身份通过
pg-2024 holdout 7cd7ba09e0daa204f8df02215d011218e28e934ab2f1e0f87312124d380e5d39 原文身份通过
pep-2024 holdout 8b193be29130137d159eb2d4d00ec028243212b08dfdf370e040f5fc5e41d1ff 原文身份通过
ashare-600887-2024 holdout a82a81e52f52da3cd1b7f38ded08625dc18e3d4522b15d3ef76bf921e54c1f43 原文身份通过
ashare-601088-2024 holdout 4b3a8db26ae2fb07083966fadea0f92535cfbe6d0791c3318c6511113b138e8f 原文身份通过
{"status": "documents_frozen_labels_pending", "counts": {"documents": 20, "markets": {"SEC": 10, "A_SHARE": 10}, "holdout": 4, "industries": 13, "report_years": [2024, 2025]}, "errors": []}
仅冻结报告成员；事实标签、人工审批和官方对照仍待完成。

```

## 冻结成员、原文与未见下载时间顺序复验

- 开始时间（UTC）：`2026-10-03T04:58:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_prepare_core_data.py --check-roster backend/tests/fixtures/p2/p2-core-roster-v1.json`
- 退出码：`0`

```text
{"status": "documents_frozen_labels_pending", "counts": {"documents": 20, "markets": {"SEC": 10, "A_SHARE": 10}, "holdout": 4, "industries": 13, "report_years": [2024, 2025]}, "errors": []}
仅冻结报告成员；事实标签、人工审批和官方对照仍待完成。

```

## 新核心成员准备代码 Ruff 初验

- 开始时间（UTC）：`2026-10-03T04:59:59+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check ../scripts/p2_prepare_core_data.py tests/test_p2_core_data_preparation.py`
- 退出码：`1`

```text
E501 Line too long (106 > 100)
  --> tests\test_p2_core_data_preparation.py:35:101
   |
33 |     output = tmp_path / "roster.json"
34 |     write_json(output, ROSTER)
35 |     assert output.read_bytes() == (ROOT / "backend/tests/fixtures/p2/p2-core-roster-v1.json").read_bytes()
   |                                                                                                     ^^^^^^
36 |     with pytest.raises(FileExistsError):
37 |         write_json(output, {})
   |

RUF043 Pattern passed to `match=` contains metacharacters but is neither escaped nor raw
  --> tests\test_p2_core_data_preparation.py:63:42
   |
61 |     else:
62 |         selection["documents"].pop()
63 |     with pytest.raises(ValueError, match="原报告重复|各10份"):
   |                                          ^^^^^^^^^^^^^^^^^^^
64 |         validate_members(selection, INVENTORY, CONSUMED)
   |
help: Use a raw string or `re.escape()` to make the intention explicit

E501 Line too long (107 > 100)
  --> tests\test_p2_core_data_preparation.py:75:101
   |
73 |         roster["documents"][0]["report_year"] -= 1
74 |     elif damage == "url":
75 |         roster["documents"][0]["artifact"]["source_url"] = roster["documents"][1]["artifact"]["source_url"]
   |                                                                                                     ^^^^^^^
76 |     elif damage == "old_bytes_as_new":
77 |         roster["documents"][-1]["artifact"]["sha256"] = next(iter(SELECTION["archive_before_download"].values()))
   |

E501 Line too long (113 > 100)
  --> tests\test_p2_core_data_preparation.py:77:101
   |
75 |         roster["documents"][0]["artifact"]["source_url"] = roster["documents"][1]["artifact"]["source_url"]
76 |     elif damage == "old_bytes_as_new":
77 |         roster["documents"][-1]["artifact"]["sha256"] = next(iter(SELECTION["archive_before_download"].values()))
   |                                                                                                     ^^^^^^^^^^^^^
78 |     else:
79 |         roster["production_sha256"] = "0" * 64
   |

E501 Line too long (118 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_prepare_core_data.py:114:101
    |
112 |     for document in documents:
113 |         target = targets[document.document_id]
114 |         for key in ("entity_key", "market", "industry", "report_year", "split", "previously_consumed", "source_kind"):
    |                                                                                                     ^^^^^^^^^^^^^^^^^^
115 |             if getattr(document, key) != target[key]:
116 |                 raise ValueError("冻结文档身份/集合与选择不同")
    |

E501 Line too long (117 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_prepare_core_data.py:121:101
    |
119 |         if target["archive_sha256"] and document.artifact.sha256 != target["archive_sha256"]:
120 |             raise ValueError("旧原文 byte hash 与选择不同")
121 |         if document.split == "holdout" and document.artifact.sha256 in selection["archive_before_download"].values():
    |                                                                                                     ^^^^^^^^^^^^^^^^^
122 |             raise ValueError("旧原文被重标为未见保留集")
123 |     return documents
    |

E501 Line too long (110 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_prepare_core_data.py:192:101
    |
190 |                 identity = verify_original(path, target)
191 |                 file_sha = digest(path)
192 |                 if target["split"] == "holdout" and file_sha in selection["archive_before_download"].values():
    |                                                                                                     ^^^^^^^^^^
193 |                     raise ValueError("新下载字节与已有原文重复，不能算未见报告")
194 |                 document = GoldDocument.model_validate({
    |

E501 Line too long (107 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_prepare_core_data.py:196:101
    |
194 |                 document = GoldDocument.model_validate({
195 |                     **{k:target[k] for k in ("document_id", "entity_key", "market", "industry",
196 |                                             "report_year", "split", "previously_consumed", "source_kind")},
    |                                                                                                     ^^^^^^^
197 |                     "report_type": "annual", "references": refs.get(file_sha, []),
198 |                     "artifact": {"path":path.relative_to(ROOT).as_posix(), "sha256":file_sha,
    |

E501 Line too long (129 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_prepare_core_data.py:217:101
    |
215 |               "selection":{"path":selection_path.relative_to(ROOT).as_posix(),
216 |                            "sha256":digest(selection_path)},
217 |               "git_head":subprocess.check_output([shutil.which("git") or "git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip(),
    |                                                                                                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
218 |               "production_sha256":fingerprint(), "preparer_sha256":digest(Path(__file__)),
219 |               "documents":documents, "provenance":proof, "errors":errors,
    |

Found 9 errors.

```

## 真实冻结成员与误用防线单测

- 开始时间（UTC）：`2026-10-03T04:59:59+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_core_data_preparation.py`
- 退出码：`0`

```text
..........                                                               [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
10 passed, 1 warning in 0.16s

```

## 新脚本与回归用例格式归一

- 开始时间（UTC）：`2026-10-03T05:00:23+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format ../scripts/p2_prepare_core_data.py tests/test_p2_core_data_preparation.py`
- 退出码：`0`

```text
2 files reformatted

```

## 核心报告准备全范围 Ruff 复验

- 开始时间（UTC）：`2026-10-03T05:00:25+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests migrations ../scripts`
- 退出码：`0`

```text
All checks passed!

```

## 核心报告准备全范围格式复验

- 开始时间（UTC）：`2026-10-03T05:00:25+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format --check app tests migrations ../scripts`
- 退出码：`0`

```text
240 files already formatted

```

## 核心报告准备类型检查

- 开始时间（UTC）：`2026-10-03T05:00:26+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy app tests`
- 退出码：`1`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_prepare_core_data.py:329: error: Returning Any from function declared to return "dict[Any, Any]"  [no-any-return]
Found 1 error in 1 file (checked 166 source files)

```

## 修正类型标注后全范围 mypy 复验

- 开始时间（UTC）：`2026-10-03T05:01:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy app tests`
- 退出码：`0`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 166 source files

```

## 最终核对脚本重验冻结原文

- 开始时间（UTC）：`2026-10-03T05:01:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_prepare_core_data.py --check-roster backend/tests/fixtures/p2/p2-core-roster-v1.json`
- 退出码：`0`

```text
{"status": "documents_frozen_labels_pending", "counts": {"documents": 20, "markets": {"SEC": 10, "A_SHARE": 10}, "holdout": 4, "industries": 13, "report_years": [2024, 2025]}, "errors": []}
本次核对脚本 SHA256 488c3ec5acaf5476578ebe2561bbae48aa8f76315ed9a1ce7c6843673256eae3
仅冻结报告成员；事实标签、人工审批和官方对照仍待完成。

```

## 本阶段结论与可复跑清单

以下汇总从已核对的冻结清单直接生成；原文身份核对不构成事实真值人工批准。

```json
{
  "documents": 20,
  "markets": {
    "SEC": 10,
    "A_SHARE": 10
  },
  "holdout": 4,
  "industries": 13,
  "report_years": [
    2024,
    2025
  ]
}
```

| 原报告 | 市场 | 年度 | 行业 | 集合 | 原文 SHA256 | 官方原文 |
|---|---|---|---|---|---|---|
| aapl-2025 | SEC | 2025 | 消费电子 | development | `ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f` | [原文](https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm) |
| msft-2025 | SEC | 2025 | 软件 | development | `e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5` | [原文](https://www.sec.gov/Archives/edgar/data/789019/000095017025100235/msft-20250630.htm) |
| jpm-2025 | SEC | 2025 | 银行 | development | `590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d` | [原文](https://www.sec.gov/Archives/edgar/data/19617/000162828026008131/jpm-20251231.htm) |
| tsla-2024 | SEC | 2024 | 汽车 | development | `e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff` | [原文](https://www.sec.gov/Archives/edgar/data/1318605/000162828025003063/tsla-20241231.htm) |
| amzn-2025 | SEC | 2025 | 零售 | development | `c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3` | [原文](https://www.sec.gov/Archives/edgar/data/1018724/000101872426000004/amzn-20251231.htm) |
| gs-2025 | SEC | 2025 | 银行 | development | `451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141` | [原文](https://www.sec.gov/Archives/edgar/data/886982/000088698226000091/gs-20251231.htm) |
| meta-2024 | SEC | 2024 | 互联网 | development | `a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff` | [原文](https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm) |
| wmt-2025 | SEC | 2025 | 零售 | development | `9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893` | [原文](https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm) |
| ashare-000001-2024 | A_SHARE | 2024 | 银行 | development | `77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1` | [原文](https://static.cninfo.com.cn/finalpage/2025-03-15/1222806505.PDF) |
| ashare-600519-2024 | A_SHARE | 2024 | 食品饮料 | development | `5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30` | [原文](https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF) |
| ashare-601318-2024 | A_SHARE | 2024 | 保险 | development | `6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2` | [原文](https://static.cninfo.com.cn/finalpage/2025-03-20/1222847447.PDF) |
| ashare-600036-2024 | A_SHARE | 2024 | 银行 | development | `44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3` | [原文](https://static.cninfo.com.cn/finalpage/2025-03-26/1222895154.PDF) |
| ashare-000333-2024 | A_SHARE | 2024 | 家电 | development | `b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9` | [原文](https://static.cninfo.com.cn/finalpage/2025-03-29/1222951181.PDF) |
| ashare-002594-2024 | A_SHARE | 2024 | 汽车 | development | `e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3` | [原文](https://static.cninfo.com.cn/finalpage/2025-03-25/1222881496.PDF) |
| ashare-600276-2024 | A_SHARE | 2024 | 医药 | development | `7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc` | [原文](https://static.cninfo.com.cn/finalpage/2025-03-31/1222961962.PDF) |
| ashare-600031-2024 | A_SHARE | 2024 | 工程机械 | development | `09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a` | [原文](https://static.cninfo.com.cn/finalpage/2025-04-18/1223129214.PDF) |
| pg-2024 | SEC | 2024 | 日用消费品 | holdout | `7cd7ba09e0daa204f8df02215d011218e28e934ab2f1e0f87312124d380e5d39` | [原文](https://www.sec.gov/Archives/edgar/data/80424/000008042424000083/pg-20240630.htm) |
| pep-2024 | SEC | 2024 | 食品饮料 | holdout | `8b193be29130137d159eb2d4d00ec028243212b08dfdf370e040f5fc5e41d1ff` | [原文](https://www.sec.gov/Archives/edgar/data/77476/000007747625000007/pep-20241228.htm) |
| ashare-600887-2024 | A_SHARE | 2024 | 食品饮料 | holdout | `a82a81e52f52da3cd1b7f38ded08625dc18e3d4522b15d3ef76bf921e54c1f43` | [原文](https://static.cninfo.com.cn/finalpage/2025-04-30/1223421123.PDF) |
| ashare-601088-2024 | A_SHARE | 2024 | 能源 | holdout | `4b3a8db26ae2fb07083966fadea0f92535cfbe6d0791c3318c6511113b138e8f` | [原文](https://static.cninfo.com.cn/finalpage/2025-03-22/1222870380.PDF) |

### 冻结边界

- 选样文件 SHA256：`9123c9c7f9507ddf069b27e3f0a4e276b9144300d3058d772211dd0b52ff783d`。
- 原文成员文件 SHA256：`b3c3057193792a1223a54a47b42b5f565250d17f2dccda252117fe57fdce2a35`。
- 成员选择时间：`2026-10-03T04:54:50.726886+00:00`；原文冻结时间：`2026-10-03T04:57:06.049484+00:00`。
- 准备时生产代码 SHA256：`f47fb427be3355c213455eafba2df621c537bf981956d35edec7413f5e4a0cd4`；后续规则调整不修改这份成员冻结历史。
- 巨潮查询选中正式 A股全文 1222870380；搜索引擎另有 1222870373 财务附件，不将两个文件重复算作独立原报告。伊利浏览器获取超时，实际下载与本地 PDF 完整性、主体年度核对成功，原失败未视为业务评分。
- 原始准备脚本的字节摘要保留在 roster；后续新增误用检查和格式修正的脚本另由实际复验输出绑定，未改写原下载时间和原文摘要。
- 格式初验发现长行及 regex 标注问题；mypy 初验发现 JSON 返回 Any 的标注问题。均修复，失败输出保留。实际成员误用防线 10 条通过；最终 Ruff/格式/mypy 通过，完整单元测试由提交钩子运行并另附原始输出。
- 没有运行新保留集的生产解析/摄取/评测，没有生成金标准数值或人工审批；后续先独立补标签与官方参考，再确认完整 manifest，记录首次生产消费。
- 原报告位于忽略的 backend/var，Git 保存来源、hash、选样和核对资产；新机器需按官方 URL 下载并逐字验 hash。

```powershell
backend/var/p1-full/Scripts/python.exe scripts/p2_prepare_core_data.py --check-roster backend/tests/fixtures/p2/p2-core-roster-v1.json
# 重新下载只创建新目录，不覆盖现有原文，也不修改已有冻结清单
backend/var/p1-full/Scripts/python.exe scripts/p2_prepare_core_data.py --selection backend/tests/fixtures/p2/p2-core-selection-v1.json --out-dir backend/var/p2-data/core-originals-rerun
```
