# P0 代码精读审查记录（2026-09-18）

- **范围**：`backend/app/` 全部生产代码（34 个文件）＋ `config.yaml`、`.env.example`、`migrations/env.py`、`tests/conftest.py`
- **方法**：逐文件精读；对每个可疑点做**实测复现**（下方每条都附可直接执行的命令与真实输出）
- **结论**：**未发现架构级问题**。共 8 项待处理 —— 3 项高（两处防线实际未覆盖 + 一处观测数据被误伤）、4 项中、1 项低；每条都附可直接复现的实测证据
- **本次代码改动：为零**（未改任何 `app/` 代码；仅新增本记录，并修正 README 中与实测不符的口径）
- **关联**：[ADR-0004](../adr/0004-three-layer-configuration.md)（三层配置）、[ADR-0007](../adr/0007-degrade-instead-of-fail.md)（降级而非失败）、[ROADMAP.md §7 风险登记册](../../ROADMAP.md)

---

## 0. 总评

P0 的代码质量明显高于同阶段项目的平均水准，且有两个特征是装不出来的：

- **把"坑"当资产沉淀**：`EnvelopeAPIRoute` 对 pydantic v2 泛型的判定（`__pydantic_generic_metadata__` 而非 `get_origin`）、`except (SQLAlchemyError, OSError)` 对 `ConnectionRefusedError` 的补丁、trace 头用 `upsert` 而非 `append`、错误码三表启动期自检、脱敏对容器递归而不用键名抹掉整棵子树 —— 这些都不是设计出来的，是被真实故障打磨出来的
- **降级语义始终一致**：DB / Redis / LLM 不可用一律降级 + `/readyz` 暴露，不阻断启动，且**降级路径只打 warning 且信息精简**（ADR-0007 已把这个理由写清楚）

但下面这些问题有一个共同特征：**它们的失败是静默的** —— 不报错、不打日志、测试全绿。
这与 ROADMAP §9 记录的"失灵的检查比没有检查更危险"是同一种病：**防线看起来在，实际没生效**。
所以本记录的重点不是"代码写得不好"，而是"**有四处检查/防线实际没覆盖到它们该覆盖的东西**"：
R-01（脱敏关键词误伤）、R-02（响应侧脱敏缺口）、R-07（质量门的范围与数字）、R-08（密钥仓库防线漏检）。

---

## 1. 问题清单

| # | 问题 | 类别 | 优先级 | 何时会咬人 | 详述 |
|---|---|---|---|---|---|
| R-01 | 脱敏关键词含裸 `token`，误伤 LLM token 计量 | 可观测性 | **高** | P4（BudgetTracker 上线即失明） | §2 |
| R-02 | `AppError.message` / `HTTPException.detail` 响应体未脱敏 | 安全 | **高** | 现在（任何把 DSN 写进 message 的代码） | §3 |
| R-08 | 仓库密钥防线漏检**连字符型**密钥（`sk-proj-` 形式） | 安全 | **高** | 现在（一旦真有这类密钥进仓库，防线全程静默） | §9 |
| R-03 | `config_file` / `storage.data_dir` 是 cwd 相对路径 | 正确性 | **中高** | 现在（从仓库根启动即触发） | §4 |
| R-04 | `http.request_timeout_s` 是死配置，却已进动态覆盖白名单 | 正确性 | **中** | 运维改它时 / P4 长调用压测时 | §5 |
| R-05 | 全局单例 + lifespan 无差别 `reset_*`，同进程双 app 互拆 | 正确性 | **中** | 测试、脚本、嵌入场景（生产单进程不触发） | §6 |
| R-07 | 质量门存在范围缺口，且对外数字与实测漂移 | 工程基线 | **中** | 现在（README 是唯一对外口径） | §8 |
| R-06 | 日志脱敏是热路径最贵一步（可拿到 ~2.8x） | 性能 | **低** | 日质量上到 ~千条/秒之后 | §7 |

---

## 2. R-01 裸 `token` 关键词会脱掉 P4 预算追踪的核心字段

**现象**：`SENSITIVE_KEY_PARTS` 里 `"token"` 按**子串**匹配，任何含 `token` 的键名都会让整值被替换。

**实测证据**

