"""脱敏测试。

这是安全相关模块，测试要覆盖"该盖的盖住"和"不该盖的别乱盖"两个方向。
只测前者会导致实现越来越激进，最后把正常业务数据也打上马赛克，
日志失去可用性 —— 那等于把安全做成了可用性的对立面。
"""

from __future__ import annotations

from typing import ClassVar

from app.observability.redaction import (
    REDACTED,
    is_sensitive_key,
    redact_mapping,
    redact_text,
    redact_value,
)


class TestSensitiveKeys:
    def test_detects_common_secret_keys(self):
        for key in (
            "password",
            "passwd",
            "api_key",
            "apikey",
            "secret",
            "token",
            "access_token",
            "refresh_token",
            "authorization",
            "credential",
            "private_key",
            "access_key",
            "cookie",
        ):
            assert is_sensitive_key(key), key

    def test_case_insensitive(self):
        assert is_sensitive_key("API_KEY")
        assert is_sensitive_key("PassWord")

    def test_substring_match_covers_variants(self):
        # 覆盖 llm_api_key / my_token_v2 这类变体，避免维护无穷的精确名单
        assert is_sensitive_key("llm_api_key")
        assert is_sensitive_key("openai_token_v2")

    def test_does_not_flag_business_keys(self):
        """口径、指标名这类业务字段绝不能被误伤。

        财报项目里 scope / metric_code / period_type 是最高频的日志字段，
        一旦被脱敏，排障时最关键的信息就没了。

        LLM 用量字段（复数 tokens）同样不能被误伤：它们是被"裸 token 子串
        匹配"吃掉过的真实字段，见 test_sensitive_key_word_boundary。
        """
        for key in (
            "metric_code",
            "scope",
            "period_type",
            "period_end",
            "value_num",
            "page_no",
            "table_id",
            "trace_id",
            "run_id",
            "revenue",
            # LLM 用量与预算维度（P4/P7 观测的核心字段）
            "prompt_tokens",
            "completion_tokens",
            "output_tokens",
            "reasoning_tokens",
            "total_tokens",
            "max_tokens",
            "tokens_in",
            "tokens_out",
        ):
            assert not is_sensitive_key(key), key

    def test_sensitive_key_word_boundary(self):
        """R-01 的验金石：分词整词匹配 + 复合词保留。

        左列是曾经被静默吃掉的 LLM 计量字段（裸 `token` 子串匹配的代价），
        右列是必须继续盖住的凭证类键名。两侧都钉死，避免以后为了修一边
        把另一边改坏 —— 这正是这次改动最容易走偏的地方。
        """
        # 不该脱敏：tokens 是"计量"而不是"凭证"
        for key in ("tokens_in", "max_tokens", "output_tokens", "reasoning_tokens"):
            assert not is_sensitive_key(key), f"{key} 是计量字段，不该被脱敏"

        # 必须脱敏：单数 token / 无分隔符 / 复合词
        for key in ("openai_token_v2", "access_token", "llm_api_key", "accesstoken", "token"):
            assert is_sensitive_key(key), f"{key} 是凭证类键名，必须脱敏"

    def test_camel_case_variants_are_detected(self):
        """camelCase 写法必须命中（先归一化再匹配）。

        归一化是分词匹配的前提：`secretKey` 不归一化就只是一个词
        （secretkey），既匹配不到整词 secret，也匹配不到复合词 secret_key。
        """
        for key in ("secretKey", "apiKey", "accessToken", "refreshToken", "clientSecret"):
            assert is_sensitive_key(key), key

    def test_singular_token_keys_stay_sensitive_by_design(self):
        """单数 token 打头的计量字段仍按敏感处理 —— 这是刻意的 fail-closed。

        单数的 token 与凭证无法靠键名区分（access_token / my_token 都是单数），
        所以宁可多盖一点。LLM 用量字段请用复数命名（prompt_tokens 等）。
        把这条钉住是为了说明"它不是漏改"，避免后人当 bug 顺手放松规则。
        """
        assert is_sensitive_key("token_count")
        assert is_sensitive_key("token_budget")

    def test_key_hints_cover_every_sensitive_pattern(self):
        """键名快筛（`_KEY_HINTS`）必须是敏感词/复合词的超集。

        快筛是为了让绝大多数键名在做归一化与切词之前就返回（R-06 的性能优化）。
        它一旦漏掉某个片段，那一类**键名**就会静默不脱敏 —— 与值模式预筛同样的
        风险。所以这里逐个验证：每个敏感词/复合词都必须含有至少一个快筛片段。

        新增敏感词时如果忘了同步快筛，这条会立刻失败（而不是等某个密钥进了日志
        才发现）。
        """
        from app.observability.redaction import (
            _KEY_HINTS,
            _SENSITIVE_COMPOUNDS,
            _SENSITIVE_WORDS,
        )

        for pattern in sorted(_SENSITIVE_WORDS | set(_SENSITIVE_COMPOUNDS)):
            assert any(hint in pattern for hint in _KEY_HINTS), (
                f"快筛片段覆盖不到 {pattern!r}：该类键名会静默不脱敏，"
                "请在 redaction.py 的 _KEY_HINTS 里补一个片段"
            )


