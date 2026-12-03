"""检索主题投影：引用指令不变成关键词，约束与主体关系完整保留。"""

from __future__ import annotations

import uuid

import pytest

from app.facts.metric_dict import by_code
from app.facts.models import Scope
from app.rag.models import Intent
from app.rag.query_analysis import (
    ExplicitConstraints,
    a_share_lexical_query,
    analyze,
    lexical_query,
    retrieval_query,
)

DOC = uuid.UUID(int=1)


def test_relative_proportion_in_accounting_policy_does_not_request_a_comparison():
    explicit = ExplicitConstraints(allowed_doc_ids={DOC})
    policy = "同一份年报中，多项履约义务单独售价相对比例下的收入如何计量？"
    assert analyze(policy, explicit=explicit).intent is Intent.TEXT_EVIDENCE
    assert analyze("请对比收入确认政策", explicit=explicit).intent is Intent.DIAGNOSTIC


@pytest.mark.parametrize(
    ("query", "intent"),
    [
        ("已履约但收款仍有先决条件时，列为合同资产的适用条件是什么？", Intent.TEXT_EVIDENCE),
        ("应收账款减值的适用范围是什么？", Intent.TEXT_EVIDENCE),
        ("适用范围内的期末应收账款金额是多少？", Intent.FACT_QUERY),
        ("请对比两年合同资产的适用条件", Intent.DIAGNOSTIC),
    ],
)
def test_policy_applicability_preserves_explicit_amount_and_comparison_intents(query, intent):
    explicit = ExplicitConstraints(allowed_doc_ids={DOC})
    assert analyze(query, explicit=explicit).intent is intent


@pytest.mark.parametrize(
    ("query", "intent"),
    [
        ("固定资产进行减值测试的适用条件是什么，可收回金额如何计量？", Intent.TEXT_EVIDENCE),
        ("确定递延所得税资产金额用什么计量方法？", Intent.TEXT_EVIDENCE),
        (
            "借款费用是否可纳入成本的适用条件是什么，资本化金额以什么计量方法确定？",
            Intent.TEXT_EVIDENCE,
        ),
        ("期末应收账款金额的计量方法是什么？", Intent.TEXT_EVIDENCE),
        ("期末应收账款金额是多少？", Intent.FACT_QUERY),
        ("期末应收账款金额是多少，金额如何计量？", Intent.FACT_QUERY),
    ],
)
def test_measurement_policy_keeps_amount_as_its_subject_without_requesting_a_value(query, intent):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.intent is intent
    assert parsed.looks_numeric == (intent is Intent.FACT_QUERY)


@pytest.mark.parametrize("code", ["cfi_investing", "cff_financing"])
def test_cash_flow_catalog_names_resolve_without_an_explicit_metric(code):
    label = by_code(code).name_cn
    parsed = analyze(
        f"2024年合并{label}是多少？",
        explicit=ExplicitConstraints(allowed_doc_ids={DOC}),
    )
    assert parsed.intent is Intent.FACT_QUERY
    assert parsed.constraints.metric_code == code
    assert a_share_lexical_query(parsed, table_only=True) == label


def test_a_share_cash_end_projection_keeps_both_printed_labels_and_the_scope():
    query = "2024 年合并期末现金及现金等价物余额是多少？"
    parsed = analyze(
        query,
        explicit=ExplicitConstraints(allowed_doc_ids={DOC}, metric_code="cash_at_end_of_period"),
    )
    before = parsed.constraints
    assert a_share_lexical_query(parsed, table_only=True).split() == [
        "期末现金及现金等价物余额",
        "年末现金及现金等价物余额",
    ]
    assert parsed.query == query and parsed.constraints is before


@pytest.mark.parametrize("report", ["甲公司年报", "Beta财报", "示例报告"])
@pytest.mark.parametrize("intro", ["如何描述下列事项：", "中披露以下问题：", "说明如下内容："])
def test_report_locator_and_citation_are_separate_from_business_question(report, intro):
    query = f"{report}{intro}租赁负债采用什么折现率？请引用原文。"
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    constraints = parsed.constraints
    assert retrieval_query(parsed) == "租赁负债采用什么折现率？"
    assert parsed.query == query
    assert parsed.constraints is constraints


