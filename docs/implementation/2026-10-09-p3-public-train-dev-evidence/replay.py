"""重建当前公开包并比对逐字结果；同时捕获真实重复披露的 DOM 定位证明。"""

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend'))

from app.ingest.parser import parse_document
import pymupdf
from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p3_build_public_train_dev import build, preregistered
from scripts.p3_gold_contract import content_sha256, normalize_quote


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    packet = ROOT / 'docs/evaluation/p3/public-train-dev-160-draft-v1'
    rebuilt = output / 'packet'
    result = build(ROOT, rebuilt)
    checks = {
        p.name: p.read_bytes() == (packet / p.name).read_bytes()
        for p in rebuilt.iterdir()
    }
    p2, _, _, _ = preregistered(ROOT)
    doc = next(d for d in p2['documents'] if d['document_id'] == 'meta-2024')
    raw = (ROOT / doc['artifact']['path']).read_bytes()
    dom = OriginalDOM(raw)
    specs = json.loads((ROOT / 'docs/evaluation/p3/public-train-dev-text-specs-v1.json').read_bytes())
    spec = next(s for s in specs['specs'] if s['text_id'] == 'meta-2024-1')
    nodes = [n for n in dom.root.iter() if n.tag in ('div', 'p')
             and dom.ancestor(n, {'table'}) is None
             and not any(c.tag in ('div', 'p') for c in list(n))
             and normalize_quote(text_of(n)).startswith(normalize_quote(spec['replay']['prefix']))]
    if len(nodes) != 1:
        raise ValueError('真实原文段落不唯一')
    quote = normalize_quote(text_of(nodes[0]))
    parsed = parse_document(raw, filename='meta-2024.htm')
    blocks = [b for b in parsed.blocks if quote in normalize_quote(b.text)]
    proof = {
        'document_id': doc['document_id'], 'source_sha256': doc['artifact']['sha256'],
        'original_nodes': len(nodes), 'containing_blocks': len(blocks),
        'quote_sha256': content_sha256(quote.encode()),
        'blocks': [{'anchor': b.source_anchor, 'entire_text_equal': quote == normalize_quote(b.text)} for b in blocks],
        'selected_actual_dom_anchor': 'html[1]>body[1]>div[90]#1',
        'holdout_body_read': False,
    }
    if not any(b['anchor'] == proof['selected_actual_dom_anchor'] and b['entire_text_equal'] for b in proof['blocks']):
        raise ValueError('实际 DOM 链不对应完整原文')
    result.update({'files_byte_identical': checks, 'meta_dom_proof': proof,
                   'passed': all(checks.values())})
    pages = output / 'pages'
    pages.mkdir()
    selections = {
        'ashare-002594-2024': [28], 'ashare-600031-2024': [47],
        'ashare-600036-2024': [8, 10], 'ashare-600276-2024': [62, 157],
        'ashare-600519-2024': [7, 20, 58, 59], 'ashare-600585-2024': [90],
        'ashare-600660-2024': [11], 'ashare-601318-2024': [79],
    }
    documents = {d['document_id']: d for d in p2['documents']}
    for key, numbers in selections.items():
        source = ROOT / documents[key]['artifact']['path']
        if content_sha256(source.read_bytes()) != documents[key]['artifact']['sha256']:
            raise ValueError('原 PDF 摘要不符')
        with pymupdf.open(source) as pdf:
            for number in numbers:
                pdf[number - 1].get_pixmap(matrix=pymupdf.Matrix(1.2, 1.2)).save(pages / f'{key}-p{number}.png')
    result['rendered_original_pages'] = sum(len(ns) for ns in selections.values())
    (output / 'replay.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
