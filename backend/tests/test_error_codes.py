"""错误码表一致性测试。

错误码是跨前后端的契约，任何缺口（有码无文案、有码无状态）都会在
运行时才暴露。这里把"三表齐全 + 全局唯一"变成可执行的断言。
"""

from __future__ import annotations

import pytest

from app.errors import (
    ConfigError,
    DatabaseError,
    DatabaseUnavailableError,
    EmbeddingError,
    EmbeddingUnavailableError,
    ErrorCode,
    InternalInvariantError,
    LLMError,
    LLMUnavailableError,
    NotFoundError,
    RedisUnavailableError,
    RerankError,
    RerankUnavailableError,
    RetrievalBudgetExhaustedError,
    StorageError,
    ValidationError,
    default_message,
    http_status_for,
)
from app.errors.codes import _DEFAULT_MESSAGES, _HTTP_STATUS


def test_every_code_has_message_and_status():
    for code in ErrorCode:
        assert default_message(code), code
        assert 100 <= http_status_for(code) <= 599, code


def test_code_values_are_unique():
    """值重复会让"按码路由"的前端逻辑静默出错。"""
    values = [c.value for c in ErrorCode]
    assert len(values) == len(set(values))


def test_category_prefix_is_parseable():
    """前 3 字符是类别，路由器依赖它做重试/提示策略分流。"""
    for code in ErrorCode:
        assert code.category in {"OK", "SYS", "INF", "DOC", "RUN", "GATE"}, code


def test_categories_match_documented_segments():
    """分段规则：SYS_1xxx / INF_2xxx / DOC_3xxx / RUN_4xxx / GATE_5xxx。

    这条断言防止有人随手加一个 SYS_2000 —— 那会让"按类别分流"失效。
    """
    expected_segment = {"SYS": "1", "INF": "2", "DOC": "3", "RUN": "4", "GATE": "5"}
    for code in ErrorCode:
        if code is ErrorCode.OK:
            continue
        prefix, number = code.value.split("_", 1)
        assert number.startswith(expected_segment[prefix]), f"{code.value} 段号不符合约定"


def test_infrastructure_codes_are_5xx_retryable_semantics():
    """基础设施不可用统一 503：调用方语义是"稍后重试"，不是"你请求错了"。"""
    assert http_status_for(ErrorCode.DB_UNAVAILABLE) == 503
    assert http_status_for(ErrorCode.REDIS_UNAVAILABLE) == 503
    assert http_status_for(ErrorCode.LLM_UNAVAILABLE) == 503
    assert http_status_for(ErrorCode.EMBEDDING_UNAVAILABLE) == 503


def test_embedding_failures_are_classified():
    """向量化的两类失败必须可区分（ADR-0019）：

    - 服务不可达/限流/超时 → 可重试（换时间点大概率就好）；
    - 契约不符（维度/条数/JSON） → 不可重试，重试一百次也是同一个结果，
      而且"维度对了、模型换错了"会静默污染检索质量，必须立刻失败让人去查配置。
    """
    from app.errors import EmbeddingError, EmbeddingUnavailableError

    assert EmbeddingUnavailableError.retryable is True
    assert EmbeddingError.retryable is False
    assert http_status_for(ErrorCode.EMBEDDING_ERROR) == 502


def test_rerank_failures_are_classified():
    """重排与向量化同构的两类失败（ADR-0020）：

    - 服务不可达/限流/超时 → 可重试；
    - 契约不符（条数/index 越界/NaN） → 不可重试，而且 index 错位的后果是
      调用方按错误下标取到别的候选 —— 静默错，必须立刻失败。
    与 embedding 分开成码：故障域不同（限流额度/模型可用性各自独立），
    合并成一个码会让"挂的是向量化还是重排"在监控上无法区分。
    """
    from app.errors import RerankError, RerankUnavailableError

    assert RerankUnavailableError.retryable is True
    assert RerankError.retryable is False
    assert http_status_for(ErrorCode.RERANK_ERROR) == 502
    assert http_status_for(ErrorCode.RERANK_UNAVAILABLE) == 503


def test_client_errors_are_4xx():
    assert http_status_for(ErrorCode.VALIDATION_ERROR) == 422
    assert http_status_for(ErrorCode.NOT_FOUND) == 404
    assert http_status_for(ErrorCode.DOCUMENT_NOT_FOUND) == 404
    assert http_status_for(ErrorCode.RUN_NOT_FOUND) == 404
    assert http_status_for(ErrorCode.RATE_LIMITED) == 429