```bash
cd backend
.venv/Scripts/python.exe -c "from app.observability.redaction import redact_mapping, is_sensitive_key; print(redact_mapping({'tokens_in':1200,'output_tokens':340,'token_count':5,'max_tokens':4096,'total_tokens':1540})); print([(k, is_sensitive_key(k)) for k in ['tokens_in','token_budget','max_tokens','run_id']])"
```

```text
{'tokens_in': '[REDACTED]', 'output_tokens': '[REDACTED]', 'token_count': '[REDACTED]',
 'max_tokens': '[REDACTED]', 'total_tokens': '[REDACTED]'}
[('tokens_in', True), ('token_budget', True), ('max_tokens', True), ('run_id', False)]
```

**影响（链式，不是单点）**：`JsonFormatter` 对**每条日志的整个 payload** 过 `redact_mapping`，因此

- P4 三维预算里的 token 维度写进日志后**全是 `[REDACTED]`**，预算耗尽时无法归因
- P7 的 LLM 调用观测（ARCHITECTURE §11 要展示 `1.2k in / 0.4k out, ttft 380ms`）整条失效
- ROADMAP §9 专门强调 `reasoning_tokens` **必须计入预算** —— 恰好属于最需要看得见的那类字段

这正是 `redaction.py` 自己警告过的"误伤业务数据反而降低日志可用性"，只是当时只想到财务字段
（`test_does_not_flag_business_keys` 列的是 `metric_code` / `scope` / `period_end` / `revenue`），
**没人想到 LLM token 计数**。

**建议改法**：把"子串匹配"升级为"**分词后精确词匹配 ＋ 保留少量复合词**"。

- 词边界取非字母数字（`_` / `-` / `.`）
- 保留复合词的子串匹配：`api_key` / `apikey` / `private_key` / `access_key` / `passwd` 等
- 判定：词集合命中敏感词，**或**整串命中复合词

效果对照（这是判断方案对错的验金石）：

| 键名 | 现行为 | 改后应为 |
|---|---|---|
| `tokens_in`、`max_tokens`、`output_tokens` | 脱敏（误伤） | **不脱敏** |
| `openai_token_v2`、`access_token`、`llm_api_key` | 脱敏 | **仍脱敏**（现有测试一条都不用改） |

**需要考虑的取舍**：这会略微收窄覆盖面 —— `accesstoken`（无分隔符写法）不再命中。
若要维持 fail-closed，可反向做：保留子串匹配 + 加一张 LLM 用量字段的**显式豁免表**。
两条路都可行，差别只是"默认值站在哪一边"，**属于需要拍板的设计取舍，不只是改代码**。

**回归测试建议**：在 `test_redaction.py::test_does_not_flag_business_keys` 里补 LLM 用量键，
并新增一条 `test_sensitive_key_word_boundary`，把上表两行固化成断言。

---

## 3. R-02 `AppError.message` / `HTTPException.detail` 进响应体时没过脱敏

**现象**：异常处理器只对 `details` 过 `redact_mapping`，**`message` 原样出去**。
位置：`app/api/middleware/errors.py` 的 `message=exc.message`（AppError 分支）与 `message=exc.detail`（HTTPException 分支）。

**实测证据**

```python
raise AppError(
    "连接 postgresql+asyncpg://fintrace:sup3rs3cret@db.internal:5432/fintrace 失败",
    code=ErrorCode.DB_ERROR,
)
```

```text
响应体 -> {"code":"INF_2002","message":"连接 postgresql+asyncpg://fintrace:sup3rs3cret@db.internal:5432/fintrace 失败", ...}
日志侧 -> 连接 postgresql+asyncpg://fintrace:[REDACTED]@db.internal:5432/fintrace 失败
```

同一个字符串：**日志侧被脱敏，响应侧原样回显** → 密码泄露给调用方。

**影响**：范围窄但性质严重 —— 这是"日志与响应全量脱敏"这条安全承诺的缺口。
更值得注意的是缺口形态：防线做了两层（键名 + 值模式），却只挂在**日志出口**上，
响应出口仅覆盖了 `details`。任何把 DSN / 连接串写进 `AppError` message 的代码（本地排障时非常自然）
都会直接把凭据交给调用方。

**附带同源缺口**：`app/observability/sse.py` 的 `format_sse` 也**没有**过脱敏。
P4 开始用 SSE 推节点状态与事件帧时，它将成为第二个未受保护的出口。

