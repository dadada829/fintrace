"""准备同一 SEC filing 的官方 IBM 财务附件，保留原冻结来源与资格。"""

import hashlib
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urljoin

import httpx

from scripts.p2_original_html import OriginalDOM
from scripts.p3_private_annotation_assist import METRICS


def main():
    root=Path('/private')
    meta=json.loads((root/'annotation-workspace-v1/workspace.json').read_bytes())
    doc=next(d for d in meta['documents'] if d['document_id']=='ibm-2024')
    dom=OriginalDOM((root/'incoming/ibm-2024.htm').read_bytes())
    url='https://www.sec.gov/Archives/edgar/data/51143/000005114325000015/ibm-20241231_d2.htm'
    if url not in {urljoin(doc['source_url'],n.get('href','')) for n in dom.root.iter('a')}:
        raise ValueError('original_official_attachment_link_not_found')
    result=httpx.get(url,headers={'User-Agent':'fintrace-local-evaluation/1.0'},follow_redirects=False,timeout=30)
    if result.status_code!=200:
        print(json.dumps({'status':'official_supplement_fetch_failed','http_status':result.status_code,'private_content_returned':False}))
        return 1
    data=result.content
    part=OriginalDOM(data)
    hits=Counter()
    for n in part.root.iter('ix:nonfraction'):
        for code,spec in METRICS.items():
            if n.get('name','').split(':')[-1] in spec[0].split('|'):
                hits[code]+=1
    if not hits:
        raise ValueError('supplement_has_no_supported_native_financial_concepts')
    folder=root/'annotation-source-supplements-v1'
    if not folder.exists():folder.mkdir(mode=0o700)
    path=folder/'ibm-20241231_d2.htm'
    with path.open('xb') as stream:stream.write(data)
    path.chmod(0o600)
    receipt={'status':'official_financial_supplement_prepared','source_url':url,
             'source_sha256':hashlib.sha256(data).hexdigest(),'source_bytes':len(data),
             'parent_document_id':'ibm-2024','family_id':doc['family_id'],
             'supported_concept_counts':dict(hits),'qualification_status':'owner_review_required',
             'frozen_source_or_assignment_changed':False,'formal_acceptance':False,'private_content_returned':False}
    target=folder/'supplement-receipt.json'
    with target.open('x',encoding='utf-8') as stream:json.dump(receipt,stream,ensure_ascii=False,indent=2)
    target.chmod(0o600)
    print(json.dumps(receipt))
    return 0


try:
    raise SystemExit(main())
except Exception as exc:
    print(json.dumps({'status':'supplement_preparation_failed','error_type':type(exc).__name__,'private_content_returned':False}))
    raise SystemExit(1)
