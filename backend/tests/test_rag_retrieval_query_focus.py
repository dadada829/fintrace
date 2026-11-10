"""检索主题投影：引用指令不变成关键词，约束与主体关系完整保留。"""

from __future__ import annotations

import uuid

import pytest

from app.facts.models import Scope
from app.rag.query_analysis import ExplicitConstraints, analyze, retrieval_query

DOC = uuid.UUID(int=1)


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