**建议改法**：两处 `message` 都改成 `redact_text(...)`；`format_sse` 在拼帧前对 data 过一遍脱敏。
`redact_text` 已经在用且测试完备（`test_redaction.py` 7 条值模式），复用成本近乎为零。

**回归测试建议**：`test_envelope.py` 里新增"AppError message 含 DSN → 响应体不得出现密码"的用例，
仿照现有 `/__test__/boom`（它守的是**未捕获异常**路径，这条守的是 **AppError** 路径，两者不重叠）。

---

## 4. R-03 `config_file` / `storage.data_dir` 是 cwd 相对路径

**现象**：`EnvSettings` 的 `config_file` 默认 `"config.yaml"`，`ConfigManager` 直接用 `Path(path)` 判断存在性
→ **相对当前工作目录**，而不是相对 `backend/`。

**实测证据**（同一个命令，只换 cwd）

```bash
cd <repo>/backend && .venv/Scripts/python.exe -c "..."
cd <repo> && set PYTHONPATH=backend&& backend/.venv/Scripts/python.exe -c "..."
```

```text
CWD=backend     config_path= config.yaml | health.checks.redis.timeout_s = 2.0
CWD=repo_root   config_path= config.yaml | health.checks.redis.timeout_s = None
```

**为什么这条比看起来严重**

1. 文件找不到时 `load_config_file` **静默 `return ConfigFile()`**（全默认值）——不报错、不打日志
2. `create_app` 的 `app_created` 日志里**照样打印** `config_file: config.yaml` → 反向误导：
   排障的人会认为配置已加载
3. 可观测差异是 redis / llm / disk 三项检查超时从 `2 / 5 / 1` 变成 `3 / 3 / 3`，
   属于"改了不生效"里最难联想到配置加载失败的那一类

**根因是意图与实现不符**：`settings.py` 的字段注释写的是"配置文件路径（**相对 backend/ 运行目录**）"，
且同一文件里 `ENV_FILE` 已经为 `.env` 修过完全相同的坑（`test_settings.py::TestEnvFileDiscovery`
还专门加了"切到别的目录也要能读到"的回归测试）。**`.env` 修了，`config.yaml` 漏了。**

**同源问题**：`storage.data_dir: "./var/data"` 也是 cwd 相对 —— 从仓库根启动会在仓库根建出 `var/`。
并且 `make_disk_check` 里有 `path.mkdir(parents=True, exist_ok=True)`，意味着
**一次 `GET /readyz` 会在磁盘上创建目录**（健康检查带写副作用，与 ADR-0005"检查必须只读"的约定相冲突）。

**建议改法**：`ConfigManager` 里把相对路径锚到 `BACKEND_DIR`（绝对路径原样保留），`data_dir` 同理；
`mkdir` 的副作用建议改为"不存在则报 degraded 并提示创建"，把写操作从探针里摘出去。

**回归测试建议**：仿 `TestEnvFileDiscovery` 加一组 `TestConfigFileDiscovery`：
在 tmp 目录写一份 `config.yaml`，切换 cwd 后断言读到的值来自该文件而非默认值。

---

## 5. R-04 `http.request_timeout_s` 是死配置，却已进动态覆盖白名单

**现象**：该键在 `config.yaml` 有值、在 `HttpSection` 有定义、在 `_OVERRIDABLE_EXACT` 有白名单条目 ——
但**全仓没有任何消费者**。

**实测证据**（全仓检索，仅 3 处命中，且全部是"定义/声明"而非"使用"）

```text
app/config/models.py:43      request_timeout_s: float = Field(default=300.0, gt=0)   ← 定义
app/config/manager.py:38     "http.request_timeout_s",                               ← 白名单
config.yaml:33               request_timeout_s: 300.0                                ← 配置值
```

`app/main.py` 的 `_register_middleware` 只装了 CORS 与 TraceId，**没有超时中间件**。

**为什么归到"正确性"而不是"缺功能"**：它被放进了动态覆盖白名单。
这意味着运维可以通过 `dynamic_config` 表把 `http.request_timeout_s` 改成 5，
**并且会看到覆盖生效的日志**（`overrides_applied: ["http.request_timeout_s"]`），
但真实行为毫无变化。这正是本项目自己反复批判的**假安全感** ——
白名单机制存在的意义是"可调与不可调有明确边界"，而这个键在边界内却是个空壳。

