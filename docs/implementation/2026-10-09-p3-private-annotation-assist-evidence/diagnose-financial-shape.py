"""仅取原表几何/科目数量及单位/期间是否存在；不返回金额、标签或正文。"""
import json
import re
from pathlib import Path
import pymupdf
from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p3_private_annotation_assist import compact, metric_from_label

root = Path('/private')
metadata = json.loads((root / 'annotation-workspace-v1/workspace.json').read_bytes())
result = {}
for doc in metadata['documents']:
    key = doc['document_id']
    record = {'statement_candidate_pages': 0, 'line_tables': 0, 'text_tables': 0, 'metric_rows_line': 0,
              'metric_rows_text': 0, 'year_header_cells': 0, 'colon_unit_pages': 0, 'unit_phrase_pages': 0,
              'consolidated_title_html_tables': 0, 'financial_metric_html_cells': 0}
    if doc['source_kind'] == 'html_filing':
        if key != 'ibm-2024':
            continue
        dom = OriginalDOM((root / 'incoming' / (key + '.htm')).read_bytes())
        for table in dom.root.iter('table'):
            record['consolidated_title_html_tables'] += 'consolidated' in text_of(table).lower()
            record['financial_metric_html_cells'] += sum(metric_from_label(text_of(n)) is not None for n in table.iter() if n.tag in {'td', 'th'})
    else:
        pdf = pymupdf.open(root / 'incoming' / (key + '.PDF'))
        for i in range(len(pdf)):
            page = pdf.load_page(i)
            text = page.get_text('text')
            normalized = compact(text)
            if '合并资产负债表' not in normalized and '合并利润表' not in normalized:
                continue
            record['statement_candidate_pages'] += 1
            record['colon_unit_pages'] += bool(re.search(r'单位\s*[:：]\s*((?:人民币)?(?:百万元|千元|万元|元))', text))
            record['unit_phrase_pages'] += '人民币百万元' in normalized or '单位元' in normalized
            for strategy in ('lines', 'text'):
                tables = page.find_tables(strategy=strategy).tables
                record['line_tables' if strategy == 'lines' else 'text_tables'] += len(tables)
                for table in tables:
                    for row in table.rows:
                        for box in row.cells:
                            quote = page.get_text('text', clip=pymupdf.Rect(box)).strip() if box else ''
                            record['metric_rows_line' if strategy == 'lines' else 'metric_rows_text'] += metric_from_label(quote) is not None
                            record['year_header_cells'] += bool(re.search(r'202[23]', compact(quote)))
    result[key] = record
print(json.dumps({'structure_counts': result, 'private_content_returned': False}, sort_keys=True))
