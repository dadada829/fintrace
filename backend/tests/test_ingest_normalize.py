"""归一化层测试。

样本形态全部来自真实年报实测（见 docs/reviews/2026-09-19-p1-table-extraction-validation.md），
不是凭空构造的 —— 例如弯引号那条是真实踩到的：`stockholders' equity` 在财报里
用的是 `’`（U+2019），不归一化则锚点匹配不上，且失败形态是"表在但定位不到"，
很容易被误判成抽取器不行。
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.ingest.normalize import (
    chinese_amount_declaration,
    classify_cell,
    detect_currency,
    detect_explicit_currency,
    detect_period_hint,
    detect_report_currency,
    detect_unit_declaration,
    detect_unit_scale,
    is_blank,
    normalize_text,
    parse_number,
)


def test_explicit_euro_thousand_caption():
    assert detect_unit_scale("(In € thousand)") == ("thousand", 1000)
    assert detect_unit_declaration("(In € thousand)") == ("thousand", 1000, "declaration")


@pytest.mark.parametrize(
    "declaration",
    [
        '(Amounts in Renminbi ("RMB") and U.S. dollars ("US$"), '
        "except for number of shares and per share data)",
        "Amounts in Renminbi",
    ],
)
def test_explicit_unscaled_renminbi_declaration(declaration):
    assert detect_unit_scale(declaration) == ("元", 1)
    assert detect_unit_declaration(declaration) == ("元", 1, "declaration")


@pytest.mark.parametrize(
    "text",
    ["We report amounts in Renminbi", "Renminbi", "Amounts in Renminbi are estimates"],
)
def test_currency_mention_does_not_imply_unscaled_unit(text):
    assert detect_unit_scale(text) == (None, None)
    assert detect_unit_declaration(text) == (None, None, "none")


def test_renminbi_scaled_declaration_remains_scaled():
    assert detect_unit_declaration("(Amounts in Renminbi in thousands)") == (
        "thousand",
        1000,
        "declaration",
    )
    assert detect_currency("(Renminbi in millions, unless otherwise stated)") == "CNY"


class TestNormalizeText:
    def test_curly_quotes_become_ascii(self):
        """实测：财报用 ’ (U+2019)，不归一化则 stockholders' equity 匹配不上。"""
        assert normalize_text("stockholders\u2019 equity") == "stockholders' equity"
        assert normalize_text("\u201cquoted\u201d") == '"quoted"'

    def test_dashes_and_spaces_folded(self):
        # em dash / en dash / 数学减号 → ASCII 连字符；nbsp → 普通空格
        assert normalize_text("a\u2013b\u2014c\u2212d") == "a-b-c-d"
        assert normalize_text("1\u00a0234") == "1 234"

    def test_whitespace_collapsed_and_trimmed(self):
        assert normalize_text("  a \n\t b  ") == "a b"

    def test_empty_input(self):
        assert normalize_text("") == ""
        # 签名是 str，但归一化层对空值一律返回空串（`is_blank` 会先挡掉 None，
        # 这里是第二道防线）。测试体没有注解，所以不需要 type: ignore。
        assert normalize_text(None) == ""

    def test_does_not_change_case_or_strip_punctuation(self):
        """不能顺手改大小写或去标点 —— raw_text 要保真（ADR-0012）。"""
        assert normalize_text("Total Assets:") == "Total Assets:"


class TestParseNumber:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("1,234", Decimal("1234")),
            ("(1,234)", Decimal("-1234")),  # 会计惯例的负数
            ("12.5%", Decimal("12.5")),
            ("$1,234", Decimal("1234")),
            ("1 234", Decimal("1234")),  # 空格千分位
            ("\uff11\uff12\uff13\uff14", Decimal("1234")),  # 全角数字
            ("0", Decimal("0")),
            ("(0.5)", Decimal("-0.5")),
        ],
    )
    def test_parses_real_world_forms(self, raw: str, expected: Decimal):
        assert parse_number(raw) == expected

    @pytest.mark.parametrize("raw", ["", "   ", "-", "--", "—", "n/a", "N/A", "/"])
    def test_null_tokens_are_not_numbers(self, raw: str):
        """`—` 表示"无"，必须返回 None；当成 0 会让"缺失"与"零"混淆。"""
        assert parse_number(raw) is None

    @pytest.mark.parametrize("raw", ["NaN", "nan", "Infinity", "-Infinity", "+Infinity"])
    def test_non_finite_decimal_values_are_not_numbers(self, raw: str):
        """Decimal 接受这些特殊值，但它们不能作为财报金额参与比较。"""
        assert parse_number(raw) is None

    def test_returns_decimal_not_float(self):
        """必须用 Decimal：财务数值不允许二进制浮点误差（后续要对账）。"""
        value = parse_number("0.1")
        assert isinstance(value, Decimal)
        assert value + parse_number("0.2") == Decimal("0.3")

    def test_european_decimal_comma_is_rejected_not_misread(self):
        """`1,5` 在欧洲写法里是 1.5 —— 与其猜错，不如返回 None。"""
        assert parse_number("1,5") is None

    def test_unclosed_paren_negative_is_parsed(self):
        """JD 20-F 实测：iXBRL 把负数跨格拆开——'(133' 与 ')' 各占一格。
        未闭合括号按括号负数语义处理，否则整个数值列被判成文字（ADR-0016 第五轮）。"""
        assert parse_number("(133") == Decimal("-133")
        assert parse_number("133)") == Decimal("-133")
        assert parse_number("(1,234") == Decimal("-1234")
        assert parse_number("(1,234)") == Decimal("-1234")  # 完整形态不受影响
        assert parse_number(")") is None  # 孤立右括号无数字，不猜

    def test_unclosed_paren_non_numeric_is_still_rejected(self):
        assert parse_number("(abc") is None
        assert parse_number("(") is None

    def test_text_is_not_a_number(self):
        assert parse_number("Cash and cash equivalents") is None
        assert parse_number("September 27, 2025") is None