**P4 会放大它**：接上 LLM 长调用后，没有超时意味着慢请求会持续占用连接直至连接池耗尽，
表现为"服务整体变慢"而非某个请求失败，排查成本高。

**建议改法**（二选一，都需要显式决定）

1. 落地一个纯 ASGI 超时中间件。**必须在注释里写明两个坑**：
   - SSE 路径要排除，否则会把长连接掐断（P4 的节点状态推送会立刻踩到）
   - 超时响应同样要走统一信封（不能返回裸 504）
2. 或先把它从 `_OVERRIDABLE_EXACT` 摘掉并标注"P4 落地"，让"改了不生效"至少不会以"看起来生效了"的形式出现

**回归测试建议**：若选方案 1，需覆盖"超时返回信封 504"与"SSE 不被掐断"两条。

---

## 6. R-05 全局单例 + lifespan 无差别 `reset_*`：同进程双 app 互拆

**现象**：`create_app()` 用 `set_config(manager)` 覆盖全局单例；
而 lifespan 的 `finally` 无条件调用 `reset_config()` / `reset_redis()` / `reset_llm()` / `dispose_engine()`，
**不判断"当前全局实例是不是我自己的"**。

**实测证据**

```text
构造 app1、app2 后        get_config() 指向 app2（app1 的 handler 会读到 app2 的配置）
关闭 app1 之后            get_config() -> ConfigError: 配置管理器尚未初始化，请先调用 init_config()
app2 的 /meta/ping        -> 500 {"code":"SYS_1007","message":"配置管理器尚未初始化，请先调用 init_config()"}
```

**影响面（诚实界定）**：生产单进程**不触发**；会咬的是"同一用例构造两个 app"的测试、
一次性脚本、以及将来可能的嵌入 / 多实例场景。所以定为 Medium 而非 High。

**两个附带问题**

1. `dispose_engine()` 同理：app1 关闭会连带把 app2 正在用的连接池释放掉，
   表现为 app2 报"数据库引擎尚未初始化" —— 与"连接池坏了"是完全不同的排障方向
2. `reset_config()` 之后 `get_config()` 抛的 `ConfigError` 会被**直接当成对外文案**返回
   （响应体里出现了"请先调用 init_config()"这种内部实现细节）。
   这与 ADR-0007 的降级哲学不一致：可以降级，但对外文案不该暴露内部状态名

**建议改法**：`finally` 里加 owner 判断，例如 `if get_config_or_none() is manager: reset_config()`
（db / redis / llm 同理）。改动很小，但把"谁有权销毁全局状态"这件事说清楚了。

**回归测试建议**：新增一条"构造两个 app、关闭其中一个，另一个仍可用"的用例 ——
这类 bug 单进程跑不出来，只有显式断言才守得住。

---

## 7. R-06 日志脱敏是热路径里最贵的一步（可拿 ~2.8x）

**实测证据**

```text
redact_mapping(12 字段典型日志) = 26.5 us/条    → 1 万条/秒 ≈ 单核 26.5%
redact_text(8 个典型串)  现实现 13.8us  →  预筛版 4.9us      提速 2.8x
```

原因：每个字符串都要跑 7 条正则，而 99% 的串（`ts` / `level` / `logger` / `path` / `client_ip`）
根本不含任何触发字符。

**建议改法**：在 `_VALUE_PATTERNS` 之前加一个**超集预筛**正则，例如
`re.compile(r"sk-|bearer|eyj|://|akia", re.IGNORECASE)`，只做"是否需要真跑替换"的判断、不参与替换。

**安全性论证（这条必须成立才敢加）**：预筛模式必须是所有值模式的**超集** ——
漏掉任何一个字面量就等于该类密钥静默不脱敏。因此新增值模式时**必须同步更新预筛模式**，
建议在 `_VALUE_PATTERNS` 上方写明这条耦合关系，并加一条"每个值模式的样例都能通过预筛"的自检用例
（仿 `tests/test_secrets.py` 的扫描器自检思路）。