@pytest.mark.parametrize(
    "query",
    [
        "存货采用什么计量基础？",
        "请说明：境外业务的外币报表如何换算？",
        "甲公司与乙公司的合同期限有什么不同？",
        "为何报告中的引用原文与附注不同？",
        "请引用原文。",  # 只有操作要求，不能产生空查询。
    ],
)
def test_substantive_context_and_questions_without_boilerplate_are_preserved(query):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert retrieval_query(parsed) == query


def test_multiple_documents_keep_report_identity():
    query = "甲公司年报如何描述下列事项：保修义务如何确认？请引用原文。"
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC, uuid.UUID(int=2)}))
    assert retrieval_query(parsed) == query.removesuffix("请引用原文。")


@pytest.mark.parametrize("symbol", ["ZXQ", "BRK.B", "A7-X"])
@pytest.mark.parametrize(
    "report,question", [("年报中", "存货的计价方法是什么？"), ("财报", "如何确认预计销售对冲？")]
)
def test_single_document_symbol_report_locator_keeps_the_business_question(
    symbol, report, question
):
    query = f"{symbol} {report}{question}请引用原文。"
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    constraints = parsed.constraints
    assert retrieval_query(parsed) == question
    assert parsed.query == query and parsed.constraints is constraints


@pytest.mark.parametrize(
    "query,docs",
    [
        ("ZXQ 年报中存货的计价方法是什么？", {DOC, uuid.UUID(int=2)}),
        ("ZXQ 年报与 LMN 年报的存货政策有何不同？", {DOC}),
        ("ZXQ 年报中营业收入金额是多少？", {DOC}),
    ],
)
def test_symbol_report_locator_keeps_multiple_subjects_and_numeric_questions(query, docs):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids=docs))
    assert retrieval_query(parsed) == query


def test_explicit_scope_and_period_are_not_reparsed_from_projection():
    from datetime import date

    query = "甲公司2024年母公司年报如何描述下列事项：长期资产如何测试减值？请引用原文。"
    parsed = analyze(
        query,
        explicit=ExplicitConstraints(
            allowed_doc_ids={DOC}, scope=Scope.PARENT, period_end=date(2024, 12, 31)
        ),
    )
    before = parsed.constraints
    retrieval_query(parsed)
    assert parsed.constraints is before
    assert before.scope is Scope.PARENT
    assert before.period is not None and before.period.period_end == date(2024, 12, 31)


def test_numeric_question_is_not_cleaned_into_a_different_retrieval_intent():
    query = "甲公司年报如何描述下列事项：2024年合并营业收入是多少？请引用原文。"
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert retrieval_query(parsed) == query


@pytest.mark.parametrize(
    "query,expected",
    [
        ("这份报告里，存货的计量政策是什么？", "存货的计量政策是什么？"),
        ("在本报告中，应收账款的会计政策是什么？", "应收账款的会计政策是什么？"),
        ("根据该财报，收入确认时点是什么？", "收入确认时点是什么？"),
        (
            "In this report, what is the inventory accounting policy?",
            "what is the inventory accounting policy?",
        ),
    ],
)
def test_policy_subject_does_not_become_an_incidental_metric_value(query, expected):
    from app.rag.models import Intent

    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.intent is Intent.TEXT_EVIDENCE
    assert parsed.looks_numeric is False
    assert retrieval_query(parsed) == expected
    assert parsed.query == query


@pytest.mark.parametrize(
    "query", ["政策调整后的营业收入是多少？", "What is total revenue under the new policy?"]
)
def test_value_requests_with_policy_context_remain_numeric(query):
    from app.rag.models import Intent

    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.intent is Intent.FACT_QUERY
    assert parsed.looks_numeric is True


