"""私有原件格式诊断；只输出门失败计数，不返回源格、引文或答案。"""

import json
import re
from collections import Counter
from pathlib import Path

import pymupdf

from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p3_private_annotation_assist import METRICS, compact, metric_from_label, statement_headings


def main():
    base = Path('/private')
    counts = {}
    raw = (base / 'incoming/ibm-2024.htm').read_bytes()
    dom = OriginalDOM(raw)
    contexts = {n.get('id'): n for n in dom.root.iter() if n.tag.split(':')[-1] == 'context'}
    locations = {}
    for table in dom.root.iter('table'):
        for cell, rc in dom.table_locations(table).items():
            locations[cell] = (table, rc)
    ctr = Counter()
    for tag in dom.root.iter('ix:nonfraction'):
        ctr['all_nonfraction'] += 1
        name = tag.get('name', '').split(':')[-1]
        code = next((k for k, spec in METRICS.items() if name in spec[0].split('|')), None)
        if code is None:
            continue
        ctr['supported_metric'] += 1
        context = contexts.get(tag.get('contextref'))
        if context is None:
            ctr['context_missing'] += 1
            continue
        if any(n.tag.split(':')[-1] in {'explicitmember','typedmember'} for n in context.iter()):
            ctr['dimensional_context'] += 1
            continue
        cell = dom.ancestor(tag, {'td','th'})
        if cell not in locations:
            ctr['outside_source_table'] += 1
            continue
        table, rc = locations[cell]
        positions = dom.table_locations(table)
        labels = [(n,p) for n,p in positions.items() if p[0] == rc[0] and p[1] < rc[1] and re.search('[A-Za-z]',text_of(n))]
        if not labels:
            ctr['no_row_label'] += 1
            continue
        label = min(labels,key=lambda x:x[1][1])[0]
        if not any(alias in compact(text_of(label)) for alias in METRICS[code][1]):
            ctr['label_alias_mismatch'] += 1
            continue
        ctr['matched_row_label'] += 1
        dates = {n.tag.split(':')[-1]:text_of(n) for n in context.iter()}
        end = dates.get('instant') or dates.get('enddate')
        headers = [(n,p) for n,p in positions.items() if p[0]<rc[0] and p[1]<=rc[1]<p[1]+int(n.get('colspan','1')) and end and end[:4] in text_of(n)]
        ctr['header_found' if headers else 'header_not_covering_value'] += 1
        ctr['display_numeric' if re.fullmatch(r'[\s,$()\-\d.]+',text_of(cell)) else 'display_nonnumeric'] += 1
    counts['ibm-2024'] = dict(ctr)
    tables = []
    for ordinal, table in enumerate(dom.root.iter('table')):
        positions = dom.table_locations(table)
        metrics = Counter(metric_from_label(text_of(n)) for n in positions)
        metrics.pop(None,None)
        if metrics:
            table_text = compact(text_of(table))
            tables.append({'ordinal':ordinal,'metrics':dict(metrics),'years':sorted(set(re.findall(r'20\d{2}',table_text))),
                           'million_marker':'million' in table_text,'consolidated_marker':'consolidated' in table_text,
                           'dollar_marker':'$' in table_text,'numeric_cells':sum(bool(re.fullmatch(r'[\s,$()\-\d.]+',text_of(n))) for n in positions)})
    counts['ibm_native_tables'] = tables
    full = compact(text_of(dom.root))
    counts['ibm_shape'] = {'tables':len(list(dom.root.iter('table'))),'text_length':len(full),
        'images':len(list(dom.root.iter('img'))),'iframes':len(list(dom.root.iter('iframe'))),
        'supported_names_casefold':sum(n.get('name','').split(':')[-1].lower() in {x.lower() for spec in METRICS.values() for x in spec[0].split('|')} for n in dom.root.iter()),
        'metric_mentions':{k:sum(full.count(a) for a in spec[1]) for k,spec in METRICS.items()},
        'consolidated_mentions':full.count('consolidated'),'million_mentions':full.count('million')}
    counts['ibm_metric_alias_counts'] = {alias:full.count(alias) for spec in METRICS.values() for alias in spec[1] if alias.isascii()}
    nearby = []
    for ordinal, table in enumerate(dom.root.iter('table')):
        positions = dom.table_locations(table)
        candidates = []
        for cell, rc in positions.items():
            label = compact(text_of(cell))
            codes = [key for key,spec in METRICS.items() if len(label)<150 and any(alias in label for alias in spec[1] if alias.isascii())]
            if not codes:
                continue
            row = [text_of(n) for n,p in positions.items() if p[0] == rc[0] and p[1]>rc[1]]
            candidates.append({'codes':codes,'label_chars':len(label),'label_has_unit':bool(re.search(r'million|billion|\$|usd',label)),
                'numeric_neighbors':sum(bool(re.fullmatch(r'[\s,$()\-\d.]+',x)) for x in row),'growth_label':'growth' in label})
        if candidates:
            nearby.append({'ordinal':ordinal,'rows':candidates,'years':sorted(set(re.findall(r'20\d{2}',text_of(table))))})
    counts['ibm_financial_row_shapes'] = nearby
    for key in ('ashare-601166-2023','ashare-002415-2023','ashare-600309-2023'):
        pdf = pymupdf.open(base / 'incoming' / (key+'.PDF'))
        ctr = Counter()
        heading_shapes = []
        for page in pdf:
            headings = statement_headings(page)
            if not headings:
                for block in page.get_text('dict')['blocks']:
                    for line in block.get('lines',[]):
                        line_text = compact(''.join(s['text'] for s in line['spans']))
                        if len(line_text)<80 and '合并' in line_text and ('资产负债表' in line_text or '利润表' in line_text):
                            headings.append((line['bbox'][1],line['bbox'][3],'consolidated'))
            if not headings:
                continue
            ctr['heading_pages'] += 1
            page_text = compact(page.get_text('text'))
            heading_shapes.append({'page':page.number+1,'words':len(page.get_text('words')),'images':len(page.get_images()),
                'metric_mentions':{k:sum(page_text.count(a) for a in spec[1] if not a.isascii()) for k,spec in METRICS.items()},
                'numeric_words':sum(bool(re.fullmatch(r'[-(\d,.]+\)?',w[4])) for w in page.get_text('words')),
                'year_mentions':page_text.count('2023')+page_text.count('2022')})
            for token in ('单位','人民币','百万元','千元','万元','币种'):
                ctr['unit_marker_'+token] += token in page_text
            for table in page.find_tables().tables:
                ctr['tables_on_heading_page'] += 1
                preceding = [h for h in headings if h[1] <= table.bbox[1]+2]
                if not preceding or max(preceding)[2] != 'consolidated':
                    continue
                ctr['consolidated_tables'] += 1
                pattern=r'单位(?:均为|为|[:：])((?:人民币)?(?:百万元|千元|万元|元))'
                ctr['current_unit_match'] += bool(re.search(pattern,re.sub(r'\s+','',page.get_text('text'))))
                for row in table.rows:
                    for box in row.cells:
                        if box and metric_from_label(page.get_text('text',clip=pymupdf.Rect(box))) is not None:
                            ctr['metric_cells'] += 1
        counts[key] = dict(ctr)
        counts[key+'_heading_shapes'] = heading_shapes
    print(json.dumps({'status':'private_format_profile','counts':counts,'private_content_returned':False},ensure_ascii=False))


try:
    main()
except Exception as exc:
    print(json.dumps({'status':'profile_failed','error_type':type(exc).__name__,'private_content_returned':False}))
    raise SystemExit(1)