class TestRedactText:
    def test_redacts_openai_style_key(self):
        out = redact_text("key=sk-fixtureA1b2C3d4E5f6G7h8 end")
        assert "sk-fixtureA1b2C3d4E5f6G7h8" not in out
        assert REDACTED in out

    def test_redacts_bearer_token_but_keeps_scheme(self):
        out = redact_text("Authorization: Bearer eyJhbGciOi.payload.sig")
        assert "Bearer" in out
        assert "eyJhbGciOi" not in out

    def test_redacts_jwt(self):
        jwt = (
            "eyJhbGciOiJIUzI1NiJ9"
            ".eyJzdWIiOiIxMjM0NTY3ODkwIn0"
            ".dBjftJeZ4CVPmB92K27uhbUJU1p1r_wW1gFWFOEjXk"
        )
        assert jwt not in redact_text(f"token={jwt}")

    def test_redacts_password_in_postgres_dsn_but_keeps_host(self):
        out = redact_text("postgresql+asyncpg://fintrace:sup3rs3cret@db.internal:5432/fintrace")
        assert "sup3rs3cret" not in out
        # 主机与库名要保留 —— 排障时需要知道连的是哪个库
        assert "db.internal" in out
        assert "fintrace" in out

    def test_redacts_password_in_redis_dsn(self):
        out = redact_text("redis://:r3dispass@cache.internal:6379/0")
        assert "r3dispass" not in out
        assert "cache.internal" in out

    def test_redacts_aws_access_key_id(self):
        assert "AKIAIOSFODNN7EXAMPLE" not in redact_text("aws=AKIAIOSFODNN7EXAMPLE")

    def test_keeps_ordinary_numbers_and_text(self):
        """普通数字绝不能被误改 —— 本项目全是数字，误伤等于日志报废。"""
        text = "2023年营业收入 1,234,567 千元，同比增长 12.3%"
        assert redact_text(text) == text


class TestRedactValue:
    def test_redacts_nested_dict(self):
        payload = {
            "service": "fintrace",
            "db": {"host": "db.internal", "password": "sup3rs3cret"},
            "keys": ["sk-fixtureA1b2C3d4E5f6G7h8"],
        }
        out = redact_value(payload)

        assert out["service"] == "fintrace"
        assert out["db"]["host"] == "db.internal"
        assert out["db"]["password"] == REDACTED
        assert out["keys"][0] == REDACTED

    def test_preserves_non_string_scalars(self):
        """类型不能被破坏：数字/布尔/None 要原样保留。

        否则下游按类型做判断的代码会静默走错分支。
        """
        assert redact_value(42) == 42
        assert redact_value(3.14) == 3.14
        assert redact_value(True) is True
        assert redact_value(None) is None

    def test_secret_str_like_object_is_redacted(self):
        class FakeSecret:
            def get_secret_value(self) -> str:
                return "sup3rs3cret"

        assert redact_value(FakeSecret()) == REDACTED

    def test_depth_limit_prevents_infinite_recursion(self):
        """循环引用/超深结构不能把日志格式化器拖死。"""
        node: dict[str, object] = {"name": "root"}
        node["self"] = node  # 循环引用
        out = redact_value(node, max_depth=3)
        assert isinstance(out, dict)

    def test_does_not_mutate_input(self):
        original = {"password": "sup3rs3cret", "host": "db"}
        snapshot = dict(original)
        redact_value(original)
        assert original == snapshot, "脱敏不能就地修改入参"


