"""准备候选来源的原格可用性；不赋予负责人未见资格，不返回原件内容。"""
import json
from pathlib import Path
from types import SimpleNamespace
from scripts.p2_original_html import OriginalDOM,text_of
from scripts.p3_private_annotation_assist import NativeReplay

root=Path('/private')
parent=next(d for d in json.loads((root/'annotation-workspace-v1/workspace.json').read_bytes())['documents'] if d['document_id']=='ibm-2024')
receipt=json.loads((root/'annotation-source-supplements-v1/supplement-receipt.json').read_bytes())
raw=(root/'annotation-source-supplements-v1/ibm-20241231_d2.htm').read_bytes()
dom=OriginalDOM(raw)
ends=[text_of(n) for n in dom.root.iter() if n.get('name','').lower()=='dei:documentperiodenddate']
years=[text_of(n) for n in dom.root.iter() if n.get('name','').lower()=='dei:documentfiscalyearfocus']
candidate=SimpleNamespace(**{**parent,'document_id':'ibm-2024-financial-part','source_sha256':receipt['source_sha256'],
                           'source_url':receipt['source_url'],'exposure':'owner_audit_pending'})
replay=NativeReplay()
try:
    facts,passages=replay.collect(candidate,raw,2024)
    result={'status':'supplement_native_inputs_prepared','financial_inputs':len(facts),'passages':len(passages),**replay.verify()}
except ValueError as exc:
    known={'report_period_end_not_unique','report_year_mismatch','frozen_source_sha256_mismatch','original_date_not_parseable'}
    result={'status':'supplement_native_inputs_require_parent_period','error_code':str(exc) if str(exc) in known else 'native_contract_rejected'}
result.update(dei_report_end_unique=len(set(ends)),fiscal_year_focus_2024_present='2024' in years,
              source_qualification_pending=True,private_content_returned=False)
print(json.dumps(result))
