# P0 审查问题修复记录（2026-09-18）

- **输入**：[2026-09-18-p0-code-review.md](./2026-09-18-p0-code-review.md)（R-01 ~ R-08 + §11 小题清单）
- **范围**：`backend/app/`、`backend/tests/`、`backend/config.yaml`、`backend/pyproject.toml`、
  `.pre-commit-config.yaml`、`Makefile`、`scripts/dev.py`、`scripts/smoke.py`、相关文档
- **结论**：**R-01 ~ R-08 全部处理**，§11 小题全部处理；新增 37 条回归用例（208 → 245）
- **文档纪律**：本文只记"改了什么、为什么这么改、拿什么守住"。原始审查记录**未被改写**
  （仅在 R-08 的旁证处加了一条修复备注），它仍是当时的现场记录

## 1. 逐项结果

| # | 结论 | 关键改动 | 回归测试 |
|---|---|---|---|
| R-01 | ✅ 修 | 键名匹配升级为"归一化分词整词 + 复合词子串"（`redaction.py`） | `test_sensitive_key_word_boundary`、`test_camel_case_variants_are_detected` |
| R-02 | ✅ 修 | `AppError.message` / `HTTPException.detail` / `format_sse` / `format_comment` 统一过脱敏 | `test_app_error_message_is_redacted_in_response`、`TestSseRedaction` |
| R-03 | ✅ 修 | `config_file` / `storage.data_dir` 锚定 `backend/`；磁盘探针去掉 `mkdir` | `TestBackendPathAnchoring`、`test_missing_directory_is_degraded_and_not_created` |
| R-04 | ✅ 落地（见 [ADR-0013](../adr/0013-request-timeout-middleware.md)） | 新增 `RequestTimeoutMiddleware` + `SYS_1010` + 豁免路径；时长每请求现读配置 | `tests/test_timeout.py`（10 项，含"动态覆盖立即生效"） |
| R-05 | ✅ 修 | lifespan 按 owner 释放全局单例；配置缺失的对外文案不暴露内部函数名 | `test_closing_one_app_does_not_reset_another_apps_globals`、`test_config_error_does_not_leak_internal_hint` |
| R-06 | ✅ 修 | `redact_text` 加超集预筛；键名匹配加超集快筛（`_KEY_HINT_RE`） | `TestValuePatternsCoveredByPrescan`、`test_key_hints_cover_every_sensitive_pattern` |
| R-07 | ✅ 修 | lint 范围补 `migrations` + `scripts`；删死配置；数字改为命令产生 | 门自身即验证（`make lint` 现在覆盖 63 文件） |
| R-08 | ✅ 修 | 两道防线共用 `SECRET_SHAPE_RE`；样本改用 fixture 约定 | `test_detects_hyphenated_key`、`TestBothDefencesAgreeOnTheSameString` |

## 2. 两个需要拍板的取舍（都已拍板，记录理由）

### R-01：整词匹配 vs 子串 + 豁免表

**选整词匹配**（审查建议的主方案）。规则：键名先做 camelCase → snake_case 归一化，
再按非字母数字切词，**整词**命中敏感词；另有一层"压平后复合词子串匹配"覆盖
`accesstoken` / `api-key` / `llm_api_key` 这类连写与分隔符变体。

**刻意保留的一处 fail-closed**：单数 `token` 仍敏感，所以 `token_count` /
`token_budget` 这类"token 打头的计量字段"依旧会被整值替换。单数的 token 与凭证
无法靠键名区分（`access_token` / `my_token` 都是单数），宁可多盖一点；
LLM 用量字段沿用 OpenAI 兼容接口的复数命名（`prompt_tokens` / `reasoning_tokens` 等）
即可被看见。这条已写进 `test_singular_token_keys_stay_sensitive_by_design`，
避免后人当成漏改顺手放松规则。

### R-04：落地超时中间件 vs 摘掉白名单