def test_policy_diagnosis_remains_diagnostic():
    from app.rag.models import Intent

    parsed = analyze("收入确认政策是否异常？", explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.intent is Intent.DIAGNOSTIC


@pytest.mark.parametrize(
    "query",
    [
        "存货的计价方法是什么？",
        "永久降价怎样反映在存货价值中？",
        "无形资产在什么情况下测试减值？",
        "应收账款采用哪种减值方法？",
        "What is the revenue recognition method?",
    ],
)
def test_natural_description_with_metric_stays_text(query):
    from app.rag.models import Intent

    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.intent is Intent.TEXT_EVIDENCE


@pytest.mark.parametrize(
    "query", ["营业收入是多少，怎样确认？", "采用哪种政策，营业收入金额是多少？"]
)
def test_description_words_do_not_override_an_explicit_amount_request(query):
    from app.rag.models import Intent

    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.intent is Intent.FACT_QUERY


def test_open_word_does_not_override_risk_diagnosis():
    from app.rag.models import Intent

    parsed = analyze("存货风险怎样？", explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.intent is Intent.DIAGNOSTIC


@pytest.mark.parametrize(
    "query,expected_terms",
    [
        ("Nordson 的坏账备抵主要依据什么确定，何时核销应收账款？", {"receivables", "doubtful"}),
        ("Nordson 当前存货采用什么计量基础与成本方法？", {"inventories", "cost"}),
        ("Nordson 单独出售的保修合同收入在何时确认？", {"warranty", "warranties"}),
        ("境外业务非功能货币交易的汇兑损益如何列报？", {"currency", "exchange"}),
    ],
)
def test_cross_language_lexical_terms_preserve_model_question_and_constraints(
    query, expected_terms
):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    constraints = parsed.constraints
    projected = lexical_query(parsed)
    assert expected_terms <= set(projected.split())
    assert projected.startswith(query)
    assert retrieval_query(parsed) == query
    assert parsed.constraints is constraints and parsed.query == query


@pytest.mark.parametrize(
    "query",
    [
        "What is the inventory accounting policy?",
        "2024 年存货金额是多少？",
        "存货风险怎样？",
    ],
)
def test_lexical_topic_expansion_does_not_change_other_routes(query):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert lexical_query(parsed) == retrieval_query(parsed)


@pytest.mark.parametrize(
    "query",
    [
        "Fastenal 的运输装卸收费是否包含在净销售额中，收费收入在何时确认？",
        "运费是否计入收入？",
    ],
)
def test_factual_shipping_disclosures_stay_text(query):
    from app.rag.models import Intent

    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.intent is Intent.TEXT_EVIDENCE


@pytest.mark.parametrize("query", ["运输收费是否合理？", "收入确认政策是否故意虚增利润？"])
def test_policy_judgments_remain_diagnostic(query):
    from app.rag.models import Intent

    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert parsed.intent is Intent.DIAGNOSTIC


@pytest.mark.parametrize(
    "query", ["Fastenal Company 这项政策到底什么时候适用？", "When does this policy apply?"]
)
async def test_unresolved_policy_reference_clarifies_without_querying_facts(query):
    from app.rag.models import RouteChannel
    from app.rag.structured import decide_route, run_structured

    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert decide_route(parsed, ()).channel is RouteChannel.CLARIFY
    # 纯澄清不使用会话；即使子预算已尽也不能发起无意义查询。
    outcome = await run_structured(None, parsed, deadline_monotonic=0)
    assert outcome.channel is RouteChannel.CLARIFY
    assert "政策" in outcome.reason_detail


@pytest.mark.parametrize(
    "query", ["收入确认采用这项政策时，何时转移控制权？", "When does this inventory policy apply?"]
)
def test_policy_reference_with_explicit_topic_keeps_the_topic(query):
    from app.rag.models import RouteChannel
    from app.rag.structured import decide_route

    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert decide_route(parsed, ()).channel is RouteChannel.TEXT_RETRIEVAL