**优先级说明**：定为 Low。当前访问日志只记 TTFB 且探针路径已跳过，真实量级远低于 1 万条/秒，
**现在不改完全没问题**；记录在此是为了避免 P7 上量后当成"莫名其妙的 CPU 开销"去查。

---

## 8. R-07 质量门存在范围缺口，对外数字与实测漂移

**范围缺口（这才是问题本体）**

`make lint` 的定义是 `ruff check app tests`。但 ruff 自己的配置写着
`extend-exclude = ["migrations/versions"]` —— **特意只排除 `versions/`，说明本意是要把 `migrations/` 纳入检查的**。
两者矛盾，后果是实测可见的：

```text
cd backend && ruff check app tests   → All checks passed!
cd backend && ruff check .           → Found 2 errors（RUF100，migrations/env.py:33 / 34）
```

那两处 `# noqa: E402` 是**无效指令**（ruff 对 `sys.path` 修改之后的 import 有豁免），
因为 `migrations/` 从未被 lint 过，所以一直没人发现。
`scripts/`（仓库根）更彻底：从 `backend/` 下连路径都引用不到（`ruff check scripts` → E902）；
实测纳入会报 **57 处**（其中 52 处 `T201 print`、1 处 `S105`），说明排除它**可能是刻意的**
—— 但刻意排除与"漏在门之外"在结果上没有区别，**区别只在有没有写明理由**。

**数字漂移**（同一台机器上实测，2026-09-18）

| 质量门 | README 声明 | 实测 |
|---|---|---|
| Ruff | 通过 | ✅ `ruff check app tests` → All checks passed（范围不含 `migrations/`、`scripts/`） |
| mypy | 54 文件 0 错误 | ✅ 0 错误，但为 **56 source files** |
| 单元测试 | 178 passed | ✅ **208 passed**（`--collect-only` 按文件加总一致：23+12+35+28+10+6+14+22+11+24+9+14） |
| 覆盖率 | 84% | ✅ **89%**（1363 stmts / 146 missed） |

另有 [ADR-0004](../adr/0004-three-layer-configuration.md) 的"实测验证"写着
`test_settings.py`（15 用例），实测为 **24**（同节的 `test_config.py` 23 ✓、`test_envelope.py` 12 ✓ 均准确）。

**一处死配置**：`pyproject.toml` 的 `[[tool.mypy.overrides]] module = ["redis.*"]` 从未生效 ——
mypy 自己会报 `unused section(s): module = ['redis.*']`，因为 redis 是通过 `importlib` 动态导入的，
mypy 根本看不到 `redis.*` 的 import 语句。（属 P0 的动态导入取舍带来的附属物。）

**为什么值得单列一条**：README 的质量门表是**唯一对外口径**。
数字漂移本身不伤人，但它让"我验证过"这件事变得不可信 —— 与 ROADMAP §9 的教训同源。
建议：① `lint` 目标补上 `migrations`（顺手删掉那两处无效 `noqa`）；
② `scripts/` 若要纳入，用显式 `per-file-ignores` 放行 `T201`/`S105` 并写明"脚本是给人看的 CLI"；
③ 这些数字改为**由命令产生**（`--collect-only` 加总 / `--cov` 的 TOTAL 行），而不是手写进文档；
④ `redis.*` override 要么删掉，要么把动态导入改为带 `TYPE_CHECKING` 的静态导入。

---

## 9. R-08 仓库密钥防线漏检连字符型密钥（`sk-proj-` 形式）

**现象**：两道防线对"什么是密钥"的定义不一致，而**仓库防线更窄**。

| 防线 | 位置 | 模式 |
|---|---|---|
| 日志 / 响应脱敏 | `app/observability/redaction.py` | `sk-[A-Za-z0-9_\-]{8,}` —— **允许**连字符与下划线 |
| 仓库密钥扫描 | `tests/test_secrets.py` | `sk-[A-Za-z0-9]{20,}` —— **不允许**连字符 |

**实测证据**

```text
sk-proj-<32 位随机>   → 仓库防线检出：[]（空）      脱敏层输出：key=[REDACTED]
sk-<32 位随机>        → 仓库防线检出：1 条
```

也就是说：**同一个字符串，脱敏层认为它是密钥（正确打码），仓库防线认为它不是（放行）。**