**选落地**。理由与代价见 [ADR-0013](../adr/0013-request-timeout-middleware.md)：
摘白名单只是消除"假安全感"，问题（P4 长调用无上限）仍在；落地约 90 行 + 9 条测试，
比"留一个已知缺口等下一阶段"便宜。副作用是中间件顺序从此有意义，已用
"504 必须带 trace 头"的断言把它钉住。

**落地过程中发现一个自己的半成品**：第一版把 `request_timeout_s` 在
`__init__` 里缓存了，而中间件在 `create_app()` 装配、动态覆盖在 lifespan 里应用 ——
于是"运维改了配置、日志显示覆盖生效、行为不变"这个 R-04 的病又以另一种形式重现。
改成**每条请求现读配置**，并补 `test_dynamic_override_takes_effect_without_restart`
作为闭环证明。

## 3. 执行中发现的三个额外问题（不在原审查清单内）

**中间件顺序的注释与实现相反。** 原 `_register_middleware` 的注释写"先 add 的更外层"，
但 Starlette 的 `add_middleware` 是 `user_middleware.insert(0, ...)` 且 build 时
`reversed(...)` 逐层包裹，净效果是**最后 add 的在最外层**（已用最小复现验证：

```text
["enter:second_added", "enter:first_added", "exit:first_added", "exit:second_added"]
```

）。也就是说 CORS 实际在 Trace 内侧，与注释声称的相反。这不影响现有行为
（4xx/5xx 由 `ExceptionMiddleware` 生成，位于 CORS 内侧，CORS 头照样有），
但注释会误导下一个改中间件的人 —— 而这次恰好就要往里插一个超时中间件。
所以：把顺序语义按源码写清，并把 Timeout 装在**最内层**（第一个 add），
让它生成的 504 能流经 CORS 与 Trace。