class TestIsBlank:
    def test_none_is_blank(self):
        assert is_blank(None) is True

    def test_empty_and_whitespace_are_blank(self):
        assert is_blank("") is True
        assert is_blank("   ") is True

    def test_null_tokens_are_blank(self):
        for token in ("-", "—", "n/a", "/"):
            assert is_blank(token) is True

    def test_zero_is_not_blank(self):
        """`0` 是有效数据，绝不能当空 —— 与 `—` 的区别是财务语义上的。"""
        assert is_blank("0") is False


class TestUnitAndScale:
    def test_chinese_units(self):
        assert detect_unit_scale("单位：人民币千元") == ("千", 1000)
        assert detect_unit_scale("单位：万元") == ("万", 10000)
        assert detect_unit_scale("单位：百万元") == ("百万", 1_000_000)

    def test_specific_unit_wins_over_generic(self):
        """万元 必须优先于 元，否则 scale 会差 10^4。"""
        assert detect_unit_scale("金额单位：万元")[1] == 10_000

    def test_english_units(self):
        assert detect_unit_scale("(In millions, except per share amounts)")[1] == 1_000_000
        assert detect_unit_scale("(in thousands)")[1] == 1_000

    def test_unit_labels_and_scales_are_paired(self):
        """label 与 scale 必须一一配套（2026-09-22 修 bug 后新增）。

        这一条钉的是**整张表**而不是某个例子：原先 `\\bbillions\\b` 的 scale 写成
        1_000_000（百万），标签说 billion、量级是百万，**差 1000 倍**，
        而既有三条测试只断言了 million / thousand / 中文单位，从来没有任何一条
        覆盖 billions —— 所以 10 份真实申报里 88 张 "in billions" 的表全部被
        静默少算三个数量级（`detect_unit_scale` 与 `detect_unit_declaration`
        共用 `_UNIT_PATTERNS`，两条路径一起中招）。
        """
        expected = {
            # 中文
            "百万元": 1_000_000,
            "千万元": 10_000_000,
            "亿元": 100_000_000,
            "万元": 10_000,
            "千元": 1_000,
            "元": 1,
            # 英文
            "thousands": 1_000,
            "millions": 1_000_000,
            "billions": 1_000_000_000,
        }
        for phrase, scale in expected.items():
            label, detected = detect_unit_scale(f"({phrase})")
            assert detected == scale, (
                f"{phrase!r} 的 scale 应为 {scale}，实得 {detected}（label={label}）"
            )

    def test_billions_is_not_millions(self):
        """单独钉一条最贵的：billions 少一个零 = 全部金额差 1000 倍且看起来合理。"""
        assert detect_unit_scale("(in billions, except where otherwise noted)") == (
            "billion",
            1_000_000_000,
        )

    def test_dollar_m_suffix_is_millions(self):
        assert detect_unit_scale("2024 $m") == ("million", 1_000_000)

    @pytest.mark.parametrize("text", ["HK$m", "RMB$m", "US$m"])
    def test_currency_prefixed_dollar_m_suffix_is_millions(self, text: str):
        assert detect_unit_scale(text) == ("million", 1_000_000)

    def test_singular_million_is_supported(self):
        assert detect_unit_scale("Amounts in HKD million") == ("million", 1_000_000)

    def test_unknown_returns_none_not_one(self):
        """识别不到时返回 None，**不要**默认 scale=1：'未知口径'与'已确认元'不同。"""
        assert detect_unit_scale("Consolidated Balance Sheets") == (None, None)
        assert detect_unit_scale(None) == (None, None)


