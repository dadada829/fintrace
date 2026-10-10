"""仅核对财务概念覆盖和官方附件地址；不返回报表数值或引文。"""

import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urljoin, urlparse

from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p3_private_annotation_assist import compact


def main():
    root = Path('/private')
    meta = json.loads((root/'annotation-workspace-v1/workspace.json').read_bytes())
    doc = next(d for d in meta['documents'] if d['document_id']=='ibm-2024')
    dom = OriginalDOM((root/'incoming/ibm-2024.htm').read_bytes())
    concepts = {'Assets','AssetsCurrent','CashAndCashEquivalentsAtCarryingValue','Liabilities','StockholdersEquity',
                'RevenueFromContractWithCustomerExcludingAssessedTax','Revenues','NetIncomeLoss','ProfitLoss',
                'OperatingIncomeLoss','IncomeTaxExpenseBenefit','ResearchAndDevelopmentExpense','EarningsPerShareBasic',
                'EarningsPerShareDiluted','NetCashProvidedByUsedInOperatingActivities','PaymentsForRepurchaseOfCommonStock'}
    matched = Counter(n.get('name','').split(':')[-1] for n in dom.root.iter('ix:nonfraction')
                      if n.get('name','').split(':')[-1] in concepts)
    links = set()
    filing_parts = set()
    for node in dom.root.iter('a'):
        href = node.get('href','')
        label = compact(text_of(node))
        url = urljoin(doc['source_url'],href)
        if urlparse(url).scheme=='https' and urlparse(url).hostname=='www.sec.gov' and urlparse(url).path.startswith(urlparse(doc['source_url']).path.rsplit('/',1)[0]+'/') and not urlparse(url).fragment:
            filing_parts.add(url)
        if not (re.search(r'ex(?:hibit)?[-_]?13|annualreport|financial',href,re.I) or re.fullmatch(r'(?:exhibit)?13\d*',label)):
            continue
        url = urljoin(doc['source_url'],href)
        if urlparse(url).scheme=='https' and urlparse(url).hostname in {'www.sec.gov','www.ibm.com','ibm.com'}:
            links.add(url)
    print(json.dumps({'status':'financial_source_coverage_profile','supported_concepts':dict(matched),
                      'official_attachment_urls':sorted(links),'filing_part_urls':sorted(filing_parts),
                      'financial_statements_incorporated_by_reference':any('financialstatements' in compact(text_of(n)) and 'incorporatedbyreference' in compact(text_of(n)) for n in dom.root.iter('div') if len(text_of(n))<6000),
                      'private_content_returned':False}))


try:
    main()
except Exception as exc:
    print(json.dumps({'status':'profile_failed','error_type':type(exc).__name__,'private_content_returned':False}))
    raise SystemExit(1)
