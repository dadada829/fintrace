# 2026-09-30 重构后 P1 代码验收与关闭

本轮验收已有摄取代码，允许修复发现的问题。P1 整体关闭仍须满足 ROADMAP 的全部退出标准；未实现的产品入口和未冻结的人工真值不能由单测替代。

**最终结论：现有 P1 代码验收通过，F-P1-01～04 已修复关闭；Phase 1 整体未关闭。**
代码与回归用例尚未提交，基于 `8ca3257` 的工作树候选验收。完整质量门、真实来源探针和数据库端到端回读使用同一代码指纹；收尾复核没有源代码或依赖变化。

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-09-30 | `8ca3257`，初始工作树干净 | P0 冻结环境 B-v2；现有 P1 代码审查与同源质量门 | 验收进行中，真实输出按运行追加 |
| 2026-09-30 13:39:06 +08:00 | `8ca3257` + 验收探针 | 基线：P1 定向单元测试 | 未通过（退出码 1），保留原始输出 |
| 2026-09-30 13:40:53 +08:00 | `8ca3257` + 验收探针 | 基线：P1 定向单元测试（沙箱临时目录拒绝后重跑） | 通过（退出码 0） |
| 2026-09-30 13:42:46 +08:00 | `8ca3257` + 未提交修复/回归 | 审查探针：真实 HTML rowspan 与 PDF 跨页来源 | 未通过（退出码 1），保留原始输出 |
| 2026-09-30 13:45:22 +08:00 | `8ca3257` + 未提交修复/回归 | 修复前：来源保真回归应失败 | 未通过（退出码 1），保留原始输出 |
| 2026-09-30 13:47:14 +08:00 | `8ca3257` + 未提交修复/回归 | 修复后：来源保真回归 | 未通过（退出码 1），保留原始输出 |
| 2026-09-30 13:47:16 +08:00 | `8ca3257` + 未提交修复/回归 | 修复后：真实 HTML 与 PDF 来源契约复测 | 未通过（退出码 1），保留原始输出 |
| 2026-09-30 13:49:46 +08:00 | `8ca3257` + 未提交修复/回归 | 修复后：补齐隐藏尾列来源保真回归 | 未通过（退出码 1），保留原始输出 |
| 2026-09-30 13:49:47 +08:00 | `8ca3257` + 未提交修复/回归 | 修复后：10 份真实 HTML 和平安银行 PDF 来源契约最终复测 | 通过（退出码 0） |
| 2026-09-30 13:51:27 +08:00 | `8ca3257` + 未提交修复/回归 | 修复后：来源保真回归最终复跑 | 通过（退出码 0） |
| 2026-09-30 13:52:57 +08:00 | `8ca3257` + 未提交修复/回归 | 修复前：兼容形态续表行来源映射回归 | 未通过（退出码 1），保留原始输出 |
| 2026-09-30 13:54:08 +08:00 | `8ca3257` + 未提交修复/回归 | 最终回归：所有来源修复 | 通过（退出码 0） |
| 2026-09-30 13:54:10 +08:00 | `8ca3257` + 未提交修复/回归 | 泛化复测：未用于本轮修复的 8 份历史扩展 HTML | 通过（退出码 0） |
| 2026-09-30 13:55:24 +08:00 | `8ca3257` + 未提交修复/回归 | 最终候选：完整质量门（锁、静态、单元、强制真库与分支覆盖率） | 未通过（退出码 2），保留原始输出 |
| 2026-09-30 13:57:26 +08:00 | `8ca3257` + 未提交修复/回归 | 最终候选：缓存和临时目录同盘后的完整质量门 | 未通过（退出码 1），保留原始输出 |
| 2026-09-30 13:57:52 +08:00 | `8ca3257` + 未提交修复/回归 | 最终候选：完整质量门重跑（修正回归测试长行） | 未通过（退出码 1），保留原始输出 |
| 2026-09-30 13:59:03 +08:00 | `8ca3257` + 未提交修复/回归 | 最终候选：Python、冻结依赖与源代码指纹 | 通过（退出码 0） |
| 2026-09-30 13:58:18 +08:00 | `8ca3257` + 未提交修复/回归 | 最终候选：按 backend 配置格式化后的完整质量门 | 未通过（退出码 1），保留原始输出 |
| 2026-09-30 14:12:27 +08:00 | `8ca3257` + 未提交修复/回归 | 最终候选：网络沙箱 WinError 10013 后在沙箱外重跑完整质量门 | 未通过（退出码 1），保留原始输出 |
| 2026-09-30 14:16:18 +08:00 | `8ca3257` + 未提交修复/回归 | 最终候选：基线来源契约复核 | 通过（退出码 0） |
| 2026-09-30 14:16:27 +08:00 | `8ca3257` + 未提交修复/回归 | 最终候选：扩展来源契约复核 | 通过（退出码 0） |
| 2026-09-30 14:15:26 +08:00 | `8ca3257` + 未提交修复/回归 | 最终候选：使用用户所有的同盘临时目录与全新 pytest 目录重跑完整门 | 通过（退出码 0） |
| 2026-09-30 14:25:14 +08:00 | `8ca3257` + 未提交修复/回归 | 最终候选：10 份 SEC HTML 摄取与事实来源回归（全程回滚） | 通过（退出码 0） |
| 2026-09-30 14:30:53 +08:00 | `8ca3257` + 未提交修复/回归 | 最终候选：3 份完整 A 股 PDF 全量源格回读（全程回滚） | 通过（退出码 0） |
| 2026-09-30 14:35:53 +08:00 | `8ca3257` + 未提交修复/回归 | 收尾：最终候选 Python、依赖与源代码指纹复核 | 通过（退出码 0） |
| 2026-09-30 14:44:25 +08:00 | `8ca3257` + 未提交修复/回归 | 收尾：工作树差异空白检查 | 通过（退出码 0） |
| 2026-09-30 14:45:51 +08:00 | `8ca3257` + 未提交修复/回归 | 收尾：验收记录本地链接与运行表核对 | 通过（退出码 0） |

## 范围与关闭依据

覆盖 `app/ingest`、`app/chunking`、`app/embed`、L1/L2 模型和摄取入口脚本；事实语义只检查摄取来源契约，不扩大到 P2 整体验收。依据 [ROADMAP P1](../../ROADMAP.md)、[ADR-0027](../adr/0027-stage-acceptance-evidence-contract.md) 与既有审查记录。

当前整体退出标准缺项：统一 `p1-core-v1`、按文档冻结 holdout、健康/碎裂 PDF 人工真值、HTTP 摄取/OCR/进度 SSE 及固定环境性能基线。本轮必须逐项如实判定。

## 最终候选验收结果

下表只取最终候选的实际输出，前面的失败轮次仍完整保留在后文，不作为通过证据。

| 检查 | 真实结果 | 证据节 |
|---|---|---|
| 完整质量门 | 退出码 0；离线锁检查、Ruff、205 文件格式检查、153 文件 mypy 通过 | “使用用户所有的同盘临时目录与全新 pytest 目录重跑完整门” |
| 单元测试 | 873 passed，70 integration deselected，1 条既有 Starlette/httpx 弃用告警；122.35 秒 | 同上；无 skipped |
| 强制真库集成 | 70 passed，873 unit deselected；137.60 秒 | 同上；真实 PostgreSQL/pgvector，缺服务不能以 SKIP 通过 |
| 合并覆盖率（含分支统计） | 91%；5860 statements、408 miss、1852 branches、209 partial | 同上；`--cov-append` 后的最终 TOTAL，表示 coverage.py 合并统计值 |
| 定向来源回归 | 11 单元回归通过；2 个新增真库用例已包含在完整门的 70 个集成测试中 | “最终回归：所有来源修复”及完整门 |
| 固定 10 份 HTML + 平安银行 PDF 指定页 | `source_contract_failures=0` | “最终候选：基线来源契约复核” |
| 未用于本轮修复的 8 份历史扩展 HTML | `source_contract_failures=0` | “最终候选：扩展来源契约复核”；不声称冻结未见 holdout |
| 10 份 SEC HTML 摄取与事实来源 | 退出码 0；8/8 精确值、期间、源格/chunk 查询通过；事务回滚后持久化行数一致 | “10 份 SEC HTML 摄取与事实来源回归（全程回滚）” |
| 3 份完整 A 股 PDF 回读 | 退出码 0；967 张逻辑表，159018/159018 格回读；矩阵/来源元数据差异 0；162 条源格金标准、160/160 唯一事实身份查询通过；回滚前后所有计数一致 | “3 份完整 A 股 PDF 全量源格回读（全程回滚）” |

PDF 本轮实际结果为 967 张表、159018 格，不沿用历史 968/158948。全格回读证明解析结果到存储的保真，不能替代 PDF 人工结构真值。162 条独立来源值使用既有缓存；两条序列化参考值有非零差额，最大绝对差 0.00003 CNY，脚本按来源披露精度判断 match，PDF 源格与数据库格值仍要求精确一致。没有重新抓取外部来源，也未据此宣布 P2 整体通过。

SEC 端到端脚本命中既有 hash 的文档会复用旧解析结果，本轮实际新增摄取 4 份；10 份事实来源回归通过不等于 10 份都已重建。当前候选的全量 HTML 解析由独立来源探针覆盖，HTML/PDF 新增存储与幂等重放由新增真库回归覆盖。

embedding 客户端协议和真实 pgvector 行为由完整门验证；本轮没有向外部 embedding 供应商发起付费健康请求，不把协议测试作为供应商当前可用性的证明。

| 候选环境 | 最终指纹 |
|---|---|
| Python / 虚拟环境 | 3.11.16；`backend/var/p0-clean-b-v2`；不继承系统 site-packages |
| 冻结依赖锁 SHA256 | `660619498d1134a85ec6df9037174f724b8f64bbc7b1f734ec77c3b0e156bd81` |
| 源代码、测试、夹具及脚本 SHA256 | `06eeebe96a18dd06ff7fb70d62d3774e6fb5df4ee357047e53315bfb54318f82` |
| 环境包清单 SHA256 | `827a2ad50846b7c30a9fd1ba3d7d26616a13987db96b7c5264993962b4ac2612` |

## 发现与修复