**影响**：OpenAI 现行的 `sk-proj-…` / `sk-svcacct-…` 等格式天然带连字符。
一旦这类真实密钥被粘贴进任何受 Git 跟踪的文件，扫描器**一个字符都不会报**；
而它在日志里会被正常打码 —— 于是"脱敏工作正常"会给人一种**防线整体有效**的错觉。
这正是 ROADMAP §9 记录的"检查退化成恒真空断言"的第二次出现，
而且发生在本项目**唯一有过真实事故**的那道防线上（见 ROADMAP §9「密钥防线的一次真实事故」）。

**旁证**：`scripts/smoke.py` 的样本值（形如 `` `sk-` + `super-secret-value-…` ``）含连字符 ——
连 ruff 的 `S105` 都报了它，仓库防线却看不见（这也再次印证 R-07 的范围缺口）。

> R-08 修复记录：该样本已按建议 2 改名为 `sk-fixture-super-secret-value-0123456789`。
> 原文里的旧值不再逐字引用 —— 统一后的扫描模式（连字符 + 最短 8 位）会把它
> 当成疑似真实密钥扫出来，这本身就是修复生效的一个旁证。

**建议**（三条一起做才闭环）

1. **统一两层对密钥形态的定义**：抽成一处常量供 `redaction.py` 与 `test_secrets.py` 共用，
   把连字符/下划线纳入（同时把"最少 20 位"这个数量级差异也一并讨论清楚）
2. 假阳性继续由既有的 **fixture 约定**抑制，并把 `smoke.py` 的样本改成 `sk-fixture…` 前缀
   （它本就该遵守项目自己的约定，只是没人拦它）
3. **给扫描器补自检用例**：断言 `sk-proj-` 型样本能被检出、`sk-fixture…` 不被误报 ——
   即"给检查加自检"这条做法的第二次应用（第一次见 `tests/test_secrets.py` 的自检用例）

**不要**用放宽 `PLACEHOLDER_HINTS` 的方式提高召回：那会让 `.env.example` 之类误报，
而文件里已经写明"检查报假警的结局通常是把整条检查注释掉，比不检查更糟"。

---

## 10. 明确"不要优化"的三处（避免后续误改）

| 事项 | 结论 |
|---|---|
| `ConfigManager.get()` 每次 `model_dump` | 实测 **4.5 us/次**，足够便宜。**不要加缓存** —— 别为不存在的问题引入缓存失效这一整类 bug |
| `EnvelopeAPIRoute` 用 `__pydantic_generic_metadata__` 而非 `get_origin` | 写法正确（pydantic v2 的泛型下标产出的是新类，不是 typing 别名），且 `test_envelope.py` 有回归测试守住。**别动** |
| 健康检查 `gather` + `wait_for` + 异常归一 + `SKIPPED ≠ OK` | 结构恰当。超时兜底与失败原因分类（超时 / 异常 / 明确失败）都对 |

---

## 11. 小题清单（顺手可改，非必须）

| 事项 | 说明 |
|---|---|
| `envelope.py` docstring 死链 | 指向 `tests/test_route_contract.py`（**不存在**）；真实守卫是 `tests/test_envelope.py::test_all_business_routes_use_envelope_route`（存在）。守卫在、文档错 |
| `overridable_keys()` 清单不完整 | 只返回精确表，漏掉 `health.checks.*.*`（实测 `is_overridable('health.checks.redis.critical') == True`）→ `/api/v1/meta/config` 报出的 `overridable_keys` 是**不完整清单**。排障接口给错信息比不给更糟 |
| 404 / 405 对外文案是英文 | Starlette 的 `"Not Found"` 覆盖了 `default_message(SYS_1002)` 的中文，破坏了"对外文案统一"的目标 |
| `access_log_skip_paths` 是精确匹配 | `/healthz/error-codes` 会进访问日志；以后加 `/readyz/deep` 之类也要记得同步。改前缀匹配更省心 |
| coverage `omit = ["app/main.py"]` | 与文件内已有的 `# pragma: no cover` 重复，等于把**中间件顺序 / lifespan 顺序**这段最关键的装配逻辑排除在覆盖率之外。建议删掉 omit 只留 pragma（顺带让 84% 这个数字更诚实） |
| `ruff>=0.5` 与 pre-commit `v0.6.9` 不同源 | 本地与钩子可能给出不同结论，建议对齐版本 |
| `S101` 是**全局** ignore | 注释理由是"测试里用 assert 正常"，但生产代码有 3 处 assert 因此不受管辖。若哪天改成 `per-file-ignores`，这三处要一并换掉 |