class TestRedactMapping:
    def test_returns_plain_dict(self):
        out = redact_mapping({"a": 1, "token": "t"})
        assert isinstance(out, dict)
        assert out["token"] == REDACTED
        assert out["a"] == 1


class TestContainerKeysAreRecursedNotNuked:
    """回归测试：敏感键的值是容器时，必须递归而不是把整棵子树抹掉。

    这是实际踩到的坑：给 /meta/config 的响应做兜底脱敏时，payload 里有一个
    叫 `secrets` 的节点。因为 "secrets" 含敏感词 "secret"，键名规则把整块
    替换成了字符串 "[REDACTED]"，导致 ConfigSnapshot 校验失败（期望 dict
    却拿到 str），排障接口直接 500 —— 而 config 快照恰恰是出事时最需要的接口。

    正确语义：键名只用来判断**叶子值**要不要盖；容器继续递归，
    里面的标量各自过一遍键名 + 值模式两道检查。
    """

    def test_dict_under_sensitive_key_is_recursed(self) -> None:
        payload = {"secrets": {"host": "db.internal", "password": "sup3rs3cret"}}
        out = redact_value(payload)

        assert isinstance(out["secrets"], dict), "容器不应被整体替换为字符串"
        assert out["secrets"]["host"] == "db.internal"
        assert out["secrets"]["password"] == REDACTED

    def test_list_under_sensitive_key_is_recursed(self) -> None:
        payload = {"credentials": ["plain", "sk-fixtureA1b2C3d4E5f6G7h8"]}
        out = redact_value(payload)

        assert isinstance(out["credentials"], list)
        assert out["credentials"][0] == REDACTED
        # 值级模式是容器递归之后的安全兜底
        assert out["credentials"][1] == REDACTED

    def test_scalar_under_sensitive_key_is_still_fully_redacted(self) -> None:
        """标量仍整值替换 —— 回归不能因为上面的改动放松了真正的保护。"""
        payload = {"api_key": "sk-fixtureA1b2C3d4E5f6G7h8", "password": "hunter2"}
        out = redact_value(payload)

        assert out["api_key"] == REDACTED
        assert out["password"] == REDACTED

    def test_deeply_nested_secret_is_still_caught(self) -> None:
        """递归不能因为层级深就漏掉：容器套容器里的密码依然要被盖住。"""
        payload = {"integrations": {"llm": {"creds": {"password": "hunter2"}}}}
        out = redact_value(payload)

        assert out["integrations"]["llm"]["creds"]["password"] == REDACTED

    def test_config_snapshot_shape_survives_redaction(self) -> None:
        """真实场景：配置快照过一遍脱敏后，结构必须保持可校验。

        结构被改动会让 pydantic 校验失败 → 排障接口 500，
        而那正是最需要它可用的时候。
        """
        snapshot = {
            "env": "local",
            "integrations": {
                "database": {
                    "url": "postgresql+asyncpg://u:pw@h:5432/db",
                    "pool_size": 10,
                },
                "llm": {"model": "gpt-4o-mini", "key_state": "missing"},
            },
        }
        out = redact_value(snapshot)

        assert out["env"] == "local"
        assert out["integrations"]["database"]["pool_size"] == 10
        assert out["integrations"]["llm"]["key_state"] == "missing"
        # DSN 的密码被值级模式盖住，主机与库名保留（排障要知道连的是哪个库）
        assert "pw" not in out["integrations"]["database"]["url"]
        assert "h:5432/db" in out["integrations"]["database"]["url"]