def test_chinese_statement_section_unit_requires_standalone_line():
    declaration = "财务附注中报表的单位为：千元"
    assert detect_unit_declaration(declaration) == ("千", 1000, "declaration")
    assert detect_unit_declaration(f"请参阅{declaration}的说明") == ("千", 1000, "prose")


def test_chinese_statement_amount_declaration_accepts_printed_caption():
    assert chinese_amount_declaration("(金额单位：人民币元)") == (
        frozenset({"CNY"}),
        frozenset({1}),
    )
    assert chinese_amount_declaration("本段示例（金额单位：人民币元）") is None


class TestCurrencyAndPeriod:
    @pytest.mark.parametrize(
        "text,expected",
        [
            ("元\n指\n人民币元", "CNY"),
            ("本财务报表以人民币列示。", "CNY"),
            ("本合并财务报表以美元列报。", "USD"),
            ("元 指 人民币元、美元万元", None),
            ("单位：元、单位：万元 指 单位：人民币元、单位：人民币万元", "CNY"),
            ("单位：元、单位：万元 指 单位：人民币元、单位：美元万元", None),
            ("元、万元、亿元\n指\n人民币元、人民币万元、人民币亿元", "CNY"),
            (
                "元、万元、亿元\n指\n除特别注明币种外，指人民币元、人民币万元、人民币亿元",
                "CNY",
            ),
            ("元、万元\n指\n除特别注明币种外，指人民币元、美元万元", None),
            ("元 指 人民币元/美元万元", None),
            ("元、万元 指 人民币元、人民币万元", "CNY"),
            ("元、万元、\n指\n人民币元、人民币万元", "CNY"),
            ("本公司以人民币为记账本位币", None),
            ("境外子公司以美元为记账本位币", None),
            ("金额以人民币元列示的例子", None),
            ("元、万元 指 人民币元、美元万元", None),
        ],
    )
    def test_glossary_defines_report_units_but_functional_currency_does_not(self, text, expected):
        assert detect_report_currency(text) == expected

    def test_currency_detected(self):
        assert detect_currency("单位：人民币千元") == "CNY"
        assert detect_currency("USD $") == "USD"
        assert detect_currency("Financial figures are expressed in Hong Kong Dollar") == "HKD"
        assert detect_currency("2024 $m; expressed in Hong Kong Dollar") == "HKD"
        assert detect_currency("US$ million") == "USD"
        assert detect_explicit_currency("$m") is None

    def test_report_currency_requires_a_report_wide_declaration(self):
        assert (
            detect_report_currency(
                "Financial figures in this Annual Report are expressed in HKD "
                "unless otherwise stated"
            )
            == "HKD"
        )
        assert detect_report_currency("Hong Kong is a major financial centre") is None
        assert detect_report_currency("本公司编制本财务报表时所采用的货币为人民币。") == "CNY"
        assert detect_report_currency("境外子公司的记账本位币为人民币。") is None

    def test_currency_unknown_is_none_not_default(self):
        """不要默认为 CNY —— 那是猜（BABA 的 20-F 就是 USD 报表）。"""
        assert detect_currency("Consolidated Balance Sheets") is None

    def test_period_hints(self):
        assert detect_period_hint("Year Ended June 30,") == "duration"
        assert detect_period_hint("as of September 27, 2025") == "point_in_time"
        assert detect_period_hint("期末余额") == "point_in_time"
        assert detect_period_hint("随机文本") is None


class TestClassifyCell:
    def test_none_is_covered(self):
        """None = 被合并覆盖，与 empty 是两种语义（ADR-0012）。"""
        assert classify_cell(None) == "covered"

    def test_empty_vs_covered(self):
        assert classify_cell("") == "empty"
        assert classify_cell("-") == "empty"

    def test_number_percent_text_date(self):
        assert classify_cell("1,234") == "number"
        assert classify_cell("12.5%") == "percent"
        assert classify_cell("Cash and cash equivalents") == "text"
        assert classify_cell("2025-09-27") == "date"


@pytest.mark.parametrize("text", ["R$ thousands", "BRL", "Brazilian reais"])
def test_brazilian_real_is_not_a_bare_us_dollar(text):
    assert detect_currency(text) == "BRL"
    assert detect_explicit_currency(text) == "BRL"


@pytest.mark.parametrize("text", ["MCh$", "Ch$", "CLP", "Chilean pesos"])
def test_chilean_peso_is_not_a_bare_us_dollar(text):
    assert detect_currency(text) == "CLP"
    assert detect_explicit_currency(text) == "CLP"
