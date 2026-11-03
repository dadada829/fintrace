"""SEC companyfacts 官方数据适配；不把不同 start 的发生额折叠。"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.facts import XbrlFact
from app.facts.metric_dict import by_code
from app.facts.models import Scope
from app.facts.validation import OfficialObservation

# 一对多 concept 仅在口径一致时参与比对，不按列表顺序选择异值。
CONCEPT_MAP: dict[str, tuple[str, ...]] = {
    "total_assets": ("Assets",),
    "total_current_assets": ("AssetsCurrent",),
    "cash_and_equivalents": ("CashAndCashEquivalentsAtCarryingValue",),
    "accounts_receivable_net": ("AccountsReceivableNetCurrent",),
    "inventories": ("InventoryNet",),
    "short_term_investments": ("ShortTermInvestments",),
    "marketable_securities_total": ("MarketableSecurities",),
    "marketable_securities_current": ("MarketableSecuritiesCurrent",),
    "marketable_securities_noncurrent": ("MarketableSecuritiesNoncurrent",),
    "property_plant_equipment": ("PropertyPlantAndEquipmentNet",),
    "goodwill": ("Goodwill",),
    "intangible_assets": ("FiniteLivedIntangibleAssetsNet",),
    "total_liabilities": ("Liabilities",),
    "total_current_liabilities": ("LiabilitiesCurrent",),
    "accounts_payable": ("AccountsPayableCurrent",),
    "short_term_borrowings": ("ShortTermBorrowings",),
    "long_term_debt": ("LongTermDebtNoncurrent",),
    "long_term_debt_total": ("LongTermDebt",),
    "long_term_debt_current": ("LongTermDebtCurrent",),
    "total_equity": (
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "StockholdersEquity",
    ),
    "retained_earnings": ("RetainedEarningsAccumulatedDeficit",),
    "additional_paid_in_capital": ("AdditionalPaidInCapital",),
    "minority_interest": ("MinorityInterest",),
    "total_liabilities_and_equity": ("LiabilitiesAndStockholdersEquity",),
    "total_revenue": ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues"),
    "net_sales": ("RevenueFromContractWithCustomerExcludingAssessedTax",),
    "cost_of_revenue": ("CostOfRevenue", "CostOfGoodsAndServicesSold"),
    "gross_profit": ("GrossProfit",),
    "operating_income": ("OperatingIncomeLoss",),
    "net_income": ("ProfitLoss", "NetIncomeLoss"),
    "net_income_attributable_parent": ("NetIncomeLoss",),
    "income_tax_expense": ("IncomeTaxExpenseBenefit",),
    "research_and_development": ("ResearchAndDevelopmentExpense",),
    "basic_eps": ("EarningsPerShareBasic",),
    "diluted_eps": ("EarningsPerShareDiluted",),
    "cfo_operating": ("NetCashProvidedByUsedInOperatingActivities",),
    "cfi_investing": ("NetCashProvidedByUsedInInvestingActivities",),
    "cff_financing": ("NetCashProvidedByUsedInFinancingActivities",),
    "depreciation_amortization": ("DepreciationDepletionAndAmortization",),
}


async def fetch_companyfacts(
    cik: str, *, user_agent: str, client: httpx.AsyncClient
) -> dict[str, Any]:
    if re.fullmatch(r"\d{1,10}", cik) is None or not user_agent.strip():
        raise ValueError("需要数字 CIK 和显式 SEC User-Agent")
    response = await client.get(
        f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json",
        headers={"User-Agent": user_agent, "Accept": "application/json"},
    )
    response.raise_for_status()
    payload = json.loads(response.text, parse_float=Decimal)
    if not isinstance(payload, dict) or str(payload.get("cik")) != str(int(cik)):
        raise ValueError("SEC 返回主体与请求 CIK 不一致")
    return payload


def parse_companyfacts(
    payload: dict[str, Any], *, accession: str | None = None
) -> list[OfficialObservation]:
    entity = str(int(payload["cik"]))
    source = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(entity):010d}.json"
    taxonomy = payload.get("facts", {}).get("us-gaap", {})
    observations = []
    for metric_code, concepts in CONCEPT_MAP.items():
        metric = by_code(metric_code)
        if metric is None:
            continue
        for concept in concepts:
            for unit, records in taxonomy.get(concept, {}).get("units", {}).items():
                if re.fullmatch(r"[A-Z]{3}(?:/shares)?", unit) is None:
                    continue
                for row in records:
                    if row.get("form") not in {
                        "10-K",
                        "10-K/A",
                        "10-Q",
                        "10-Q/A",
                        "20-F",
                        "20-F/A",
                    }:
                        continue
                    if accession is not None and row.get("accn") != accession:
                        continue
                    observations.append(
                        OfficialObservation(
                            metric_code=metric_code,
                            value=Decimal(str(row["val"])),
                            currency=unit.split("/")[0],
                            period_end=date.fromisoformat(row["end"]),
                            period_start=date.fromisoformat(row["start"])
                            if row.get("start")
                            else None,
                            period_type=metric.period_type,
                            scope=Scope.CONSOLIDATED,
                            entity_key=entity,
                            source_url=source,
                            concept=concept,
                            accession=row.get("accn", ""),
                            filed_at=date.fromisoformat(row["filed"]) if row.get("filed") else None,
                        )
                    )
    return observations


async def store_xbrl_observations(
    session: AsyncSession, *, entity_id: uuid.UUID, observations: Sequence[OfficialObservation]
) -> int:
    """官方原始数据独立落库，不能冒充有 source_cell 的抽取事实。"""
    unique: dict[tuple[object, ...], dict[str, Any]] = {}
    for observation in observations:
        unit = (
            "per_share"
            if observation.metric_code in {"basic_eps", "diluted_eps"}
            else observation.currency
        )
        key = (
            observation.concept,
            observation.period_end,
            observation.period_start,
            unit,
            observation.scale,
            observation.currency,
            observation.accession,
        )
        if key in unique and unique[key]["value_num"] != observation.value:
            raise ValueError("XBRL 同一报告同口径异值，不能静默入库")
        unique[key] = {
            "entity_id": entity_id,
            "concept": observation.concept,
            "period_end": observation.period_end,
            "period_start": observation.period_start,
            "value_num": observation.value,
            "unit": unit,
            "scale": observation.scale,
            "currency": observation.currency,
            "accession": observation.accession,
            "filed_at": observation.filed_at,
            "raw": {"source_url": observation.source_url},
        }
    if not unique:
        return 0
    result = await session.execute(
        insert(XbrlFact)
        .values(list(unique.values()))
        .on_conflict_do_nothing()
        .returning(XbrlFact.xbrl_fact_id)
    )
    return len(result.all())