class TestValuePatternsCoveredByPrescan:
    """R-06 的安全前提：预筛必须是所有值模式的**超集**。

    预筛（`_VALUE_SCAN_HINT`）只是为了让不含触发字符的字符串跳过 7 条正则，
    但它一旦漏掉某个值模式的字面量，那一类密钥就会**静默**不脱敏 ——
    测试全绿、日志看起来正常，属于最危险的一种退化。

    所以这里做两件事：
    1. 每个值模式都必须至少有一个样例命中它 —— 新增模式却不加样例会直接失败；
    2. 每个样例都必须被预筛命中 —— 加了模式忘了改预筛也会失败。
    样例按"形态"命名而不是按索引对齐，这样合并/拆分模式时不会产生假失败。
    """

    SAMPLES: ClassVar[dict[str, str]] = {
        # SECRET_SHAPE_RE 覆盖两种形态，两种都要有样例
        "openai_sk": "key=sk-fixtureA1b2C3d4E5f6G7h8",
        "openai_sk_proj": "key=sk-proj-fixtureA1b2C3d4E5f6G7h8",
        "aws_akia": "aws=AKIAIOSFODNN7EXAMPLE",
        "bearer": "Authorization: Bearer eyJhbGciOi.payload.sig",
        "jwt": (
            "eyJhbGciOiJIUzI1NiJ9"
            ".eyJzdWIiOiIxMjM0NTY3ODkwIn0"
            ".dBjftJeZ4CVPmB92K27uhbUJU1p1r_wW1gFWFOEjXk"
        ),
        "postgres_dsn": "postgresql+asyncpg://fintrace:sup3rs3cret@db.internal:5432/fintrace",
        "redis_dsn": "redis://:r3dispass@cache.internal:6379/0",
    }

    def test_every_pattern_has_at_least_one_sample(self):
        from app.observability.redaction import _VALUE_PATTERNS

        unmatched = [
            index
            for index, (pattern, _replacement) in enumerate(_VALUE_PATTERNS)
            if not any(pattern.search(sample) for sample in self.SAMPLES.values())
        ]
        assert unmatched == [], (
            f"值模式 {unmatched} 没有任何样例命中：新增/修改值模式时必须补一个样例，"
            "否则这一类的预筛覆盖无法被验证"
        )

    def test_every_sample_passes_prescan(self):
        from app.observability.redaction import _VALUE_PATTERNS, _VALUE_SCAN_HINT

        for label, sample in self.SAMPLES.items():
            assert any(p.search(sample) for p, _ in _VALUE_PATTERNS), (
                f"样例 {label!r} 与任何值模式都不匹配，样例写错了"
            )
            assert _VALUE_SCAN_HINT.search(sample), (
                f"预筛漏掉了 {label} 的字面量：该类密钥会静默不脱敏。"
                "请同步更新 redaction.py 的 _VALUE_SCAN_HINT"
            )

    def test_prescan_does_not_change_redaction_result(self):
        """预筛只做过滤，不能改变结果：每类密钥依旧被真的替换掉。"""
        for label, sample in self.SAMPLES.items():
            out = redact_text(sample)
            assert out != sample, f"预筛把本该脱敏的串放行了：{label}"
            assert REDACTED in out

    def test_fast_path_only_skips_strings_without_trigger_chars(self):
        """反向确认：普通字符串走快路径且结果不变（否则预筛就是纯风险）。"""
        plain = "2023年营业收入 1,234,567 千元，同比增长 12.3%"
        assert redact_text(plain) == plain
        # 含触发字符但不匹配任何模式的串，仍必须原样返回（预筛不参与替换）
        nearly = "sk-"
        assert redact_text(nearly) == nearly