| 编号 | 位置 | 复现、影响与建议 | 修复结论与回归 |
|---|---|---|---|
| F-P1-01 | [html_tables.py:149](../../backend/app/ingest/html_tables.py#L149) | 行尾没有下一个 td 时未消费 rowspan；真实十份 HTML 共 144 处继承不一致，后续行还会多出列。JPM 的隐藏排版列造成非连续尾部继承；需按列位消费，不能左移 | 已关闭：行尾和隐藏空列继承、原始文本保真及 padded 标记已修复。真实 JPM 原表片段入夹具；全语料探针失败数降至 0；回归见 `test_p1_source_regressions.py:28/39/50` |
| F-P1-02 | [continuations.py:184](../../backend/app/ingest/continuations.py#L184) | 平安银行完整 PDF 的 126～128 页探针：127 页 block 指向已合并删除的 ordinal=1；需指向存活逻辑表，原表坐标另保留 | 已关闭：result/page 两处 block 映射已修复，保留页码、bbox、顺序及 row_origins 中的原表身份；回归见 `test_p1_source_regressions.py:65` 及新增 PDF 真库用例 |
| F-P1-03 | [normalize.py:201](../../backend/app/ingest/normalize.py#L201)、[tables.py:68](../../backend/app/chunking/tables.py#L68) | Decimal 一元负号/normalize 会按上下文精度舍入；数据库 numeric(30,8) 可表达的源值可能被改变。精度边界用例修复前为红 | 已关闭：改为 copy_negate 和无运算的字符串格式化；正负高精度值及既有 golden 格式通过；模板措辞不变；回归见 `test_p1_source_regressions.py:115/127` |
| F-P1-04 | [continuations.py:82](../../backend/app/ingest/continuations.py#L82) | 兼容 TableData 缺 row_pages/row_bboxes 时只追加续行映射，逻辑行与来源错位；两种构造形态均有失败输出 | 已关闭：合并前补齐左表原有行映射，再追加续页；全部逻辑行的页码与 bbox 数量对齐；回归见 `test_p1_source_regressions.py:65` 的参数化用例 |

同步纠正 html_tables/store 模块中“嵌套宿主行被丢弃”“blocks 未实现”“续表尚未合并”等过时注释。

修复过程曾将 JPM 的真实 rowspan 高度/宽度断言写错；按原始 HTML 修正为 `(2, 3)`，保留此前失败输出。完整门首次受 uv 的跨盘临时文件影响，随后使用工作区同盘缓存/临时目录；长行与格式失败也保留，均不算通过。

后续完整门还遇到沙箱网络 `WinError 10013`、Git 所有者检查导致安全测试 skip，以及沿用另一账号创建的 pytest 临时目录导致拒绝访问。最终在用户账号下使用其所有的同盘临时目录/缓存和全新 pytest 目录，完整门退出码为 0、测试无 skip；没有修改全局 Git 信任配置或放宽质量门。

本次只修复并验证代码，没有批量改写开发库既有业务数据。`file_hash` 去重仍会命中已摄取文档；历史解析结果和受影响切片不会自动升级，后续重建应连同对应向量一起处理。

## 退出标准逐项判定

| ROADMAP P1 门 | 本轮判定 | 关闭边界 |
|---|---|---|
| 评测集可复现 | 整体未通过 | 本轮保留固定样本路径、逐文件 hash 和来源回归夹具；尚无带完整预期标注、文档级 holdout 的 `p1-core-v1` |
| 结构化主路径 | 代码来源契约通过；业务定位门未验收 | 不把自动分类数量当人工预期分母，不重用历史 100/102 作为当前候选结果 |
| 表头可用性 | 整体未通过 | 本轮检查 rowspan 保真；分类/C 类表头门仍需在冻结 manifest 上统一复跑 |
| 落库与来源 | 当前样本的代码契约通过 | 70 个真库集成无 SKIP；真实 HTML/PDF 新增回归覆盖逻辑表、原始行来源与同文件重放；3 份完整 PDF 全格回读通过。全面业务准确性仍依赖冻结 manifest 与人工真值 |
| PDF 质量闸门 | 整体未通过 | 20 张健康与 20 张碎裂人工真值尚未冻结；低质量标记比例不能替代误拒率/召回率 |
| 产品入口 | 未交付 | HTTP 摄取、扫描件 OCR、任务中断恢复及进度 SSE 重放仍缺；现有计划虽推迟 P4 实现，仍是 P1 整体关闭硬门 |
| 性能基线 | 未冻结 | 本轮没有固定环境连续三次性能测量；不拼接历史耗时 |

扩展目录名为 `holdout` 的八份旧文档已经用于历史 P2 评测；本轮仅把它们用于修复后的泛化复测，不宣称它们是新验收契约中从未参与调参的 holdout。

整体缺项和历史数据重建见 [TODO](../../TODO.md#p1整体退出标准尚未关闭)，当前状态已同步到 [ROADMAP](../../ROADMAP.md)。本轮没有 commit 或 push。

## 复跑方法

从仓库根目录运行下列 PowerShell 命令。数据库配置读取 `backend/.env`，先确认真实 PostgreSQL/pgvector 与 Redis 可用；样本路径必须齐备，不能把缺样本或不可连接当作通过。

完整门以下命令为本轮实际成功配置。临时目录和缓存必须由执行账号所有并位于同一磁盘；切换账号时使用该账号的新目录，避免复用沙箱账号创建的 pytest 目录。覆盖率文件放在工作区，项目脚本先清空再合并本轮结果。

```powershell
$env:UV_PROJECT_ENVIRONMENT = "$PWD/backend/var/p0-clean-b-v2"
$env:COVERAGE_FILE = "$PWD/backend/var/p1-acceptance-user.coverage"
$env:TEMP = "$PWD/backend/var/p0-temp"
$env:TMP = $env:TEMP
$env:UV_CACHE_DIR = "$PWD/backend/var/p0-cache"
$env:PYTEST_ADDOPTS = '--basetemp=var/p1-pytest-user -o cache_dir=var/p1-pytest-user-cache'
& backend\var\p0-clean-b-v2\Scripts\python.exe scripts\record_check.py --report docs\reviews\2026-09-30-p1-code-acceptance.md --label '完整质量门复跑' -- backend\var\p0-clean-b-v2\Scripts\python.exe scripts\dev.py check
if ($LASTEXITCODE -ne 0) { throw '完整质量门失败，保留输出并检查原因' }
```

来源探针与端到端回读按以下顺序运行；两个端到端脚本均在事务内回滚，不能并发运行以免互相等待数据库锁。每条命令独立检查退出码，后一条成功不能覆盖前一条失败。

```powershell
& backend\var\p0-clean-b-v2\Scripts\python.exe scripts\record_check.py --report docs\reviews\2026-09-30-p1-code-acceptance.md --label '固定样本来源复跑' -- backend\var\p0-clean-b-v2\Scripts\python.exe scripts\p1_source_contract_probe.py
if ($LASTEXITCODE -ne 0) { throw '固定样本来源探针失败' }
& backend\var\p0-clean-b-v2\Scripts\python.exe scripts\record_check.py --report docs\reviews\2026-09-30-p1-code-acceptance.md --label '历史扩展样本来源复跑' -- backend\var\p0-clean-b-v2\Scripts\python.exe scripts\p1_source_contract_probe.py --generalization
if ($LASTEXITCODE -ne 0) { throw '历史扩展来源探针失败' }
& backend\var\p0-clean-b-v2\Scripts\python.exe scripts\record_check.py --report docs\reviews\2026-09-30-p1-code-acceptance.md --label 'SEC 摄取与事实来源复跑' -- backend\var\p0-clean-b-v2\Scripts\python.exe scripts\p2_facts_e2e.py
if ($LASTEXITCODE -ne 0) { throw 'SEC 端到端回归失败' }
& backend\var\p0-clean-b-v2\Scripts\python.exe scripts\record_check.py --report docs\reviews\2026-09-30-p1-code-acceptance.md --label 'A 股完整 PDF 回读复跑' -- backend\var\p0-clean-b-v2\Scripts\python.exe scripts\p2_a_share_pdf_e2e.py
if ($LASTEXITCODE -ne 0) { throw '完整 PDF 端到端回归失败' }
```

## 原始命令与输出

以下内容由 `scripts/record_check.py` 追加；失败不会删除或改写为通过。

## 基线：P1 定向单元测试

- 开始时间（UTC）：`2026-09-30T05:39:06+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' -m pytest -q tests/test_ingest_parser.py tests/test_ingest_html_tables.py tests/test_ingest_html_pass.py tests/test_ingest_pdf_tables.py tests/test_ingest_pdf_context.py tests/test_ingest_header.py tests/test_ingest_layout.py tests/test_ingest_normalize.py tests/test_ingest_quality.py tests/test_ingest_store.py tests/test_ingest_unit_inherit.py tests/test_chunking_tables.py tests/test_chunking_text.py tests/test_embedding_client.py tests/test_run_ingest_verify.py`
- 退出码：`1`

```text
........................................................................ [ 26%]
........................................................................ [ 52%]
........................................................................ [ 78%]
...........................................................E             [100%]
=================================== ERRORS ====================================
_ ERROR at setup of TestBatchMeterRecord.test_append_writes_one_line_per_batch _

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_append_writes_one_line_per_batch>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^
E               PermissionError: [WinError 5] 拒绝访问。: 'C:\\Users\\wyh30\\AppData\\Local\\Temp\\pytest-of-wyh30'

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: PermissionError
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

var\p0-clean-b-v2\Lib\site-packages\_pytest\cacheprovider.py:469
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\_pytest\cacheprovider.py:469: PytestCacheWarning: could not create cache path C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.pytest_cache\v\cache\nodeids: [WinError 5] 拒绝访问。: 'C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\.pytest_cache\\v\\cache'
    config.cache.set("cache/nodeids", sorted(self.cached_nodeids))

var\p0-clean-b-v2\Lib\site-packages\_pytest\cacheprovider.py:423
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\_pytest\cacheprovider.py:423: PytestCacheWarning: could not create cache path C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.pytest_cache\v\cache\lastfailed: [WinError 5] 拒绝访问。: 'C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\.pytest_cache\\v\\cache'
    config.cache.set("cache/lastfailed", self.lastfailed)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
ERROR tests/test_run_ingest_verify.py::TestBatchMeterRecord::test_append_writes_one_line_per_batch

```

## 基线：P1 定向单元测试（沙箱临时目录拒绝后重跑）

- 开始时间（UTC）：`2026-09-30T05:40:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' -m pytest tests/test_ingest_parser.py tests/test_ingest_html_tables.py tests/test_ingest_html_pass.py tests/test_ingest_pdf_tables.py tests/test_ingest_pdf_context.py tests/test_ingest_header.py tests/test_ingest_layout.py tests/test_ingest_normalize.py tests/test_ingest_quality.py tests/test_ingest_store.py tests/test_ingest_unit_inherit.py tests/test_chunking_tables.py tests/test_chunking_text.py tests/test_embedding_client.py tests/test_run_ingest_verify.py`
- 退出码：`0`

```text
........................................................................ [ 26%]
........................................................................ [ 52%]
........................................................................ [ 78%]
............................................................             [100%]
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
276 passed, 1 warning in 0.73s

```

## 审查探针：真实 HTML rowspan 与 PDF 跨页来源

- 开始时间（UTC）：`2026-09-30T05:42:46+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\p1_source_contract_probe.py'`
- 退出码：`1`

```text
{"sample": "aapl-10k.htm", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "tables": 62, "rowspan_failures": 10, "examples": [{"table": 61, "anchor": [3, 12], "target_row": 4, "expected": "October 31, 2025", "actual": ""}, {"table": 61, "anchor": [6, 12], "target_row": 7, "expected": "October 31, 2025", "actual": ""}, {"table": 61, "anchor": [9, 12], "target_row": 10, "expected": "October 31, 2025", "actual": ""}]}
{"sample": "baba-20f.htm", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "tables": 84, "rowspan_failures": 0, "examples": []}
{"sample": "jpm-10k.htm", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "tables": 679, "rowspan_failures": 90, "examples": [{"table": 194, "anchor": [1, 6], "target_row": 2, "expected": "Regulatory Minimum ratios(a)", "actual": ""}, {"table": 243, "anchor": [3, 18], "target_row": 4, "expected": "30 days or more past due and accruing loans", "actual": ""}, {"table": 243, "anchor": [3, 21], "target_row": 4, "expected": "Net charge-offs/ (recoveries)", "actual": ""}]}
{"sample": "msft-10k.htm", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "tables": 83, "rowspan_failures": 13, "examples": [{"table": 34, "anchor": [1, 22], "target_row": 3, "expected": "Total Unrealized Losses", "actual": ""}, {"table": 34, "anchor": [1, 22], "target_row": 4, "expected": "Total Unrealized Losses", "actual": ""}, {"table": 84, "anchor": [4, 2], "target_row": 5, "expected": "Chairman and Chief Executive Officer(Principal Executive Officer)", "actual": ""}]}
{"sample": "tsla-10k.htm", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "tables": 86, "rowspan_failures": 17, "examples": [{"table": 25, "anchor": [1, 54], "target_row": 2, "expected": "TotalEquity", "actual": ""}, {"table": 47, "anchor": [1, 33], "target_row": 2, "expected": "Contractual Maturity Date", "actual": ""}, {"table": 48, "anchor": [1, 33], "target_row": 2, "expected": "Contractual Maturity Date", "actual": ""}]}
{"sample": "amzn-10k.htm", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "tables": 92, "rowspan_failures": 0, "examples": []}
{"sample": "gs-10k.htm", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "tables": 493, "rowspan_failures": 0, "examples": []}
{"sample": "jd-20f.htm", "sha256": "e022ef99fa9972c7404adc1815c7e1ea404b1f7dfb31ce7211a8f36925f779f8", "tables": 102, "rowspan_failures": 13, "examples": [{"table": 450, "anchor": [1, 18], "target_row": 2, "expected": "Additional paid-in capital", "actual": ""}, {"table": 450, "anchor": [1, 22], "target_row": 2, "expected": "Statutory reserves", "actual": ""}, {"table": 450, "anchor": [1, 26], "target_row": 2, "expected": "Accumulated other comprehensive income/(loss)", "actual": ""}]}
{"sample": "ko-10k.htm", "sha256": "29b0f3cb705b3b8df6b774669f6acb948e81d0162ee16d8ae616ca467e54d13e", "tables": 117, "rowspan_failures": 1, "examples": [{"table": 35, "anchor": [1, 12], "target_row": 2, "expected": "Estimated Fair Value", "actual": ""}]}
{"sample": "nvda-10k.htm", "sha256": "467f9ed57e599a1ef9d3bc5aecc5693fb8592457e30c92c9c85f09148cb49b38", "tables": 64, "rowspan_failures": 0, "examples": []}
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"sample": "000001-annual.pdf", "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "selected_pages": [126, 127, 128], "tables": 2, "unresolved_table_blocks": [{"page": 127, "ordinal": 1}], "invalid_row_mappings": [], "merge_warnings": ["跨页续表合并：表1 → 表0，页[127]"]}
source_contract_failures=145

```

## 修复前：来源保真回归应失败

- 开始时间（UTC）：`2026-09-30T05:45:22+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' -m pytest -p no:cacheprovider tests/test_p1_source_regressions.py`
- 退出码：`1`

```text
FFFFF....                                                                [100%]
================================== FAILURES ===================================
_________ test_real_jpm_trailing_rowspan_survives_every_inherited_row _________

    def test_real_jpm_trailing_rowspan_survives_every_inherited_row() -> None:
        fixture = json.loads((Path(__file__).parent / 'fixtures/p1/jpm-rowspan-tail.json').read_text(encoding='utf-8'))
        table = extract_tables(fixture['html'])[0]
        assert table.grid[1][6] == 'Regulatory Minimum ratios(a)'
>       assert table.grid[2][6] == 'Regulatory Minimum ratios(a)'
E       AssertionError: assert '' == 'Regulatory Minimum ratios(a)'
E         
E         - Regulatory Minimum ratios(a)

tests\test_p1_source_regressions.py:25: AssertionError
_____________ test_new_rowspan_is_not_consumed_on_its_anchor_row ______________

    def test_new_rowspan_is_not_consumed_on_its_anchor_row() -> None:
        table = extract_tables('<table><tr><td>A</td><td rowspan="3"> X&#160;Y </td></tr><tr><td>B</td></tr><tr><td>C</td></tr><tr><td>D</td><td>4</td></tr></table>')[0]
>       assert table.grid == [['A', 'X Y'], ['B', 'X Y'], ['C', 'X Y'], ['D', '4']]
E       AssertionError: assert [['A', 'X Y',..., 'X Y', '4']] == [['A', 'X Y']...], ['D', '4']]
E         
E         At index 0 diff: ['A', 'X Y', ''] != ['A', 'X Y']
E         Use -v to get more diff

tests\test_p1_source_regressions.py:31: AssertionError
_______________ test_merged_pdf_block_resolves_to_logical_table _______________

    def test_merged_pdf_block_resolves_to_logical_table() -> None:
        # 与真实平安银行 126/127 页同构：页尾利润表与无标题续页。
        left = TableData(grid=[['项目', '2024', '2023'], ['营业收入', '100', '90']],
            ordinal=10, page_no=126, pages=[126], header_rows=1,
            statement_kind=StatementKind.INCOME_STATEMENT, extractor=Extractor.PDF_TEXT,
            period_labels={1: '2024年度', 2: '2023年度'}, numeric_column_edges={1: 200, 2: 300},
            row_pages=[[126], [126]], table_bbox=BBox(20, 500, 540, 800))
        right = TableData(grid=[['营业成本', '60', '55']], ordinal=11, page_no=127, pages=[127],
            extractor=Extractor.PDF_TEXT, row_pages=[[127]],
            numeric_column_edges={1: 200, 2: 300}, table_bbox=BBox(20, 100, 540, 300))
        blocks = [BlockData(BlockKind.TABLE, 0, page_no=126, source_table_ordinal=10),
                  BlockData(BlockKind.TABLE, 1, page_no=127, source_table_ordinal=11)]
        result = ParseResult(source_kind=SourceKind.NATIVE_PDF, blocks=blocks,
            pages=[PageData(126, height=842, tables=[left], blocks=blocks[:1]),
                   PageData(127, height=842, tables=[right], blocks=blocks[1:])])
        merge_continuations(result)
        assert len(result.tables) == 1
>       assert [block.source_table_ordinal for block in result.blocks] == [10, 10]
E       assert [10, 11] == [10, 10]
E         
E         At index 1 diff: 11 != 10
E         Use -v to get more diff

tests\test_p1_source_regressions.py:54: AssertionError
_ test_decimal_parsing_and_chunk_formatting_do_not_round_source[1234567890123456789012.12345678] _

text = '1234567890123456789012.12345678'

    @pytest.mark.parametrize('text', ['1234567890123456789012.12345678', '(1234567890123456789012.12345678)'])
    def test_decimal_parsing_and_chunk_formatting_do_not_round_source(text: str) -> None:
        expected = Decimal('-1234567890123456789012.12345678' if text.startswith('(') else text)
        with localcontext() as context:
            context.prec = 12
            value = parse_number(text)
            assert value == expected
>           assert _fmt(value) == str(expected)
E           AssertionError: assert '1234567890120000000000' == '123456789012...9012.12345678'
E             
E             - 1234567890123456789012.12345678
E             + 1234567890120000000000

tests\test_p1_source_regressions.py:67: AssertionError
_ test_decimal_parsing_and_chunk_formatting_do_not_round_source[(1234567890123456789012.12345678)] _

text = '(1234567890123456789012.12345678)'

    @pytest.mark.parametrize('text', ['1234567890123456789012.12345678', '(1234567890123456789012.12345678)'])
    def test_decimal_parsing_and_chunk_formatting_do_not_round_source(text: str) -> None:
        expected = Decimal('-1234567890123456789012.12345678' if text.startswith('(') else text)
        with localcontext() as context:
            context.prec = 12
            value = parse_number(text)
>           assert value == expected
E           AssertionError: assert Decimal('-1.23456789012E+21') == Decimal('-1234567890123456789012.12345678')

tests\test_p1_source_regressions.py:66: AssertionError
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_p1_source_regressions.py::test_real_jpm_trailing_rowspan_survives_every_inherited_row
FAILED tests/test_p1_source_regressions.py::test_new_rowspan_is_not_consumed_on_its_anchor_row
FAILED tests/test_p1_source_regressions.py::test_merged_pdf_block_resolves_to_logical_table
FAILED tests/test_p1_source_regressions.py::test_decimal_parsing_and_chunk_formatting_do_not_round_source[1234567890123456789012.12345678]
FAILED tests/test_p1_source_regressions.py::test_decimal_parsing_and_chunk_formatting_do_not_round_source[(1234567890123456789012.12345678)]
5 failed, 4 passed, 1 warning in 0.28s

```

## 修复后：来源保真回归

- 开始时间（UTC）：`2026-09-30T05:47:14+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' -m pytest -p no:cacheprovider tests/test_p1_source_regressions.py`
- 退出码：`1`

```text
F........                                                                [100%]
================================== FAILURES ===================================
_________ test_real_jpm_trailing_rowspan_survives_every_inherited_row _________

    def test_real_jpm_trailing_rowspan_survives_every_inherited_row() -> None:
        fixture = json.loads((Path(__file__).parent / 'fixtures/p1/jpm-rowspan-tail.json').read_text(encoding='utf-8'))
        table = extract_tables(fixture['html'])[0]
        assert table.grid[1][6] == 'Regulatory Minimum ratios(a)'
        assert table.grid[2][6] == 'Regulatory Minimum ratios(a)'
>       assert table.grid[3][6] == 'Regulatory Minimum ratios(a)'
E       AssertionError: assert '' == 'Regulatory Minimum ratios(a)'
E         
E         - Regulatory Minimum ratios(a)

tests\test_p1_source_regressions.py:26: AssertionError
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_p1_source_regressions.py::test_real_jpm_trailing_rowspan_survives_every_inherited_row
1 failed, 8 passed, 1 warning in 0.25s

```

## 修复后：真实 HTML 与 PDF 来源契约复测

- 开始时间（UTC）：`2026-09-30T05:47:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\p1_source_contract_probe.py'`
- 退出码：`1`

```text
{"sample": "aapl-10k.htm", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "tables": 62, "rowspan_failures": 0, "examples": []}
{"sample": "baba-20f.htm", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "tables": 84, "rowspan_failures": 0, "examples": []}
{"sample": "jpm-10k.htm", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "tables": 679, "rowspan_failures": 5, "examples": [{"table": 364, "anchor": [2, 36], "target_row": 3, "expected": "Fair value at Dec. 31, 2024", "actual": ""}, {"table": 364, "anchor": [2, 42], "target_row": 3, "expected": "Change in unrealized gains/(losses) related to financial instruments held at Dec. 31, 2024", "actual": ""}, {"table": 364, "anchor": [40, 33], "target_row": 41, "expected": "Transfers (out of) level 3", "actual": ""}]}
{"sample": "msft-10k.htm", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "tables": 83, "rowspan_failures": 0, "examples": []}
{"sample": "tsla-10k.htm", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "tables": 86, "rowspan_failures": 0, "examples": []}
{"sample": "amzn-10k.htm", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "tables": 92, "rowspan_failures": 0, "examples": []}
{"sample": "gs-10k.htm", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "tables": 493, "rowspan_failures": 0, "examples": []}
{"sample": "jd-20f.htm", "sha256": "e022ef99fa9972c7404adc1815c7e1ea404b1f7dfb31ce7211a8f36925f779f8", "tables": 102, "rowspan_failures": 0, "examples": []}
{"sample": "ko-10k.htm", "sha256": "29b0f3cb705b3b8df6b774669f6acb948e81d0162ee16d8ae616ca467e54d13e", "tables": 117, "rowspan_failures": 0, "examples": []}
{"sample": "nvda-10k.htm", "sha256": "467f9ed57e599a1ef9d3bc5aecc5693fb8592457e30c92c9c85f09148cb49b38", "tables": 64, "rowspan_failures": 0, "examples": []}
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"sample": "000001-annual.pdf", "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "selected_pages": [126, 127, 128], "tables": 2, "unresolved_table_blocks": [], "invalid_row_mappings": [], "merge_warnings": ["跨页续表合并：表1 → 表0，页[127]"]}
source_contract_failures=5

```

## 修复后：补齐隐藏尾列来源保真回归

- 开始时间（UTC）：`2026-09-30T05:49:46+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' -m pytest -p no:cacheprovider tests/test_p1_source_regressions.py`
- 退出码：`1`

```text
F.........                                                               [100%]
================================== FAILURES ===================================
_________ test_real_jpm_trailing_rowspan_survives_every_inherited_row _________

    def test_real_jpm_trailing_rowspan_survives_every_inherited_row() -> None:
        fixture = json.loads((Path(__file__).parent / 'fixtures/p1/jpm-rowspan-tail.json').read_text(encoding='utf-8'))
        table = extract_tables(fixture['html'])[0]
        assert table.grid[1][6] == 'Regulatory Minimum ratios(a)'
        assert table.grid[2][6] == 'Regulatory Minimum ratios(a)'
>       assert table.spans[(1, 6)] == (2, 1)
E       assert (2, 3) == (2, 1)
E         
E         At index 1 diff: 3 != 1
E         Use -v to get more diff

tests\test_p1_source_regressions.py:26: AssertionError
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_p1_source_regressions.py::test_real_jpm_trailing_rowspan_survives_every_inherited_row
1 failed, 9 passed, 1 warning in 0.28s

```

## 修复后：10 份真实 HTML 和平安银行 PDF 来源契约最终复测

- 开始时间（UTC）：`2026-09-30T05:49:47+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\p1_source_contract_probe.py'`
- 退出码：`0`

```text
{"sample": "aapl-10k.htm", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "tables": 62, "rowspan_failures": 0, "examples": []}
{"sample": "baba-20f.htm", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "tables": 84, "rowspan_failures": 0, "examples": []}
{"sample": "jpm-10k.htm", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "tables": 679, "rowspan_failures": 0, "examples": []}
{"sample": "msft-10k.htm", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "tables": 83, "rowspan_failures": 0, "examples": []}
{"sample": "tsla-10k.htm", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "tables": 86, "rowspan_failures": 0, "examples": []}
{"sample": "amzn-10k.htm", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "tables": 92, "rowspan_failures": 0, "examples": []}
{"sample": "gs-10k.htm", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "tables": 493, "rowspan_failures": 0, "examples": []}
{"sample": "jd-20f.htm", "sha256": "e022ef99fa9972c7404adc1815c7e1ea404b1f7dfb31ce7211a8f36925f779f8", "tables": 102, "rowspan_failures": 0, "examples": []}
{"sample": "ko-10k.htm", "sha256": "29b0f3cb705b3b8df6b774669f6acb948e81d0162ee16d8ae616ca467e54d13e", "tables": 117, "rowspan_failures": 0, "examples": []}
{"sample": "nvda-10k.htm", "sha256": "467f9ed57e599a1ef9d3bc5aecc5693fb8592457e30c92c9c85f09148cb49b38", "tables": 64, "rowspan_failures": 0, "examples": []}
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"sample": "000001-annual.pdf", "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "selected_pages": [126, 127, 128], "tables": 2, "unresolved_table_blocks": [], "invalid_row_mappings": [], "merge_warnings": ["跨页续表合并：表1 → 表0，页[127]"]}
source_contract_failures=0

```

## 修复后：来源保真回归最终复跑

- 开始时间（UTC）：`2026-09-30T05:51:27+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' -m pytest -p no:cacheprovider tests/test_p1_source_regressions.py`
- 退出码：`0`

```text
..........                                                               [100%]
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
10 passed, 1 warning in 0.09s

```

## 修复前：兼容形态续表行来源映射回归

- 开始时间（UTC）：`2026-09-30T05:52:57+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' -m pytest -p no:cacheprovider tests/test_p1_source_regressions.py -k merged_pdf`
- 退出码：`1`

```text
FF                                                                       [100%]
================================== FAILURES ===================================
____________ test_merged_pdf_block_resolves_to_logical_table[True] ____________

explicit_row_pages = True

    @pytest.mark.parametrize("explicit_row_pages", [True, False])
    def test_merged_pdf_block_resolves_to_logical_table(explicit_row_pages: bool) -> None:
        # 与真实平安银行 126/127 页同构：页尾利润表与无标题续页。
        left = TableData(
            grid=[["项目", "2024", "2023"], ["营业收入", "100", "90"]],
            ordinal=10,
            page_no=126,
            pages=[126],
            header_rows=1,
            statement_kind=StatementKind.INCOME_STATEMENT,
            extractor=Extractor.PDF_TEXT,
            period_labels={1: "2024年度", 2: "2023年度"},
            numeric_column_edges={1: 200, 2: 300},
            row_pages=[[126], [126]] if explicit_row_pages else [],
            table_bbox=BBox(20, 500, 540, 800),
        )
        right = TableData(
            grid=[["营业成本", "60", "55"]],
            ordinal=11,
            page_no=127,
            pages=[127],
            extractor=Extractor.PDF_TEXT,
            row_pages=[[127]],
            numeric_column_edges={1: 200, 2: 300},
            table_bbox=BBox(20, 100, 540, 300),
        )
        blocks = [
            BlockData(BlockKind.TABLE, 0, page_no=126, source_table_ordinal=10),
            BlockData(BlockKind.TABLE, 1, page_no=127, source_table_ordinal=11),
        ]
        result = ParseResult(
            source_kind=SourceKind.NATIVE_PDF,
            blocks=blocks,
            pages=[
                PageData(126, height=842, tables=[left], blocks=blocks[:1]),
                PageData(127, height=842, tables=[right], blocks=blocks[1:]),
            ],
        )
        merge_continuations(result)
        assert len(result.tables) == 1
        assert [block.source_table_ordinal for block in result.blocks] == [10, 10]
        assert result.pages[1].blocks[0].source_table_ordinal == 10
        assert result.tables[0].row_origins[-1]["table_ordinal"] == 11
        assert result.tables[0].row_pages[-1] == [127]
        assert result.tables[0].row_pages == [[126], [126], [127]]
>       assert len(result.tables[0].row_bboxes) == result.tables[0].n_rows
E       AssertionError: assert 1 == 3
E        +  where 1 = len([[None, None, None]])
E        +    where [[None, None, None]] = TableData(grid=[['项目', '2024', '2023'], ['营业收入', '100', '90'], ['营业成本', '60', '55']], spans={}, cell_bboxes={}, raw_ov...ce_authority='unknown', cell_unit_refs={}, cell_context_refs={}, cell_periods={}, cell_currencies={}, cell_concepts={}).row_bboxes
E        +  and   3 = TableData(grid=[['项目', '2024', '2023'], ['营业收入', '100', '90'], ['营业成本', '60', '55']], spans={}, cell_bboxes={}, raw_ov...ce_authority='unknown', cell_unit_refs={}, cell_context_refs={}, cell_periods={}, cell_currencies={}, cell_concepts={}).n_rows

tests\test_p1_source_regressions.py:109: AssertionError
___________ test_merged_pdf_block_resolves_to_logical_table[False] ____________

explicit_row_pages = False

    @pytest.mark.parametrize("explicit_row_pages", [True, False])
    def test_merged_pdf_block_resolves_to_logical_table(explicit_row_pages: bool) -> None:
        # 与真实平安银行 126/127 页同构：页尾利润表与无标题续页。
        left = TableData(
            grid=[["项目", "2024", "2023"], ["营业收入", "100", "90"]],
            ordinal=10,
            page_no=126,
            pages=[126],
            header_rows=1,
            statement_kind=StatementKind.INCOME_STATEMENT,
            extractor=Extractor.PDF_TEXT,
            period_labels={1: "2024年度", 2: "2023年度"},
            numeric_column_edges={1: 200, 2: 300},
            row_pages=[[126], [126]] if explicit_row_pages else [],
            table_bbox=BBox(20, 500, 540, 800),
        )
        right = TableData(
            grid=[["营业成本", "60", "55"]],
            ordinal=11,
            page_no=127,
            pages=[127],
            extractor=Extractor.PDF_TEXT,
            row_pages=[[127]],
            numeric_column_edges={1: 200, 2: 300},
            table_bbox=BBox(20, 100, 540, 300),
        )
        blocks = [
            BlockData(BlockKind.TABLE, 0, page_no=126, source_table_ordinal=10),
            BlockData(BlockKind.TABLE, 1, page_no=127, source_table_ordinal=11),
        ]
        result = ParseResult(
            source_kind=SourceKind.NATIVE_PDF,
            blocks=blocks,
            pages=[
                PageData(126, height=842, tables=[left], blocks=blocks[:1]),
                PageData(127, height=842, tables=[right], blocks=blocks[1:]),
            ],
        )
        merge_continuations(result)
        assert len(result.tables) == 1
        assert [block.source_table_ordinal for block in result.blocks] == [10, 10]
        assert result.pages[1].blocks[0].source_table_ordinal == 10
        assert result.tables[0].row_origins[-1]["table_ordinal"] == 11
        assert result.tables[0].row_pages[-1] == [127]
>       assert result.tables[0].row_pages == [[126], [126], [127]]
E       assert [[127]] == [[126], [126], [127]]
E         
E         At index 0 diff: [127] != [126]
E         Right contains 2 more items, first extra item: [126]
E         Use -v to get more diff

tests\test_p1_source_regressions.py:108: AssertionError
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_p1_source_regressions.py::test_merged_pdf_block_resolves_to_logical_table[True]
FAILED tests/test_p1_source_regressions.py::test_merged_pdf_block_resolves_to_logical_table[False]
2 failed, 9 deselected, 1 warning in 0.25s

```

## 最终回归：所有来源修复

- 开始时间（UTC）：`2026-09-30T05:54:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' -m pytest -p no:cacheprovider tests/test_p1_source_regressions.py`
- 退出码：`0`

```text
...........                                                              [100%]
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
11 passed, 1 warning in 0.09s

```

## 泛化复测：未用于本轮修复的 8 份历史扩展 HTML

- 开始时间（UTC）：`2026-09-30T05:54:10+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\p1_source_contract_probe.py' --generalization`
- 退出码：`0`

```text
{"sample": "aapl-2022-09-24.htm", "sha256": "f1b51322960d6239e36bd850f18ed7bc6191d08bd6305b727819949331a488a9", "tables": 63, "rowspan_failures": 0, "examples": []}
{"sample": "aapl-2023-09-30.htm", "sha256": "c7c6a2d84672d78ffa6557b3e3af6c6c0edc2ca97ca7bdace97b725d24aa7747", "tables": 66, "rowspan_failures": 0, "examples": []}
{"sample": "aapl-2024-09-28.htm", "sha256": "5576dfea21529b1d1db92aa23b9fa01dc85e35d82df91e229225e16c0e4a0634", "tables": 63, "rowspan_failures": 0, "examples": []}
{"sample": "msft-2023-06-30.htm", "sha256": "5e4c952b13bff5777e42168baaac319dfa004523052f459b6b13a4dcc959d186", "tables": 88, "rowspan_failures": 0, "examples": []}
{"sample": "msft-2024-06-30.htm", "sha256": "c1296771e7872be97c04f79db9156f497acbea9a8beca800b3b0dcabd74b5681", "tables": 90, "rowspan_failures": 0, "examples": []}
{"sample": "msft-2025-06-30.htm", "sha256": "2951b331db559184e07cb8772111bc88d8a4e2d2761a1d7954c9a04881480d36", "tables": 83, "rowspan_failures": 0, "examples": []}
{"sample": "jpm-2023-12-31.htm", "sha256": "9277b4e0b02e365ab5a8262207b3809ea6f3017b3d39c4f36dc6d313144600bb", "tables": 670, "rowspan_failures": 0, "examples": []}
{"sample": "jpm-2024-12-31.htm", "sha256": "fe02d700ffd4030451b738d6dfb4a14285dbbf8663c69905d5e039404df59635", "tables": 681, "rowspan_failures": 0, "examples": []}
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"sample": "000001-annual.pdf", "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "selected_pages": [126, 127, 128], "tables": 2, "unresolved_table_blocks": [], "invalid_row_mappings": [], "merge_warnings": ["跨页续表合并：表1 → 表0，页[127]"]}
source_contract_failures=0

```

## 最终候选：完整质量门（锁、静态、单元、强制真库与分支覆盖率）

- 开始时间（UTC）：`2026-09-30T05:55:24+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\dev.py' check`
- 退出码：`2`

```text
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\d7a7f8dc72281f14.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\d7a7f8dc72281f14.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\d7a7f8dc72281f14.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\d7a7f8dc72281f14.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\d7a7f8dc72281f14.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\d7a7f8dc72281f14.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\d7a7f8dc72281f14.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\d7a7f8dc72281f14.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\d7a7f8dc72281f14.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
WARN Retrying to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\d7a7f8dc72281f14.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)
error: Failed to query Python interpreter
  cause: Failed to persist temporary file to C:\Users\wyh30\AppData\Local\uv\cache\interpreter-v4\0de9bff94b993286\d7a7f8dc72281f14.msgpack: failed to persist temporary file: 系统无法将文件移到不同的磁盘驱动器。 (os error 17)

任务 lock-check 失败（exit=2），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\uv.exe lock --check --offline

```

## 最终候选：缓存和临时目录同盘后的完整质量门

- 开始时间（UTC）：`2026-09-30T05:57:26+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\dev.py' check`
- 退出码：`1`

```text
Resolved 92 packages in 1ms
E501 Line too long (103 > 100)
  --> tests\test_p1_source_regressions.py:58:101
   |
56 |     assert (
57 |         table.grid[3][42]
58 |         == "Change in unrealized gains/(losses) related to financial instruments held at Dec. 31, 2024"
   |                                                                                                     ^^^
59 |     )
60 |     assert table.grid[3][33:36] == ["", "", ""]
   |

Found 1 error.

任务 lint 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m ruff check app tests migrations ../scripts

```

## 最终候选：完整质量门重跑（修正回归测试长行）

- 开始时间（UTC）：`2026-09-30T05:57:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\dev.py' check`
- 退出码：`1`

```text
Resolved 92 packages in 1ms
All checks passed!
unformatted: File would be reformatted
  --> tests\test_p1_source_regressions.py:57:26
   |
56 |     assert (
   -         table.grid[3][42]
   -         == "Change in unrealized gains/(losses) related to financial instruments "
57 +         table.grid[3][42] == "Change in unrealized gains/(losses) related to financial instruments "
58 |         "held at Dec. 31, 2024"
   |

unformatted: File would be reformatted
  --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p1_source_contract_probe.py:90:47
   |
89 |         for block in result.blocks
   -         if block.block_type is BlockKind.TABLE
   -         and block.source_table_ordinal not in ordinals
90 +         if block.block_type is BlockKind.TABLE and block.source_table_ordinal not in ordinals
91 |     ]
   |

2 files would be reformatted, 203 files already formatted

任务 lint 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m ruff format --check app tests migrations ../scripts

```

## 最终候选：Python、冻结依赖与源代码指纹

- 开始时间（UTC）：`2026-09-30T05:59:03+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\p0_environment_probe.py'`
- 退出码：`0`

```text
python=3.11.16
environment=C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2
include_system_site_packages=false
lock_sha256=660619498d1134a85ec6df9037174f724b8f64bbc7b1f734ec77c3b0e156bd81
source_sha256=06eeebe96a18dd06ff7fb70d62d3774e6fb5df4ee357047e53315bfb54318f82
inventory_sha256=827a2ad50846b7c30a9fd1ba3d7d26616a13987db96b7c5264993962b4ac2612
packages=[["alembic","1.20.0"],["annotated-doc","0.0.5"],["annotated-types","0.8.0"],["anyio","4.15.1"],["ast_serialize","0.11.2"],["asyncpg","0.31.0"],["certifi","2026.7.22"],["cfgv","3.5.0"],["click","8.5.0"],["colorama","0.4.6"],["coverage","7.16.2"],["distlib","0.4.3"],["fastapi","0.142.1"],["filelock","4.0.7"],["fintrace-backend","0.1.0"],["greenlet","3.5.6"],["h11","0.16.0"],["httpcore","1.0.9"],["httptools","0.8.0"],["httpx","0.28.1"],["identify","2.6.20"],["idna","3.20"],["iniconfig","2.3.0"],["librt","0.16.0"],["mako","1.4.3"],["markupsafe","3.0.3"],["mypy","2.3.1"],["mypy_extensions","1.1.0"],["nodeenv","1.11.0"],["opentelemetry-api","1.45.0"],["packaging","26.3"],["pathspec","1.1.1"],["pgvector","0.5.0"],["platformdirs","4.12.2"],["pluggy","1.6.0"],["pre_commit","4.6.2"],["psycopg","3.3.6"],["psycopg-binary","3.3.6"],["pydantic","2.13.5"],["pydantic-settings","2.15.0"],["pydantic_core","2.46.5"],["pygments","2.21.0"],["pymupdf","1.28.2"],["pytest","9.1.1"],["pytest-asyncio","1.4.0"],["pytest-cov","7.1.0"],["python-discovery","1.6.1"],["python-dotenv","1.2.3"],["pyyaml","6.0.3"],["redis","8.1.0"],["ruff","0.16.9"],["sqlalchemy","2.0.54"],["starlette","1.7.0"],["types-pyyaml","6.0.12.20260906"],["typing-inspection","0.4.4"],["typing_extensions","4.16.0"],["tzdata","2026.4"],["uv","0.12.21"],["uvicorn","0.54.0"],["virtualenv","21.14.1"],["watchfiles","1.3.0"],["websockets","17.1"]]

```

## 最终候选：按 backend 配置格式化后的完整质量门

- 开始时间（UTC）：`2026-09-30T05:58:18+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\dev.py' check`
- 退出码：`1`

```text
Resolved 92 packages in 1ms
All checks passed!
205 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:122: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:174: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:217: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 153 source files
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 24%]
........................................................................ [ 32%]
........................................................................ [ 41%]
........................................................................ [ 49%]
........................................................................ [ 57%]
........................................................................ [ 65%]
........................................................................ [ 74%]
........................................................................ [ 82%]
.....................................................................sss [ 90%]
sssssssssss............................................................. [ 98%]
.........                                                                [100%]
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          47      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      4     38      5    93%   84, 123, 129, 132->131, 171
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114     13     40      5    88%   186-189, 232-244, 255-262, 355, 370, 372
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    112     48      0    17%   93, 101-123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           120     23     72     18    76%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 88->93, 102-112, 124, 126-129, 157, 159, 163, 167, 170
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\parser.py                  127      1     48      1    99%   262
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108     11     38      5    89%   46-52, 99, 169, 212, 221, 227, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   125, 270-384, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5860    665   1852    207    86%
859 passed, 14 skipped, 70 deselected, 1 warning in 111.47s (0:01:51)

集成测试：SKIP —— 192.168.100.128:5432 不可达（PermissionError: [WinError 10013] 以一种访问权限不允许的方式做了一个访问套接字的尝试。）
  （目标 192.168.100.128:5432/postgres；本轮**没有**验证向量通道的集成行为，这不是通过。库起来后重跑 `python scripts/dev.py integration`）

任务 cov 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0

```

## 最终候选：网络沙箱 WinError 10013 后在沙箱外重跑完整质量门

- 开始时间（UTC）：`2026-09-30T06:12:27+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\dev.py' check`
- 退出码：`1`

```text
Resolved 92 packages in 1ms
All checks passed!
205 files already formatted
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:122: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:174: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:217: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 153 source files
................EEEEEEEE........E..E.EEEEEEEEEEEEEEEEE.......EE....EE... [  8%]
...........................................................EEEEEEEEEEEEE [ 16%]
EEEE.................................................................... [ 24%]
........................................................................ [ 32%]
....................................................................EEEE [ 41%]
EEEEEEEEEEE...E......................................................... [ 49%]
........................................................................ [ 57%]
........................................................................ [ 65%]
................................EEEEEEEE.EEEEE.......................... [ 74%]
...EEEE..................EEEEEEE........................................ [ 82%]
................................EE.............E............E........... [ 90%]
.............................EEEEE..................EEE.EE.E....EEEEEEEE [ 98%]
EEEEEEEE.                                                                [100%]
=================================== ERRORS ====================================
____ ERROR at setup of TestLoader.test_missing_file_falls_back_to_defaults ____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_missing_file_falls_back_to_defaults>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_________ ERROR at setup of TestLoader.test_empty_file_uses_defaults __________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_empty_file_uses_defaults>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_______________ ERROR at setup of TestLoader.test_reads_values ________________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_reads_values>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____ ERROR at setup of TestLoader.test_invalid_yaml_syntax_reports_path ______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_invalid_yaml_syntax_reports_path>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____ ERROR at setup of TestLoader.test_wrong_type_reports_field_location _____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_wrong_type_reports_field_location>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_________ ERROR at setup of TestLoader.test_unknown_field_is_rejected _________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_unknown_field_is_rejected>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
___________ ERROR at setup of TestLoader.test_root_must_be_mapping ____________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_root_must_be_mapping>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
__ ERROR at setup of TestLoader.test_does_not_echo_sensitive_values_in_error __

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_does_not_echo_sensitive_values_in_error>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestOverridableWhitelist.test_overridable_keys_include_rerank_model_in_snapshot _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_overridable_keys_include_rerank_model_in_snapshot>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestOverridableWhitelist.test_overridable_keys_expands_structural_paths _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_overridable_keys_expands_structural_paths>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____________ ERROR at setup of TestConfigManager.test_dotted_get _____________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_dotted_get>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestConfigManager.test_env_overrides_file_for_log_settings _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_env_overrides_file_for_log_settings>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_______ ERROR at setup of TestConfigManager.test_apply_valid_overrides ________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_apply_valid_overrides>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
____ ERROR at setup of TestConfigManager.test_rejects_non_whitelisted_keys ____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rejects_non_whitelisted_keys>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestConfigManager.test_rejects_invalid_value_and_keeps_previous_config _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rejects_invalid_value_and_keeps_previous_config>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestConfigManager.test_mixed_valid_and_invalid_keeps_valid _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_mixed_valid_and_invalid_keeps_valid>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
____ ERROR at setup of TestConfigManager.test_effective_dict_hides_secrets ____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_effective_dict_hides_secrets>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestConfigManager.test_llm_api_key_never_appears_in_plain_dict _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_llm_api_key_never_appears_in_plain_dict>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestConfigManager.test_embedding_env_overrides_file_config _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_embedding_env_overrides_file_config>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestConfigManager.test_embedding_missing_key_is_reported_as_missing _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_embedding_missing_key_is_reported_as_missing>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestConfigManager.test_rerank_defaults_come_from_config_file _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rerank_defaults_come_from_config_file>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
__ ERROR at setup of TestConfigManager.test_rerank_env_overrides_file_config __

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rerank_env_overrides_file_config>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestConfigManager.test_rerank_key_falls_back_to_embedding_key _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rerank_key_falls_back_to_embedding_key>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestConfigManager.test_rerank_key_overrides_embedding_key_when_both_set _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rerank_key_overrides_embedding_key_when_both_set>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
__ ERROR at setup of TestConfigManager.test_refresh_without_db_reloads_file ___

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_refresh_without_db_reloads_file>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestConfigManager.test_refresh_keeps_last_known_good_overrides_when_db_unavailable _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_refresh_keeps_last_known_good_overrides_when_db_unavailable>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestConfigManager.test_refresh_clears_overrides_when_db_healthy_but_empty _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_refresh_clears_overrides_when_db_healthy_but_empty>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____ ERROR at setup of test_environment_override_is_anchored_to_backend ______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_environment_override_is_anchored_to_backend>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_selected_environment_never_falls_back_to_existing_default _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_selected_environment_never_falls_back_to_existing_default>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_real_uv_rejects_changed_declaration_or_missing_lock[dependency] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_real_uv_rejects_changed_declaration_or_missing_lock[dependency]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_real_uv_rejects_changed_declaration_or_missing_lock[missing_lock] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_real_uv_rejects_changed_declaration_or_missing_lock[missing_lock]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
________ ERROR at setup of test_success_envelope_wraps_pydantic_model _________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_success_envelope_wraps_pydantic_model>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
__________ ERROR at setup of test_success_envelope_wraps_plain_dict ___________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_success_envelope_wraps_plain_dict>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____________ ERROR at setup of test_none_return_still_enveloped ______________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_none_return_still_enveloped>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
__________ ERROR at setup of test_app_error_maps_to_code_and_status ___________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_app_error_maps_to_code_and_status>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____ ERROR at setup of test_unhandled_exception_is_500_and_leaks_nothing _____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_unhandled_exception_is_500_and_leaks_nothing>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
__________ ERROR at setup of test_404_returns_structured_error_code ___________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_404_returns_structured_error_code>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_______ ERROR at setup of test_404_and_405_use_unified_chinese_message ________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_404_and_405_use_unified_chinese_message>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
______ ERROR at setup of test_app_error_message_is_redacted_in_response _______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_app_error_message_is_redacted_in_response>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____ ERROR at setup of test_validation_error_envelope_and_no_input_echo ______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_validation_error_envelope_and_no_input_echo>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
___________ ERROR at setup of test_response_header_carries_trace_id ___________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_response_header_carries_trace_id>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
________ ERROR at setup of test_all_business_routes_use_envelope_route ________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_all_business_routes_use_envelope_route>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_explicit_response_model_is_wrapped_not_double_wrapped _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_explicit_response_model_is_wrapped_not_double_wrapped>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_________ ERROR at setup of test_uptime_is_reported_and_non_negative __________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_uptime_is_reported_and_non_negative>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_________ ERROR at setup of test_error_codes_endpoint_lists_registry __________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_error_codes_endpoint_lists_registry>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____ ERROR at setup of test_app_error_details_are_redacted_exactly_once ______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_app_error_details_are_redacted_exactly_once>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_validation_issues_are_capped_with_visible_truncation _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_validation_issues_are_capped_with_visible_truncation>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____ ERROR at setup of test_validation_issues_are_not_truncated_when_few _____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_validation_issues_are_not_truncated_when_few>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestHealthService.test_liveness_never_checks_dependencies _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_liveness_never_checks_dependencies>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestHealthService.test_readiness_reflects_critical_failure _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_readiness_reflects_critical_failure>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestEndpoints.test_healthz_always_200_even_when_deps_down _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_healthz_always_200_even_when_deps_down>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestEndpoints.test_readyz_503_when_critical_dependency_fails _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_readyz_503_when_critical_dependency_fails>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestEndpoints.test_readyz_200_but_degraded_when_only_non_critical_fails _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_readyz_200_but_degraded_when_only_non_critical_fails>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_______________ ERROR at setup of TestEndpoints.test_readyz_ok ________________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_readyz_ok>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestEndpoints.test_readyz_reports_latency_and_critical_flag _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_readyz_reports_latency_and_critical_flag>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestEndpoints.test_health_routes_are_not_under_api_prefix _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_health_routes_are_not_under_api_prefix>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestDefaultRegistry.test_registers_all_configured_checks __

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_registers_all_configured_checks>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestDefaultRegistry.test_fixture_covers_every_declared_check _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_fixture_covers_every_declared_check>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestDefaultRegistry.test_disabled_llm_check_reports_skipped_through_the_real_registry _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_disabled_llm_check_reports_skipped_through_the_real_registry>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestDefaultRegistry.test_unknown_check_in_config_is_visible_as_failed _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_unknown_check_in_config_is_visible_as_failed>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
________ ERROR at setup of TestDiskCheck.test_passes_when_enough_space ________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_passes_when_enough_space>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_______ ERROR at setup of TestDiskCheck.test_fails_when_below_threshold _______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_fails_when_below_threshold>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestDiskCheck.test_missing_directory_is_degraded_and_not_created _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_missing_directory_is_degraded_and_not_created>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
______ ERROR at setup of test_app_starts_without_any_external_dependency ______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_app_starts_without_any_external_dependency>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_database_exists_when_startup_reads_dynamic_configuration _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_database_exists_when_startup_reads_dynamic_configuration>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_refresh_updates_all_model_channels_and_removes_hook_on_shutdown _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_refresh_updates_all_model_channels_and_removes_hook_on_shutdown>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_closing_an_app_releases_its_resources_after_another_app_starts _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_closing_an_app_releases_its_resources_after_another_app_starts>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____ ERROR at setup of test_redis_connect_is_actually_called_on_startup ______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_redis_connect_is_actually_called_on_startup>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
________ ERROR at setup of test_redis_connect_is_skipped_when_disabled ________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_redis_connect_is_skipped_when_disabled>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_______________ ERROR at setup of test_shutdown_resets_globals ________________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_shutdown_resets_globals>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
______ ERROR at setup of test_startup_survives_unreachable_dependencies _______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_startup_survives_unreachable_dependencies>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_dynamic_llm_override_is_applied_before_dependency_init _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_dynamic_llm_override_is_applied_before_dependency_init>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____ ERROR at setup of test_meta_config_reports_effective_configuration ______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_meta_config_reports_effective_configuration>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_closing_one_app_does_not_reset_another_apps_globals __

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_closing_one_app_does_not_reset_another_apps_globals>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
______ ERROR at setup of test_prod_dangerous_combos_fail_at_app_creation ______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_prod_dangerous_combos_fail_at_app_creation>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
______________ ERROR at setup of test_valid_prod_env_still_boots ______________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_valid_prod_env_still_boots>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_______ ERROR at setup of test_config_error_does_not_leak_internal_hint _______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_config_error_does_not_leak_internal_hint>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_download_verified_pdf_publishes_valid_file_and_digest _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_download_verified_pdf_publishes_valid_file_and_digest>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_failed_download_keeps_existing_pdf_and_cleans_temp_file[chunks0-None-\u4e0d\u662f PDF] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_failed_download_keeps_existing_pdf_and_cleans_temp_file[chunks0-None-\u4e0d\u662f PDF]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_failed_download_keeps_existing_pdf_and_cleans_temp_file[chunks1-None-\u7f3a\u5c11\u7ed3\u675f\u6807\u8bb0] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_failed_download_keeps_existing_pdf_and_cleans_temp_file[chunks1-None-\u7f3a\u5c11\u7ed3\u675f\u6807\u8bb0]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_failed_download_keeps_existing_pdf_and_cleans_temp_file[chunks2-error2-stream interrupted] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_failed_download_keeps_existing_pdf_and_cleans_temp_file[chunks2-error2-stream interrupted]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_hk_probe_requires_exact_period_precision[precisions0-1-no_data] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_hk_probe_requires_exact_period_precision[precisions0-1-no_data]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_hk_probe_requires_exact_period_precision[precisions1-0-match] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_hk_probe_requires_exact_period_precision[precisions1-0-match]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_hk_probe_requires_exact_period_precision[precisions2-0-match] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_hk_probe_requires_exact_period_precision[precisions2-0-match]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_a_share_probe_records_incomplete_reports_and_returns_nonzero[999999-annual.pdf-facts0-\u8bc1\u5238\u4ee3\u7801\u65e0\u6cd5\u6620\u5c04] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_a_share_probe_records_incomplete_reports_and_returns_nonzero[999999-annual.pdf-facts0-\u8bc1\u5238\u4ee3\u7801\u65e0\u6cd5\u6620\u5c04]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_a_share_probe_records_incomplete_reports_and_returns_nonzero[000001-annual.pdf-facts1-\u6ca1\u6709\u53ef\u6bd4\u8f83\u7684\u5df2\u652f\u6301\u5019\u9009] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_a_share_probe_records_incomplete_reports_and_returns_nonzero[000001-annual.pdf-facts1-\u6ca1\u6709\u53ef\u6bd4\u8f83\u7684\u5df2\u652f\u6301\u5019\u9009]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
________ ERROR at setup of test_a_share_probe_rejects_empty_probe_file ________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_a_share_probe_rejects_empty_probe_file>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_a_share_probe_does_not_pass_candidates_without_reference_data _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_a_share_probe_does_not_pass_candidates_without_reference_data>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
__ ERROR at setup of test_invalid_dynamic_override_keeps_last_good_snapshot ___

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_invalid_dynamic_override_keeps_last_good_snapshot>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
___ ERROR at setup of test_refresh_without_database_still_applies_new_file ____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_refresh_without_database_still_applies_new_file>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
___ ERROR at setup of test_structural_configuration_change_requires_restart ___

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

self = <Coroutine test_structural_configuration_change_requires_restart>

    def setup(self) -> None:
        runner_fixture_id = f"_{self._loop_scope}_scoped_runner"
        if runner_fixture_id not in self.fixturenames:
            self.fixturenames.append(runner_fixture_id)
        # When loop factories are configured, resolve the loop factory
        # fixture early so that a factory variant change cascades cache
        # invalidation before any async fixture checks its cache.
        hook_caller = self.config.hook.pytest_asyncio_loop_factories
        if hook_caller.get_hookimpls():
            _ = self._request.getfixturevalue(_asyncio_loop_factory.__name__)
>       return super().setup()
               ^^^^^^^^^^^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:558: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: in pytest_fixture_setup
    return (yield)
            ^^^^^
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestBatchMeterRecord.test_append_writes_one_line_per_batch _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_append_writes_one_line_per_batch>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestEnvFileDiscovery.test_env_file_is_loaded_from_another_cwd _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_env_file_is_loaded_from_another_cwd>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestEnvFileDiscovery.test_missing_env_file_falls_back_silently _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_missing_env_file_falls_back_silently>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestBackendPathAnchoring.test_relative_config_file_is_anchored_to_backend _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_relative_config_file_is_anchored_to_backend>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestBackendPathAnchoring.test_absolute_config_file_is_left_alone _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_absolute_config_file_is_left_alone>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestBackendPathAnchoring.test_relative_data_dir_is_anchored_and_input_not_mutated _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_relative_data_dir_is_anchored_and_input_not_mutated>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
___ ERROR at setup of TestTimeoutResponse.test_timeout_returns_envelope_504 ___

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_timeout_returns_envelope_504>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
____ ERROR at setup of TestTimeoutResponse.test_fast_request_is_untouched _____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_fast_request_is_untouched>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of TestTimeoutResponse.test_app_raised_timeout_error_is_not_rewritten _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_app_raised_timeout_error_is_not_rewritten>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
________ ERROR at setup of TestSkipPaths.test_skipped_path_is_not_cut _________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_skipped_path_is_not_cut>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_____ ERROR at setup of TestSkipPaths.test_unskipped_path_still_times_out _____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_unskipped_path_still_times_out>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
____ ERROR at setup of test_dynamic_override_takes_effect_without_restart _____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_dynamic_override_takes_effect_without_restart>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
____________ ERROR at setup of test_generates_trace_id_when_absent ____________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_generates_trace_id_when_absent>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
__________ ERROR at setup of test_propagates_valid_incoming_trace_id __________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_propagates_valid_incoming_trace_id>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_rejects_malicious_incoming_trace_id[evil\r\ninjected-header: 1] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rejects_malicious_incoming_trace_id[evil\r\ninjected-header: 1]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_rejects_malicious_incoming_trace_id[aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa] _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rejects_malicious_incoming_trace_id[aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa...aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
____ ERROR at setup of test_rejects_malicious_incoming_trace_id[has space] ____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rejects_malicious_incoming_trace_id[has space]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
___ ERROR at setup of test_rejects_malicious_incoming_trace_id[semi;colon] ____

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rejects_malicious_incoming_trace_id[semi;colon]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
________ ERROR at setup of test_rejects_malicious_incoming_trace_id[] _________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rejects_malicious_incoming_trace_id[]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_______ ERROR at setup of test_rejects_malicious_incoming_trace_id[   ] _______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_rejects_malicious_incoming_trace_id[   ]>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
____________ ERROR at setup of test_contextvar_reset_after_request ____________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_contextvar_reset_after_request>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
________ ERROR at setup of test_sse_response_passes_through_with_trace ________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_sse_response_passes_through_with_trace>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
__________ ERROR at setup of test_trace_header_name_is_configurable ___________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_trace_header_name_is_configurable>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
____________ ERROR at setup of test_non_http_scope_passes_through _____________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_non_http_scope_passes_through>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
______ ERROR at setup of test_json_error_response_also_has_trace_header _______

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_json_error_response_also_has_trace_header>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
__________ ERROR at setup of test_http_scope_state_exposes_trace_id ___________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_http_scope_state_exposes_trace_id>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
____________ ERROR at setup of test_skip_paths_use_prefix_matching ____________

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_skip_paths_use_prefix_matching>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
_ ERROR at setup of test_access_log_dynamic_override_takes_effect_without_restart _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
>           os.rmdir(path)
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:636: PermissionError

During handling of the above exception, another exception occurred:

fixturedef = <FixtureDef argname='tmp_path' scope='function' baseid=''>
request = <SubRequest 'tmp_path' for <Function test_access_log_dynamic_override_takes_effect_without_restart>>

    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(fixturedef: FixtureDef, request) -> object | None:
        if (
            fixturedef.argname == "event_loop_policy"
            and fixturedef.func.__module__ != __name__
        ):
            warnings.warn(
                PytestDeprecationWarning(_EVENT_LOOP_POLICY_FIXTURE_DEPRECATION_WARNING),
            )
        asyncio_mode = _get_asyncio_mode(request.config)
        if not _is_asyncio_fixture_function(fixturedef.func):
            if asyncio_mode == Mode.STRICT:
                # Ignore async fixtures without explicit asyncio mark in strict mode
                # This applies to pytest_trio fixtures, for example
                return (yield)
            if not _is_coroutine_or_asyncgen(fixturedef.func):
>               return (yield)
                        ^^^^^

var\p0-clean-b-v2\Lib\site-packages\pytest_asyncio\plugin.py:926: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:787: in rmtree
    return _rmtree_unsafe(path, onerror)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

path = '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
onerror = functools.partial(<function on_rm_rf_error at 0x00000245FB047060>, start_path=WindowsPath('//?/C:/Users/wyh30/.zcode/workspace/default/fintrace/backend/var/p1-pytest-temp'))

    def _rmtree_unsafe(path, onerror):
        try:
            with os.scandir(path) as scandir_it:
                entries = list(scandir_it)
        except OSError:
            onerror(os.scandir, path, sys.exc_info())
            entries = []
        for entry in entries:
            fullname = entry.path
            if _rmtree_isdir(entry):
                try:
                    if entry.is_symlink():
                        # This can only happen if someone replaces
                        # a directory with a symlink after the call to
                        # os.scandir or entry.is_dir above.
                        raise OSError("Cannot call rmtree on a symbolic link")
                except OSError:
                    onerror(os.path.islink, fullname, sys.exc_info())
                    continue
                _rmtree_unsafe(fullname, onerror)
            else:
                try:
                    os.unlink(fullname)
                except OSError:
                    onerror(os.unlink, fullname, sys.exc_info())
        try:
            os.rmdir(path)
        except OSError:
>           onerror(os.rmdir, path, sys.exc_info())
E           PermissionError: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'

var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\shutil.py:638: PermissionError
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

tests/test_config.py: 27 warnings
tests/test_dependency_lock.py: 4 warnings
tests/test_envelope.py: 17 warnings
tests/test_health.py: 16 warnings
tests/test_lifecycle.py: 13 warnings
tests/test_p2_fetch_a_share.py: 4 warnings
tests/test_p2_validation_probes.py: 7 warnings
tests/test_review_regressions.py: 3 warnings
tests/test_run_ingest_verify.py: 1 warning
tests/test_settings.py: 5 warnings
tests/test_timeout.py: 6 warnings
tests/test_trace.py: 16 warnings
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-pytest-temp:
  <class 'PermissionError'>: [WinError 5] 拒绝访问。: '\\\\?\\C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-temp'
    warnings.warn(

var\p0-clean-b-v2\Lib\site-packages\_pytest\cacheprovider.py:469
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\_pytest\cacheprovider.py:469: PytestCacheWarning: could not create cache path C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-pytest-cache\v\cache\nodeids: [WinError 5] 拒绝访问。: 'C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-cache\\v\\cache'
    config.cache.set("cache/nodeids", sorted(self.cached_nodeids))

var\p0-clean-b-v2\Lib\site-packages\_pytest\cacheprovider.py:423
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\_pytest\cacheprovider.py:423: PytestCacheWarning: could not create cache path C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-pytest-cache\v\cache\lastfailed: [WinError 5] 拒绝访问。: 'C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\var\\p1-pytest-cache\\v\\cache'
    config.cache.set("cache/lastfailed", self.lastfailed)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     21     26     10    66%   45, 47, 66, 68, 71, 79-81, 85, 87, 89, 93-94, 99-101, 107, 113, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80     30     16      6    60%   75-76, 92, 108-110, 118-138, 152-178, 196, 201->206, 208, 219->218, 225-231, 245-248
app\api\middleware\timeout.py          47      2     10      1    95%   65-66
app\api\middleware\trace.py            75     56     18      0    20%   40-46, 55-59, 74-78, 81-126, 131, 134-149
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30     12      2      0    56%   25-26, 35-36, 46, 60-66, 76-78
app\api\routers\meta.py                34      5      0      0    85%   55-56, 67-71
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      2      0      0    92%   43, 53
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     54     24      2    36%   41, 45, 49, 54-56, 58, 80-88, 94-100, 108-112, 117-126, 129-136, 140-148, 156-157, 164-166, 176, 182-184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      4     38      5    93%   84, 123, 129, 132->131, 171
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29     10      6      3    63%   23, 27-28, 35-36, 42, 44, 51-52, 71
app\config\manager.py                 199    110     44      1    38%   99, 105-113, 117-122, 163, 169, 178, 182, 186, 192, 196, 200-201, 205, 209, 213-214, 218, 222, 232-233, 237, 241, 247-249, 254-294, 302-304, 310, 313-314, 318-319, 322-353, 371, 414, 418-425, 440-441, 447, 451-460, 469, 475
app\config\models.py                   58      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      52     14      8      2    67%   76, 88, 93, 100-106, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     16     60      6    92%   73, 108, 113-117, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114     13     40      5    88%   186-189, 232-244, 255-262, 355, 370, 372
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    112     48      0    17%   93, 101-123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     87     26      1    24%   44-45, 48, 58, 68-86, 92-105, 115-129, 135-147, 163-217, 233-266, 270
app\health\registry.py                 93      4     10      1    95%   65, 98, 133, 139
app\health\service.py                  19      8      2      0    52%   28-29, 33, 43-60
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           120     23     72     18    76%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 88->93, 102-112, 124, 126-129, 157, 159, 163, 167, 170
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\parser.py                  127      1     48      1    99%   262
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108     11     38      5    89%   46-52, 99, 169, 212, 221, 227, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   125, 270-384, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     27     20      3    64%   45, 48-50, 54, 66, 97-106, 134, 154-158, 176-177, 181-183, 188, 193
app\main.py                           133     92     28      0    25%   93-221, 240-251, 260-290, 312-330, 352-372, 387-389, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     30     70     10    82%   85, 90-94, 98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      5      2      0    42%   18, 23, 28-30
app\utils\http_pool.py                 27      3      8      1    83%   51-53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5860   1081   1852    201    79%
=========================== short test summary info ===========================
ERROR tests/test_config.py::TestLoader::test_missing_file_falls_back_to_defaults
ERROR tests/test_config.py::TestLoader::test_empty_file_uses_defaults - Permi...
ERROR tests/test_config.py::TestLoader::test_reads_values - PermissionError: ...
ERROR tests/test_config.py::TestLoader::test_invalid_yaml_syntax_reports_path
ERROR tests/test_config.py::TestLoader::test_wrong_type_reports_field_location
ERROR tests/test_config.py::TestLoader::test_unknown_field_is_rejected - Perm...
ERROR tests/test_config.py::TestLoader::test_root_must_be_mapping - Permissio...
ERROR tests/test_config.py::TestLoader::test_does_not_echo_sensitive_values_in_error
ERROR tests/test_config.py::TestOverridableWhitelist::test_overridable_keys_include_rerank_model_in_snapshot
ERROR tests/test_config.py::TestOverridableWhitelist::test_overridable_keys_expands_structural_paths
ERROR tests/test_config.py::TestConfigManager::test_dotted_get - PermissionEr...
ERROR tests/test_config.py::TestConfigManager::test_env_overrides_file_for_log_settings
ERROR tests/test_config.py::TestConfigManager::test_apply_valid_overrides - P...
ERROR tests/test_config.py::TestConfigManager::test_rejects_non_whitelisted_keys
ERROR tests/test_config.py::TestConfigManager::test_rejects_invalid_value_and_keeps_previous_config
ERROR tests/test_config.py::TestConfigManager::test_mixed_valid_and_invalid_keeps_valid
ERROR tests/test_config.py::TestConfigManager::test_effective_dict_hides_secrets
ERROR tests/test_config.py::TestConfigManager::test_llm_api_key_never_appears_in_plain_dict
ERROR tests/test_config.py::TestConfigManager::test_embedding_env_overrides_file_config
ERROR tests/test_config.py::TestConfigManager::test_embedding_missing_key_is_reported_as_missing
ERROR tests/test_config.py::TestConfigManager::test_rerank_defaults_come_from_config_file
ERROR tests/test_config.py::TestConfigManager::test_rerank_env_overrides_file_config
ERROR tests/test_config.py::TestConfigManager::test_rerank_key_falls_back_to_embedding_key
ERROR tests/test_config.py::TestConfigManager::test_rerank_key_overrides_embedding_key_when_both_set
ERROR tests/test_config.py::TestConfigManager::test_refresh_without_db_reloads_file
ERROR tests/test_config.py::TestConfigManager::test_refresh_keeps_last_known_good_overrides_when_db_unavailable
ERROR tests/test_config.py::TestConfigManager::test_refresh_clears_overrides_when_db_healthy_but_empty
ERROR tests/test_dependency_lock.py::test_environment_override_is_anchored_to_backend
ERROR tests/test_dependency_lock.py::test_selected_environment_never_falls_back_to_existing_default
ERROR tests/test_dependency_lock.py::test_real_uv_rejects_changed_declaration_or_missing_lock[dependency]
ERROR tests/test_dependency_lock.py::test_real_uv_rejects_changed_declaration_or_missing_lock[missing_lock]
ERROR tests/test_envelope.py::test_success_envelope_wraps_pydantic_model - Pe...
ERROR tests/test_envelope.py::test_success_envelope_wraps_plain_dict - Permis...
ERROR tests/test_envelope.py::test_none_return_still_enveloped - PermissionEr...
ERROR tests/test_envelope.py::test_app_error_maps_to_code_and_status - Permis...
ERROR tests/test_envelope.py::test_unhandled_exception_is_500_and_leaks_nothing
ERROR tests/test_envelope.py::test_404_returns_structured_error_code - Permis...
ERROR tests/test_envelope.py::test_404_and_405_use_unified_chinese_message - ...
ERROR tests/test_envelope.py::test_app_error_message_is_redacted_in_response
ERROR tests/test_envelope.py::test_validation_error_envelope_and_no_input_echo
ERROR tests/test_envelope.py::test_response_header_carries_trace_id - Permiss...
ERROR tests/test_envelope.py::test_all_business_routes_use_envelope_route - P...
ERROR tests/test_envelope.py::test_explicit_response_model_is_wrapped_not_double_wrapped
ERROR tests/test_envelope.py::test_uptime_is_reported_and_non_negative - Perm...
ERROR tests/test_envelope.py::test_error_codes_endpoint_lists_registry - Perm...
ERROR tests/test_envelope.py::test_app_error_details_are_redacted_exactly_once
ERROR tests/test_envelope.py::test_validation_issues_are_capped_with_visible_truncation
ERROR tests/test_envelope.py::test_validation_issues_are_not_truncated_when_few
ERROR tests/test_health.py::TestHealthService::test_liveness_never_checks_dependencies
ERROR tests/test_health.py::TestHealthService::test_readiness_reflects_critical_failure
ERROR tests/test_health.py::TestEndpoints::test_healthz_always_200_even_when_deps_down
ERROR tests/test_health.py::TestEndpoints::test_readyz_503_when_critical_dependency_fails
ERROR tests/test_health.py::TestEndpoints::test_readyz_200_but_degraded_when_only_non_critical_fails
ERROR tests/test_health.py::TestEndpoints::test_readyz_ok - PermissionError: ...
ERROR tests/test_health.py::TestEndpoints::test_readyz_reports_latency_and_critical_flag
ERROR tests/test_health.py::TestEndpoints::test_health_routes_are_not_under_api_prefix
ERROR tests/test_health.py::TestDefaultRegistry::test_registers_all_configured_checks
ERROR tests/test_health.py::TestDefaultRegistry::test_fixture_covers_every_declared_check
ERROR tests/test_health.py::TestDefaultRegistry::test_disabled_llm_check_reports_skipped_through_the_real_registry
ERROR tests/test_health.py::TestDefaultRegistry::test_unknown_check_in_config_is_visible_as_failed
ERROR tests/test_health.py::TestDiskCheck::test_passes_when_enough_space - Pe...
ERROR tests/test_health.py::TestDiskCheck::test_fails_when_below_threshold - ...
ERROR tests/test_health.py::TestDiskCheck::test_missing_directory_is_degraded_and_not_created
ERROR tests/test_health.py::test_app_starts_without_any_external_dependency
ERROR tests/test_lifecycle.py::test_database_exists_when_startup_reads_dynamic_configuration
ERROR tests/test_lifecycle.py::test_refresh_updates_all_model_channels_and_removes_hook_on_shutdown
ERROR tests/test_lifecycle.py::test_closing_an_app_releases_its_resources_after_another_app_starts
ERROR tests/test_lifecycle.py::test_redis_connect_is_actually_called_on_startup
ERROR tests/test_lifecycle.py::test_redis_connect_is_skipped_when_disabled - ...
ERROR tests/test_lifecycle.py::test_shutdown_resets_globals - PermissionError...
ERROR tests/test_lifecycle.py::test_startup_survives_unreachable_dependencies
ERROR tests/test_lifecycle.py::test_dynamic_llm_override_is_applied_before_dependency_init
ERROR tests/test_lifecycle.py::test_meta_config_reports_effective_configuration
ERROR tests/test_lifecycle.py::test_closing_one_app_does_not_reset_another_apps_globals
ERROR tests/test_lifecycle.py::test_prod_dangerous_combos_fail_at_app_creation
ERROR tests/test_lifecycle.py::test_valid_prod_env_still_boots - PermissionEr...
ERROR tests/test_lifecycle.py::test_config_error_does_not_leak_internal_hint
ERROR tests/test_p2_fetch_a_share.py::test_download_verified_pdf_publishes_valid_file_and_digest
ERROR tests/test_p2_fetch_a_share.py::test_failed_download_keeps_existing_pdf_and_cleans_temp_file[chunks0-None-\u4e0d\u662f PDF]
ERROR tests/test_p2_fetch_a_share.py::test_failed_download_keeps_existing_pdf_and_cleans_temp_file[chunks1-None-\u7f3a\u5c11\u7ed3\u675f\u6807\u8bb0]
ERROR tests/test_p2_fetch_a_share.py::test_failed_download_keeps_existing_pdf_and_cleans_temp_file[chunks2-error2-stream interrupted]
ERROR tests/test_p2_validation_probes.py::test_hk_probe_requires_exact_period_precision[precisions0-1-no_data]
ERROR tests/test_p2_validation_probes.py::test_hk_probe_requires_exact_period_precision[precisions1-0-match]
ERROR tests/test_p2_validation_probes.py::test_hk_probe_requires_exact_period_precision[precisions2-0-match]
ERROR tests/test_p2_validation_probes.py::test_a_share_probe_records_incomplete_reports_and_returns_nonzero[999999-annual.pdf-facts0-\u8bc1\u5238\u4ee3\u7801\u65e0\u6cd5\u6620\u5c04]
ERROR tests/test_p2_validation_probes.py::test_a_share_probe_records_incomplete_reports_and_returns_nonzero[000001-annual.pdf-facts1-\u6ca1\u6709\u53ef\u6bd4\u8f83\u7684\u5df2\u652f\u6301\u5019\u9009]
ERROR tests/test_p2_validation_probes.py::test_a_share_probe_rejects_empty_probe_file
ERROR tests/test_p2_validation_probes.py::test_a_share_probe_does_not_pass_candidates_without_reference_data
ERROR tests/test_review_regressions.py::test_invalid_dynamic_override_keeps_last_good_snapshot
ERROR tests/test_review_regressions.py::test_refresh_without_database_still_applies_new_file
ERROR tests/test_review_regressions.py::test_structural_configuration_change_requires_restart
ERROR tests/test_run_ingest_verify.py::TestBatchMeterRecord::test_append_writes_one_line_per_batch
ERROR tests/test_settings.py::TestEnvFileDiscovery::test_env_file_is_loaded_from_another_cwd
ERROR tests/test_settings.py::TestEnvFileDiscovery::test_missing_env_file_falls_back_silently
ERROR tests/test_settings.py::TestBackendPathAnchoring::test_relative_config_file_is_anchored_to_backend
ERROR tests/test_settings.py::TestBackendPathAnchoring::test_absolute_config_file_is_left_alone
ERROR tests/test_settings.py::TestBackendPathAnchoring::test_relative_data_dir_is_anchored_and_input_not_mutated
ERROR tests/test_timeout.py::TestTimeoutResponse::test_timeout_returns_envelope_504
ERROR tests/test_timeout.py::TestTimeoutResponse::test_fast_request_is_untouched
ERROR tests/test_timeout.py::TestTimeoutResponse::test_app_raised_timeout_error_is_not_rewritten
ERROR tests/test_timeout.py::TestSkipPaths::test_skipped_path_is_not_cut - Pe...
ERROR tests/test_timeout.py::TestSkipPaths::test_unskipped_path_still_times_out
ERROR tests/test_timeout.py::test_dynamic_override_takes_effect_without_restart
ERROR tests/test_trace.py::test_generates_trace_id_when_absent - PermissionEr...
ERROR tests/test_trace.py::test_propagates_valid_incoming_trace_id - Permissi...
ERROR tests/test_trace.py::test_rejects_malicious_incoming_trace_id[evil\r\ninjected-header: 1]
ERROR tests/test_trace.py::test_rejects_malicious_incoming_trace_id[aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa]
ERROR tests/test_trace.py::test_rejects_malicious_incoming_trace_id[has space]
ERROR tests/test_trace.py::test_rejects_malicious_incoming_trace_id[semi;colon]
ERROR tests/test_trace.py::test_rejects_malicious_incoming_trace_id[] - Permi...
ERROR tests/test_trace.py::test_rejects_malicious_incoming_trace_id[   ] - Pe...
ERROR tests/test_trace.py::test_contextvar_reset_after_request - PermissionEr...
ERROR tests/test_trace.py::test_sse_response_passes_through_with_trace - Perm...
ERROR tests/test_trace.py::test_trace_header_name_is_configurable - Permissio...
ERROR tests/test_trace.py::test_non_http_scope_passes_through - PermissionErr...
ERROR tests/test_trace.py::test_json_error_response_also_has_trace_header - P...
ERROR tests/test_trace.py::test_http_scope_state_exposes_trace_id - Permissio...
ERROR tests/test_trace.py::test_skip_paths_use_prefix_matching - PermissionEr...
ERROR tests/test_trace.py::test_access_log_dynamic_override_takes_effect_without_restart
754 passed, 70 deselected, 122 warnings, 119 errors in 118.29s (0:01:58)

任务 cov 失败（exit=1），中止后续检查
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0

```

## 最终候选：基线来源契约复核

- 开始时间（UTC）：`2026-09-30T06:16:18+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\p1_source_contract_probe.py'`
- 退出码：`0`

```text
{"sample": "aapl-10k.htm", "sha256": "ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f", "tables": 62, "rowspan_failures": 0, "examples": []}
{"sample": "baba-20f.htm", "sha256": "60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1", "tables": 84, "rowspan_failures": 0, "examples": []}
{"sample": "jpm-10k.htm", "sha256": "590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d", "tables": 679, "rowspan_failures": 0, "examples": []}
{"sample": "msft-10k.htm", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "tables": 83, "rowspan_failures": 0, "examples": []}
{"sample": "tsla-10k.htm", "sha256": "e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff", "tables": 86, "rowspan_failures": 0, "examples": []}
{"sample": "amzn-10k.htm", "sha256": "c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3", "tables": 92, "rowspan_failures": 0, "examples": []}
{"sample": "gs-10k.htm", "sha256": "451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141", "tables": 493, "rowspan_failures": 0, "examples": []}
{"sample": "jd-20f.htm", "sha256": "e022ef99fa9972c7404adc1815c7e1ea404b1f7dfb31ce7211a8f36925f779f8", "tables": 102, "rowspan_failures": 0, "examples": []}
{"sample": "ko-10k.htm", "sha256": "29b0f3cb705b3b8df6b774669f6acb948e81d0162ee16d8ae616ca467e54d13e", "tables": 117, "rowspan_failures": 0, "examples": []}
{"sample": "nvda-10k.htm", "sha256": "467f9ed57e599a1ef9d3bc5aecc5693fb8592457e30c92c9c85f09148cb49b38", "tables": 64, "rowspan_failures": 0, "examples": []}
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"sample": "000001-annual.pdf", "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "selected_pages": [126, 127, 128], "tables": 2, "unresolved_table_blocks": [], "invalid_row_mappings": [], "merge_warnings": ["跨页续表合并：表1 → 表0，页[127]"]}
source_contract_failures=0

```

## 最终候选：扩展来源契约复核

- 开始时间（UTC）：`2026-09-30T06:16:27+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\p1_source_contract_probe.py' --generalization`
- 退出码：`0`

```text
{"sample": "aapl-2022-09-24.htm", "sha256": "f1b51322960d6239e36bd850f18ed7bc6191d08bd6305b727819949331a488a9", "tables": 63, "rowspan_failures": 0, "examples": []}
{"sample": "aapl-2023-09-30.htm", "sha256": "c7c6a2d84672d78ffa6557b3e3af6c6c0edc2ca97ca7bdace97b725d24aa7747", "tables": 66, "rowspan_failures": 0, "examples": []}
{"sample": "aapl-2024-09-28.htm", "sha256": "5576dfea21529b1d1db92aa23b9fa01dc85e35d82df91e229225e16c0e4a0634", "tables": 63, "rowspan_failures": 0, "examples": []}
{"sample": "msft-2023-06-30.htm", "sha256": "5e4c952b13bff5777e42168baaac319dfa004523052f459b6b13a4dcc959d186", "tables": 88, "rowspan_failures": 0, "examples": []}
{"sample": "msft-2024-06-30.htm", "sha256": "c1296771e7872be97c04f79db9156f497acbea9a8beca800b3b0dcabd74b5681", "tables": 90, "rowspan_failures": 0, "examples": []}
{"sample": "msft-2025-06-30.htm", "sha256": "2951b331db559184e07cb8772111bc88d8a4e2d2761a1d7954c9a04881480d36", "tables": 83, "rowspan_failures": 0, "examples": []}
{"sample": "jpm-2023-12-31.htm", "sha256": "9277b4e0b02e365ab5a8262207b3809ea6f3017b3d39c4f36dc6d313144600bb", "tables": 670, "rowspan_failures": 0, "examples": []}
{"sample": "jpm-2024-12-31.htm", "sha256": "fe02d700ffd4030451b738d6dfb4a14285dbbf8663c69905d5e039404df59635", "tables": 681, "rowspan_failures": 0, "examples": []}
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"sample": "000001-annual.pdf", "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "selected_pages": [126, 127, 128], "tables": 2, "unresolved_table_blocks": [], "invalid_row_mappings": [], "merge_warnings": ["跨页续表合并：表1 → 表0，页[127]"]}
source_contract_failures=0

```

## 最终候选：使用用户所有的同盘临时目录与全新 pytest 目录重跑完整门

- 开始时间（UTC）：`2026-09-30T06:15:26+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\dev.py' check`
- 退出码：`0`

```text
Resolved 92 packages in 1ms
All checks passed!
205 files already formatted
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
tests\test_timeout.py:122: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:174: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:217: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 153 source files
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 24%]
........................................................................ [ 32%]
........................................................................ [ 41%]
........................................................................ [ 49%]
........................................................................ [ 57%]
........................................................................ [ 65%]
........................................................................ [ 74%]
........................................................................ [ 82%]
........................................................................ [ 90%]
........................................................................ [ 98%]
.........                                                                [100%]
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          47      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      4     38      5    93%   84, 123, 129, 132->131, 171
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114     13     40      5    88%   186-189, 232-244, 255-262, 355, 370, 372
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40     25     10      0    30%   24-77, 82-88
app\facts\calculations.py             113      9     46      9    89%   45, 47, 49, 74, 76, 91, 109, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39     29     16      0    18%   21-79
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145    112     48      0    17%   93, 101-123, 130-144, 162-175, 195-437, 450-499, 521-535
app\facts\extractor.py                251      3    134      3    98%   260, 294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     40     22      0    29%   51-125
app\facts\query.py                     78      9     16      3    85%   130, 132, 134, 193, 218-231
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     23     26      4    55%   67-77, 90, 94, 104, 106, 132-171
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           120     23     72     18    76%   27, 33, 40, 43, 49, 55, 58, 66-67, 83->86, 88->93, 102-112, 124, 126-129, 157, 159, 163, 167, 170
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\parser.py                  127      1     48      1    99%   262
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108     11     38      5    89%   46-52, 99, 169, 212, 221, 227, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119     46     38      1    57%   125, 270-384, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5860    665   1852    207    86%
873 passed, 70 deselected, 1 warning in 122.35s (0:02:02)
......................................................................   [100%]
============================== warnings summary ===============================
var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.11.16-final-0 _______________

Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          47      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           120     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 157, 159, 163, 167, 170
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\parser.py                  127      0     48      0   100%
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108      6     38      3    94%   99, 212, 221, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5860    408   1852    209    91%
70 passed, 873 deselected, 1 warning in 137.60s (0:02:17)
Name                                Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------
app\__init__.py                         3      0      0      0   100%
app\api\__init__.py                     4      0      0      0   100%
app\api\envelope.py                    71     12     26      7    80%   47, 66, 68, 71, 89, 93-94, 107, 117-121
app\api\middleware\__init__.py          4      0      0      0   100%
app\api\middleware\errors.py           80      4     16      3    93%   75-76, 196, 208, 219->218
app\api\middleware\timeout.py          47      0     10      0   100%
app\api\middleware\trace.py            75      2     18      1    97%   58-59, 121->124
app\api\routers\__init__.py             3      0      0      0   100%
app\api\routers\health.py              30      0      2      0   100%
app\api\routers\meta.py                34      0      0      0   100%
app\api\schemas\__init__.py             3      0      0      0   100%
app\api\schemas\response.py            25      1      0      0    96%   43
app\cache\__init__.py                   3      0      0      0   100%
app\cache\redis.py                     94     38     24      4    53%   45, 49, 54-56, 58, 95-100, 108-112, 117-126, 129-136, 140-148, 182->184
app\chunking\__init__.py                4      0      0      0   100%
app\chunking\tables.py                 96      0     38      0   100%
app\chunking\text.py                   44      0     14      0   100%
app\config\__init__.py                  6      0      0      0   100%
app\config\loader.py                   29      3      6      0    91%   27-28, 71
app\config\manager.py                 199     10     44      3    95%   110-111, 289-290, 302-304, 313->exit, 350-351, 440-441
app\config\models.py                   58      0      0      0   100%
app\config\settings.py                 69      1     16      1    98%   168
app\config\store.py                    20      4      0      0    80%   37, 53-56
app\db\__init__.py                      4      0      0      0   100%
app\db\base.py                         12      0      0      0   100%
app\db\models\__init__.py              10      0      0      0   100%
app\db\models\chunk_embeddings.py      17      0      0      0   100%
app\db\models\chunks.py                24      0      0      0   100%
app\db\models\dynamic_config.py        17      0      0      0   100%
app\db\models\facts.py                 98      0      0      0   100%
app\db\models\ingest.py                87      0      0      0   100%
app\db\models\jobs.py                  35      0      0      0   100%
app\db\session.py                      52      5      8      2    88%   93, 101->104, 115-117, 127
app\embed\__init__.py                   3      0      0      0   100%
app\embed\client.py                   199     10     60      6    94%   73, 121, 125, 129, 169->164, 209-212, 218, 261, 317->319, 338, 367
app\embed\constants.py                  1      0      0      0   100%
app\embed\store.py                    114      3     40      2    97%   255-262, 355
app\errors\__init__.py                  4      0      0      0   100%
app\errors\codes.py                    44      0      0      0   100%
app\errors\exceptions.py               80      0      2      1    99%   62->64
app\facts\__init__.py                   0      0      0      0   100%
app\facts\a_share.py                   62     20     18      4    68%   93-105, 112, 120-121, 124-126, 132-133, 144-146, 148
app\facts\authority.py                 45      2     18      2    94%   52, 78
app\facts\backfill.py                  40      7     10      2    82%   44-45, 65, 82-88
app\facts\calculations.py             113      8     46      8    90%   45, 47, 49, 74, 76, 91, 118, 160
app\facts\calendar.py                   2      0      0      0   100%
app\facts\chunk_lifecycle.py           39      7     16      4    76%   48, 55-60, 70, 73
app\facts\cninfo_snapshot.py           63      9     22      7    81%   45, 62, 85, 109, 118, 120, 124-125, 127
app\facts\committer.py                145      3     48      6    95%   173->175, 241->250, 264->274, 286->295, 297->307, 348-357
app\facts\extractor.py                251      2    134      2    99%   294, 381
app\facts\llm_extractor.py             74      9     32     12    80%   52, 54, 64, 66, 67->78, 69->78, 77, 84, 117, 119, 123, 151->153
app\facts\metric_dict.py               50      3     22      3    92%   892, 953, 964
app\facts\models.py                   107     10     26     10    85%   128, 192, 194, 196, 198, 206, 208, 210, 212, 218
app\facts\pdf_guard.py                 43      1     20      1    97%   58
app\facts\pipeline.py                  65     11     22      4    78%   55-67, 72, 85, 111->115
app\facts\query.py                     78      2     16      2    96%   132, 229
app\facts\sse_xbrl.py                  88     16     36     12    77%   60, 62, 84, 87, 89, 92, 95-96, 98, 130, 133, 186, 189, 192-193, 195
app\facts\validation.py                67      3     14      1    95%   103, 132-133
app\facts\xbrl.py                      57     13     26      5    73%   67-77, 90, 94, 106, 149, 164
app\health\__init__.py                  5      0      0      0   100%
app\health\checks.py                  118     28     26      3    73%   44-45, 58, 73-84, 98-103, 121-127, 141-145, 187-189, 210
app\health\registry.py                 93      1     10      1    98%   139
app\health\service.py                  19      0      2      0   100%
app\ingest\__init__.py                  4      0      0      0   100%
app\ingest\continuations.py           120     20     72     16    79%   27, 33, 43, 49, 55, 58, 66-67, 83->86, 111-112, 124, 126-129, 157, 159, 163, 167, 170
app\ingest\header.py                  133      1     66      1    99%   136
app\ingest\html_pass.py                30      0      8      0   100%
app\ingest\html_tables.py             135      1     56      4    97%   130->132, 132->134, 134->exit, 208
app\ingest\inline_xbrl.py              25      0     20      2    96%   24->19, 31->30
app\ingest\layout.py                  137      1     60      1    99%   215
app\ingest\models.py                  166      3     22      2    97%   129, 326->325, 331, 386
app\ingest\normalize.py               140      2     70      2    98%   283, 294
app\ingest\parser.py                  127      0     48      0   100%
app\ingest\pdf_context.py             106      8     56      6    89%   71-75, 120, 125->130, 127->130, 171, 174
app\ingest\pdf_tables.py              108      6     38      3    94%   99, 212, 221, 251-258
app\ingest\periods.py                 292     26    150     18    89%   145->152, 153, 185, 189, 204->193, 208, 212, 236-244, 248, 250, 281->279, 321-323, 336, 348-354, 436, 441-444, 462, 465, 519->518
app\ingest\quality.py                  61      0     38      1    99%   158->161
app\ingest\statements.py                2      0      0      0   100%
app\ingest\store.py                   119      9     38      2    92%   125, 316-328, 365->368, 398-401
app\ingest\unit_inherit.py             34      0     16      0   100%
app\llm\__init__.py                     3      0      0      0   100%
app\llm\client.py                      85     17     20      4    74%   54, 66, 97-106, 134, 154-158, 183
app\main.py                           133     13     28      7    88%   103, 111, 134-135, 140, 181, 183, 249-251, 327->329, 361-362, 394
app\observability\__init__.py           6      0      0      0   100%
app\observability\context.py           34      1      2      0    97%   56
app\observability\logging.py           79     19     30      5    72%   112, 122, 156->159, 160, 174, 179-197
app\observability\redaction.py         59      2     26      2    95%   216, 270->268, 272
app\observability\sse.py               28      3     12      2    82%   51-53, 54->59
app\rerank\__init__.py                  3      0      0      0   100%
app\rerank\client.py                  192     24     70     10    85%   98, 102, 174, 179-180, 184-186, 199, 223, 239-246, 270-271, 285-286, 291, 319, 325, 363, 368
app\utils\__init__.py                   4      0      0      0   100%
app\utils\clock.py                     10      3      2      0    58%   28-30
app\utils\http_pool.py                 27      1      8      2    91%   53, 59->63
app\utils\ids.py                       28      0      8      0   100%
app\utils\paths.py                      4      0      0      0   100%
-------------------------------------------------------------------------------
TOTAL                                5860    408   1852    209    91%
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\uv.exe lock --check --offline
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m ruff check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m ruff format --check app tests migrations ../scripts
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m mypy
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\run_integration.py --require -- --cov=app --cov-append --cov-report=term-missing --cov-fail-under=0
$ C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe -m coverage report --show-missing

全部检查通过

```

## 最终候选：10 份 SEC HTML 摄取与事实来源回归（全程回滚）

- 开始时间（UTC）：`2026-09-30T06:25:14+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\p2_facts_e2e.py'`
- 退出码：`0`

```text
事务前持久化行数: {'documents': 6, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'facts': 0, 'fact_gaps': 0}
metric_dict 播种 83 条
aapl-10k     候选   68 → 写入 66 / 冲突拒收 2 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  110 → 落库  110 条
baba-20f     文档新增 tables=84 cells=19313 chunks=1279
baba-20f     候选  144 → 写入 98 / 冲突拒收 25 / 同值重复 9 / 缺口 6 / 溯源失败 0
             抽取层缺口  273 → 落库  273 条
jpm-10k      文档新增 tables=679 cells=124761 chunks=5274
jpm-10k      候选  382 → 写入 111 / 冲突拒收 230 / 同值重复 33 / 缺口 4 / 溯源失败 0
             抽取层缺口 1086 → 落库 1086 条
msft-10k     文档新增 tables=83 cells=21811 chunks=1087
msft-10k     候选   77 → 写入 75 / 冲突拒收 2 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  144 → 落库  144 条
tsla-10k     文档新增 tables=86 cells=28821 chunks=1143
tsla-10k     候选  120 → 写入 89 / 冲突拒收 22 / 同值重复 9 / 缺口 0 / 溯源失败 0
             抽取层缺口  158 → 落库  158 条
amzn-10k     候选  101 → 写入 93 / 冲突拒收 2 / 同值重复 6 / 缺口 0 / 溯源失败 0
             抽取层缺口  135 → 落库  135 条
gs-10k       候选   84 → 写入 64 / 冲突拒收 16 / 同值重复 4 / 缺口 0 / 溯源失败 0
             抽取层缺口  618 → 落库  618 条
jd-20f       候选  193 → 写入 109 / 冲突拒收 0 / 同值重复 68 / 缺口 6 / 溯源失败 0
             抽取层缺口  329 → 落库  329 条
ko-10k       候选  116 → 写入 73 / 冲突拒收 43 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  211 → 落库  211 条
nvda-10k     候选  140 → 写入 132 / 冲突拒收 8 / 同值重复 0 / 缺口 0 / 溯源失败 0
             抽取层缺口  115 → 落库  115 条

合计：{'written': 910, 'conflicts': 350, 'duplicates': 129, 'gaps': 16, 'unresolved': 0, 'extraction_gaps': 3179, 'documents_created': 4, 'document_tables': 932, 'document_cells': 194706, 'document_chunks': 8783}
事务内 facts 910 条 / fact_gaps 3362 条
fact_gaps 按 reason 聚合: {'other 表不抽：期间形态未验证': 1760, '标签未匹配到指标': 1016, '行内没有可解析且能归属期间的数值': 202, '同批异值冲突：按权威度保留候选，拒收此来源': 167, '指标与报表类型不符：表是 cash_flow，指标属于 balance_sheet': 111, '指标与报表类型不符：表是 income_statement，指标属于 balance_sheet': 23, '口径不全：缺 scope': 16, '指标与报表类型不符：表是 cash_flow，指标属于 income_statement': 13, '可计算指标不直接抽取': 10, '指标与报表类型不符：表是 balance_sheet，指标属于 income_statement': 10, "同表同指标多行，合计行优先：保留 'Total net revenues' 所在行": 4, "同表同指标多行，合计行优先：保留 'Total cost of revenues' 所在行": 3, "同表同指标多行，合计行优先：保留 'Total net income' 所在行": 3, "同表同指标多行，合计行优先：保留 'Total net revenue(a)' 所在行": 3, "同表同指标多行，合计行优先：保留 'Total operating expenses' 所在行": 3, "同表同指标多行，合计行优先：保留 'Total cost of revenue' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total cost of sales' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total net revenue' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total net sales' 所在行": 2, "同表同指标多行，合计行优先：保留 'Total other income, net' 所在行": 2, '指标与报表类型不符：表是 income_statement，指标属于 cash_flow': 2, '未识别出期间列': 2, "同表同指标多行，合计行优先：保留 'Total assets' 所在行": 1, "同表同指标多行，合计行优先：保留 'Total current assets' 所在行": 1, "同表同指标多行，合计行优先：保留 'Total Current Assets' 所在行": 1, "同表同指标多行，合计行优先：保留 'Total liabilities' 所在行": 1}

=== 外部金标准复核（走 query_facts） ===
  OK aapl-10k   total_assets             2025-09-27 expected=359241 actual=359241 cell=(24, 17, 4) authority=statement cell_id=True chunk_id=13b488d3-6fe0-4b95-bc38-7f7968a0599f
  OK aapl-10k   net_income               2025-09-27 expected=112010 actual=112010 cell=(22, 23, 4) authority=statement cell_id=True chunk_id=ffa47a55-ccbb-4349-9c0a-d669c784de9c
  OK msft-10k   total_revenue            2025-06-30 expected=281724 actual=281724 cell=(23, 11, 3) authority=statement cell_id=True chunk_id=8ee6f35d-9ee6-440a-8e04-8d72b192ffff
  OK baba-20f   total_assets             2025-03-31 expected=1804227 actual=1804227 cell=(25, 21, 11) authority=statement cell_id=True chunk_id=42debe66-768c-478a-963a-653425c498f9
  OK jpm-10k    noninterest_revenue      2024-12-31 expected=84973 actual=84973 cell=(328, 12, 9) authority=statement cell_id=True chunk_id=16002d77-812e-4f54-ae0e-8ea5f8e5b692
  OK jpm-10k    net_income               2025-12-31 expected=57048 actual=57048 cell=(328, 30, 4) authority=statement cell_id=True chunk_id=c7bf6a5f-59f0-4798-bf96-6452abce8c2c
  OK jpm-10k    net_income               2024-12-31 expected=58471 actual=58471 cell=(328, 30, 10) authority=statement cell_id=True chunk_id=c7bf6a5f-59f0-4798-bf96-6452abce8c2c
  OK jpm-10k    net_income               2023-12-31 expected=49552 actual=49552 cell=(328, 30, 16) authority=statement cell_id=True chunk_id=c7bf6a5f-59f0-4798-bf96-6452abce8c2c
金标准查询：8/8 passed；failures=0
回滚后持久化行数: {'documents': 6, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'facts': 0, 'fact_gaps': 0}
（本脚本不改库：外层事务已 rollback）
P2 facts database e2e: PASS

```

## 最终候选：3 份完整 A 股 PDF 全量源格回读（全程回滚）

- 开始时间（UTC）：`2026-09-30T06:30:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\p2_a_share_pdf_e2e.py'`
- 退出码：`0`

```text
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
PARSED 000001: sha256=77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1 pages=296 tables=415 cells=53501 candidates=116 gaps=735 multi_page_tables=6 multi_page_rows=0 goldens=42/42
PARSED 600519: sha256=5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30 pages=143 tables=367 cells=59202 candidates=165 gaps=527 multi_page_tables=6 multi_page_rows=0 goldens=70/70
PARSED 601318: sha256=6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2 pages=346 tables=185 cells=46315 candidates=96 gaps=510 multi_page_tables=4 multi_page_rows=0 goldens=50/50
INDEPENDENT SOURCE CHECK: {'match': 162}; nonzero serialized deltas=2; max absolute delta=0.00003 CNY
BASELINE: {'documents': 6, 'pages': 0, 'blocks': 11723, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'entities': 0, 'facts': 0, 'fact_gaps': 0, 'metric_dict': 0}
METRICS SEEDED: 83
INGESTED 000001: created=True pages=296 tables=415 cells=53501 chunks=3427 写入 100 / 冲突拒收 0 / 同值重复 4 / 缺口 8 / 溯源失败 0 extraction_gaps=735
INGESTED 600519: created=True pages=143 tables=367 cells=59202 chunks=3424 写入 158 / 冲突拒收 4 / 同值重复 0 / 缺口 1 / 溯源失败 0 extraction_gaps=527
INGESTED 601318: created=True pages=346 tables=185 cells=46315 chunks=2840 写入 54 / 冲突拒收 2 / 同值重复 0 / 缺口 21 / 溯源失败 0 extraction_gaps=510
TABLE/CELL READBACK: tables=967, cells=159018/159018, numeric_cells=22503, matrix/source metadata mismatches=0
FACT READBACK: 160/160 unique golden identities; fixture_rows=162, duplicate_identity_groups=2
FACT PIPELINE TOTALS: {'tables': 967, 'cells': 159018, 'candidates': 377, 'facts_written': 312, 'conflicts': 6, 'duplicates': 4, 'committer_gaps': 30, 'unresolved': 0, 'extraction_gaps': 1772}
FACT_GAPS IN TRANSACTION: 1805
AFTER ROLLBACK: {'documents': 6, 'pages': 0, 'blocks': 11723, 'tables': 930, 'table_cells': 165108, 'chunks': 11586, 'entities': 0, 'facts': 0, 'fact_gaps': 0, 'metric_dict': 0}
ROLLBACK BASELINE MATCH: True
P2 A-share PDF database e2e: PASS

```

## 收尾：最终候选 Python、依赖与源代码指纹复核

- 开始时间（UTC）：`2026-09-30T06:35:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'scripts\p0_environment_probe.py'`
- 退出码：`0`

```text
python=3.11.16
environment=C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2
include_system_site_packages=false
lock_sha256=660619498d1134a85ec6df9037174f724b8f64bbc7b1f734ec77c3b0e156bd81
source_sha256=06eeebe96a18dd06ff7fb70d62d3774e6fb5df4ee357047e53315bfb54318f82
inventory_sha256=827a2ad50846b7c30a9fd1ba3d7d26616a13987db96b7c5264993962b4ac2612
packages=[["alembic","1.20.0"],["annotated-doc","0.0.5"],["annotated-types","0.8.0"],["anyio","4.15.1"],["ast_serialize","0.11.2"],["asyncpg","0.31.0"],["certifi","2026.7.22"],["cfgv","3.5.0"],["click","8.5.0"],["colorama","0.4.6"],["coverage","7.16.2"],["distlib","0.4.3"],["fastapi","0.142.1"],["filelock","4.0.7"],["fintrace-backend","0.1.0"],["greenlet","3.5.6"],["h11","0.16.0"],["httpcore","1.0.9"],["httptools","0.8.0"],["httpx","0.28.1"],["identify","2.6.20"],["idna","3.20"],["iniconfig","2.3.0"],["librt","0.16.0"],["mako","1.4.3"],["markupsafe","3.0.3"],["mypy","2.3.1"],["mypy_extensions","1.1.0"],["nodeenv","1.11.0"],["opentelemetry-api","1.45.0"],["packaging","26.3"],["pathspec","1.1.1"],["pgvector","0.5.0"],["platformdirs","4.12.2"],["pluggy","1.6.0"],["pre_commit","4.6.2"],["psycopg","3.3.6"],["psycopg-binary","3.3.6"],["pydantic","2.13.5"],["pydantic-settings","2.15.0"],["pydantic_core","2.46.5"],["pygments","2.21.0"],["pymupdf","1.28.2"],["pytest","9.1.1"],["pytest-asyncio","1.4.0"],["pytest-cov","7.1.0"],["python-discovery","1.6.1"],["python-dotenv","1.2.3"],["pyyaml","6.0.3"],["redis","8.1.0"],["ruff","0.16.9"],["sqlalchemy","2.0.54"],["starlette","1.7.0"],["types-pyyaml","6.0.12.20260906"],["typing-inspection","0.4.4"],["typing_extensions","4.16.0"],["tzdata","2026.4"],["uv","0.12.21"],["uvicorn","0.54.0"],["virtualenv","21.14.1"],["watchfiles","1.3.0"],["websockets","17.1"]]

```

## 收尾：工作树差异空白检查

- 开始时间（UTC）：`2026-09-30T06:44:25+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git -c safe.directory=C:/Users/wyh30/.zcode/workspace/default/fintrace diff --check`
- 退出码：`0`

```text

```

## 收尾：验收记录本地链接与运行表核对

- 开始时间（UTC）：`2026-09-30T06:45:51+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-clean-b-v2\Scripts\python.exe' 'backend\var\probes\check_p1_record_links.py'`
- 退出码：`0`

```text
PASS：本轮验收记录的本地链接存在，已完成运行均纳入顶部运行表。

```