---

## 12. 两条前瞻风险（建议在对应阶段开工前处理）

1. **P3 的主路径在本地 / CI 上验证不了**
   ROADMAP 决定"优先用 PG 侧 `pg_jieba` 分词"，但本地镜像是 `pgvector/pgvector:pg16`，
   且 `infra/postgres/init/00-extensions.sql` 只创建 `vector` + `pg_trgm` —— **`pg_jieba` 只在目标服务器存在**。
   → 建议 P3 开工前补镜像，或把"应用层 jieba"从回退方案升为默认、`pg_jieba` 降为可选优化。

2. **`refresh(with_db=True)` 会在 DB 抖动时清空已有 overrides**
   链路：`fetch_active_overrides` 降级返回 `{}` → `apply_overrides({})` → `_effective` 回落到静态配置。
   启动期无所谓（本来就没有覆盖），但 **P7 自动热重载上线后，"一次 DB 抖动 = 运行时调参静默回退"**。
   ADR-0007 目前把"读取失败返回空 dict"记为预期行为，建议 P7 前改为"保留 last known good"。

---

## 13. 本次审查的复现方式汇总

所有结论均可用下列命令独立复现（`backend/` 目录下执行，均不需要外部依赖）：

```bash
# R-01 脱敏误伤
.venv/Scripts/python.exe -c "from app.observability.redaction import redact_mapping; print(redact_mapping({'tokens_in':1200,'max_tokens':4096}))"

# R-03 cwd 相对路径（换 cwd 对比同一命令的输出）
.venv/Scripts/python.exe -c "from app.config.manager import ConfigManager; from app.config.settings import EnvSettings; print(ConfigManager(EnvSettings()).get('health.checks.redis.timeout_s'))"

# R-06 脱敏开销
.venv/Scripts/python.exe -c "import timeit; from app.observability.redaction import redact_mapping; p={'ts':'x','level':'INFO','message':'request','trace_id':'a'*32,'http_path':'/x','duration_ms':1.0}; n=20000; print(timeit.timeit(lambda: redact_mapping(p), number=n)/n*1e6, 'us/条')"

# R-07 质量门范围（两条命令的差异就是缺口）
.venv/Scripts/python.exe -m ruff check app tests   # → All checks passed!
.venv/Scripts/python.exe -m ruff check .           # → Found 2 errors（migrations/env.py 的无效 noqa）

# R-08 两道防线对同一个字符串的判断
# 注意：样本按 test_secrets.py 的自家约定"在运行时拼接"，避免文件里出现完整密钥字面量
.venv/Scripts/python.exe -c "from tests.test_secrets import find_secrets_in; from app.observability.redaction import redact_text; k='sk-'+'proj-'+'A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6'; print('仓库防线检出:', find_secrets_in(k)); print('脱敏层输出:', redact_text('key='+k))"
```

R-02 / R-05 需要在测试 app 中注入路由并观察响应，方法同 `tests/conftest.py` 的 `build_app()`。
（本次审查使用的临时探针脚本**已删除**，未在仓库留下任何文件。）

---

## 14. 优先级建议

| 顺序 | 项 | 理由 |
|---|---|---|
| 1 | R-02、R-08 | 两条都是安全承诺的真实缺口，且都被"看起来在工作"掩盖（响应侧脱敏 / 仓库密钥扫描）。R-08 更发生在**唯一出过真实事故**的那道防线上 |
| 2 | R-01 | 现在改最便宜 —— P4 一旦按 token 计量上线，日志里就什么都看不见了；改动小、可用测试固化 |
| 3 | R-03 | 属于"改了不生效"的静默失效；`.env` 已有现成修法与测试范式可直接照搬 |
| 4 | R-07 | 质量门口径问题：范围补上 `migrations`、数字改为命令产生。越早做，后续各阶段的"验收结论"越可信 |
| 5 | R-04、R-05 | 机制收尾。R-04 需显式决定"落地还是摘掉白名单"，R-05 是纯防御性加固 |
| 6 | R-06 | 纯收益，当前量级下不改没有问题 |