**同类第二处（已记录未改）**：白名单里部分键只在**构造期**被消费，
`dynamic_config` 覆盖对它们在"不重启"前提下无效 ——
`logging.level` / `logging.format`（`setup_logging` 在 `create_app` 里）、
`llm.model` / `llm.timeout_s`（`_init_dependencies` 早于 `manager.refresh()`）。
它们是"白名单承诺"与"消费时机"的通用错配，不是单个键的 bug：修法需要先决定
热重载语义（每请求现读 vs 订阅 reload hook），属于 P7 的设计输入，
已连同启动顺序建议一并写进 [ADR-0013](../adr/0013-request-timeout-middleware.md#已知的同类问题留给-p7)。
本轮只把 R-04 点名的那个键真正做到"改了立刻生效"。

**同类第三处（已记录未改）**：`refresh(with_db=True)` 在 DB 抖动时会清空已有
overrides（原审查 §12 第 2 条）。当前没有自动热重载，保留现状；
P7 开工前必须改为"保留 last known good"。

## 4. R-07 的执行细节（范围与数字）

- `lint` 目标扩为 `ruff check app tests migrations ../scripts`（Makefile 与 `scripts/dev.py` 同步）
- `migrations/env.py` 两处无效的 `# noqa: E402` 已删除（这正是"范围缺口"当初掩盖的问题）
- `scripts/` 纳入 lint，用显式 `per-file-ignores` 放行 4 条并写明理由
  （`T201` print 是 CLI 的输出方式、`S105` 是 fixture 样本、`S603`/`S310` 是脚本固有行为）；
  **刻意排除与漏在门外在结果上一样，区别只在有没有理由**
- 删除死配置 `[[tool.mypy.overrides]] module = ["redis.*"]`（redis 是动态导入，mypy 看不到）
- README 质量门数字改为实测值，并写明"由命令产生、复核请重跑"
- mypy 范围仍为 `app` + `tests`，这一点现在**写明在 README 与 pyproject**，不再留白

### R-06 的实测数字（同一台机器，`timeit` 2 万次）

| 指标 | 审查基线 | 修复后 | 说明 |
|---|---|---|---|
| `redact_text`（8 个典型串） | 14.8 us | **5.5 us** | 提速 2.69x（审查预估 2.8x） |
| `redact_mapping`（12 字段典型日志） | 26.5 us | **17.3 us** | 提速 1.54x |

这里有一个值得记下来的插曲：R-01 的键名匹配（归一化 + 切词 + 复合词）比原来的
子串匹配贵，第一版改完 `redact_mapping` 反而涨到 **40.3 us**（比基线慢 52%）——
"性能优化"变成了性能回归。补上键名快筛（`_KEY_HINT_RE`）后才反超基线。
两个快筛都遵守同一条纪律：**必须是超集且有自检用例**，否则漏掉的那类键/值
会静默不脱敏（这正是 R-08 的形态）。

## 5. R-08 的执行细节
统一的密钥形态定义放在 `app/observability/redaction.py` 的 `SECRET_SHAPE_RE`：

```text
\bsk-[A-Za-z0-9_\-]{8,}\b   |   \bAKIA[0-9A-Z]{16}\b
```

- 仓库扫描（`tests/test_secrets.py`）直接 `is SECRET_SHAPE_RE` 引用它，
  测试断言"必须是同一个对象"而不是"等价表达式" —— 复制会随时间漂移
- 最短长度取脱敏层的 **8 位**（高召回），仓库侧的假阳性由既有的 **fixture 约定**抑制；
  按约定改名的样本：`scripts/smoke.py`、`tests/test_envelope.py`、
  `tests/test_config.py`、`tests/test_logging.py`、`tests/test_health.py`
- 审查记录里引用旧样本的那一行也改了（它本身就被新扫描模式扫出来了 ——
  这是修复生效的旁证），并在该处留了修复备注

## 6. 本轮明确"不做"的事

| 事项 | 为什么不做 |
|---|---|
| `ConfigManager.get()` 加缓存 | 原审查 §10 已实测 4.5 us/次，够便宜；为不存在的问题引入缓存失效这一整类 bug 不划算 |
| 改 `EnvelopeAPIRoute` 的泛型判定 | 原审查 §10：写法正确且有回归测试守住 |
| `refresh(with_db=True)` 在 DB 抖动时保留 last known good | 原审查 §12 明确"建议 P7 前处理"：当前没有自动热重载，改动属于为不存在的场景加状态机。P7 开工前必须做 |
| 把"应用层 jieba"升为默认分词 | 原审查 §12：属于 P3 开工前的准备（镜像或方案调整），与 P0 收尾无关 |
| 把 `migrations/`、`scripts/` 纳入 mypy | 需要先给 `scripts/` 的 CLI 代码补注解，属独立任务；已在 README/pyproject 写明范围，不留"以为全查了"的空白 |

## 7. 复核方式

```bash
cd backend
.venv/Scripts/python.exe -m ruff check app tests migrations ../scripts   # All checks passed!
.venv/Scripts/python.exe -m mypy                                        # 59 files, 0 errors
.venv/Scripts/python.exe -m pytest -q                                   # 245 passed
.venv/Scripts/python.exe -m pytest --cov=app --cov-report=term          # TOTAL 90%

# R-01 验金石（应为 False / True）
.venv/Scripts/python.exe -c "from app.observability.redaction import is_sensitive_key as s; print(s('max_tokens'), s('access_token'))"

# R-03 换 cwd 后配置仍然生效（两种 cwd 输出应一致）
.venv/Scripts/python.exe -c "from app.config.manager import ConfigManager; from app.config.settings import EnvSettings; print(ConfigManager(EnvSettings()).get('health.checks.redis.timeout_s'))"

# R-08 两道防线一致
.venv/Scripts/python.exe -c "from tests.test_secrets import find_secrets_in; from app.observability.redaction import redact_text; k='sk-'+'proj-'+'A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6'; print(find_secrets_in(k), redact_text('key='+k))"
```

> 与审查记录一致的口径：**结论必须能用上面的命令复现**。数值会随时漂移，
> 复核请重跑命令，不要复述本文的数字。