def test_error_code_tables_have_no_orphans():
    """反向检查：表里不能有枚举之外的键（删除枚举值后忘了清表）。"""
    assert set(_DEFAULT_MESSAGES) == set(ErrorCode)
    assert set(_HTTP_STATUS) == set(ErrorCode)


def test_app_error_carries_code_and_status():
    from app.errors import ConfigError, RunNotFoundError

    exc = RunNotFoundError("任务不存在", details={"run_id": "r1"})
    assert exc.error_code is ErrorCode.RUN_NOT_FOUND
    assert exc.http_status_value == 404
    assert str(exc).startswith("[RUN_4001]")
    assert exc.to_public_dict()["details"] == {"run_id": "r1"}

    config_exc = ConfigError("配置缺失")
    assert config_exc.http_status_value == 500


def test_app_error_defaults_to_code_message():
    from app.errors import DocumentParseError

    exc = DocumentParseError()
    assert exc.message == default_message(ErrorCode.DOCUMENT_PARSE_FAILED)


def test_retryable_flag_matches_semantics():
    """retryable 会被上层的重试策略消费，标错会导致无意义重试或该重试却不重试。"""
    from app.errors import (
        DatabaseError,
        DatabaseUnavailableError,
        LLMUnavailableError,
        RateLimitedError,
        RedisUnavailableError,
        StorageError,
        ValidationError,
    )

    assert RateLimitedError.retryable is True
    assert DatabaseUnavailableError.retryable is True
    assert RedisUnavailableError.retryable is True
    assert LLMUnavailableError.retryable is True
    # 参数错误重试没有意义
    assert ValidationError.retryable is False
    # 存储错误多为权限/空间问题，重试无用
    assert StorageError.retryable is False
    assert DatabaseError.retryable is False


@pytest.mark.parametrize("code", list(ErrorCode))
def test_error_code_is_str_serializable(code: ErrorCode) -> None:
    """StrEnum 必须能直接进 JSON，否则信封序列化会挂。"""
    import json

    assert json.loads(json.dumps({"code": code}))["code"] == code.value


class TestRetryableSemantics:
    """`retryable` 决定调用方"重试还是修请求"，必须逐码正确。

    `InfraError` 的类默认是 `True`，所以每个"契约类"错误都要显式覆盖成
    `False`。实测曾漏掉 `LLMError`（INF_2005）：它继承到 `True`，于是"请求被
    拒绝 / 响应结构不对"被按"稍后重试"处理——重试一百次是同一个坏响应，
    白烧额度还把真实故障掩盖成网络抖动。这张表就是防再漏。
    """

    def test_contract_errors_are_not_retryable(self) -> None:
        # "能连上但结果不可用"：重试不会变好
        for cls in (DatabaseError, EmbeddingError, LLMError, RerankError, StorageError):
            assert cls.retryable is False, f"{cls.__name__} 不该可重试"

    def test_unavailability_errors_are_retryable(self) -> None:
        # "连不上 / 超时 / 限流"：换个时间点大概率能好
        for cls in (
            DatabaseUnavailableError,
            EmbeddingUnavailableError,
            LLMUnavailableError,
            RedisUnavailableError,
            RerankUnavailableError,
        ):
            assert cls.retryable is True, f"{cls.__name__} 应该可重试"

    def test_system_and_document_errors_are_not_retryable(self) -> None:
        for cls in (ValidationError, NotFoundError, ConfigError, InternalInvariantError):
            assert cls.retryable is False, f"{cls.__name__} 不该可重试"

    def test_new_exceptions_agree_with_code_tables(self) -> None:
        """新增异常类的 code 必须能在两张表里查到（否则启动期断言会炸）。"""
        for cls in (InternalInvariantError, RetrievalBudgetExhaustedError):
            code = cls.code
            assert code in default_message.__globals__["_DEFAULT_MESSAGES"]
            assert code in default_message.__globals__["_HTTP_STATUS"]
            assert http_status_for(code) == cls.http_status or cls.http_status is None

    def test_budget_exhausted_maps_to_504(self) -> None:
        assert RetrievalBudgetExhaustedError.code is ErrorCode.REQUEST_TIMEOUT
        assert http_status_for(ErrorCode.REQUEST_TIMEOUT) == 504
        assert RetrievalBudgetExhaustedError.retryable is True

    def test_internal_invariant_maps_to_500(self) -> None:
        assert InternalInvariantError.code is ErrorCode.INTERNAL_ERROR
        assert http_status_for(ErrorCode.INTERNAL_ERROR) == 500
