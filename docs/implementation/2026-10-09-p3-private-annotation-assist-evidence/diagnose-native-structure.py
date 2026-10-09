"""VM 内仅返回抽取失败的结构计数；不返回标签、值、引文或问题。"""
import json
import re
from pathlib import Path
import pymupdf
from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p3_private_annotation_assist import METRICS, compact

root = Path('/private')
metadata = json.loads((root / 'annotation-workspace-v1/workspace.json').read_bytes())
result = {}
for doc in metadata['documents']:
    key = doc['document_id']
    if doc['source_kind'] == 'html_filing':
        dom = OriginalDOM((root / 'incoming' / (key + '.htm')).read_bytes())
        contexts = {n.get('id'): n for n in dom.root.iter() if n.tag.split(':')[-1] == 'context'}
        all_fractions = [n for n in dom.root.iter() if n.tag.split(':')[-1] == 'nonfraction']
        tags = [n for n in all_fractions if n.get('name', '').split(':')[-1] in {x for v in METRICS.values() for x in v[0].split('|')}]
        labels = currency = dimensional = annual = 0
        units = {n.get('id'): n for n in dom.root.iter() if n.tag.split(':')[-1] == 'unit'}
        for node in tags:
            context = contexts.get(node.get('contextref'))
            unit = units.get(node.get('unitref'))
            if context is not None:
                dimensional += any(n.tag.split(':')[-1] in {'explicitmember', 'typedmember'} for n in context.iter())
                dates = {n.tag.split(':')[-1]: text_of(n) for n in context.iter()}
                annual += 'instant' in dates or ('startdate' in dates and 'enddate' in dates)
            if unit is not None:
                currency += any(text_of(n).split(':')[-1] == 'USD' for n in unit.iter() if n.tag.split(':')[-1] == 'measure')
            labels += dom.ancestor(node, {'td', 'th'}) is not None
        result[key] = {'all_inline_nonfraction_tags': len(list(dom.root.iter('ix:nonfraction'))), 'all_namespace_nonfraction_tags': len(all_fractions), 'known_metric_tags': len(tags),
                       'context_definitions': len(contexts), 'unit_definitions': len(units), 'known_metric_tags_in_cells': labels,
                       'known_metric_usd_units': currency, 'known_metric_dimensioned': dimensional, 'known_metric_with_dates': annual}
    else:
        pdf = pymupdf.open(root / 'incoming' / (key + '.PDF'))
        normalized = [compact(pdf[i].get_text('text')) for i in range(len(pdf))]
        result[key] = {'pages': len(pdf), 'consolidated_balance_title_pages': sum('合并资产负债表' in text for text in normalized),
                       'consolidated_income_title_pages': sum('合并利润表' in text for text in normalized),
                       'consolidated_combined_title_pages': sum('合并及母公司资产负债表' in text or '合并和母公司资产负债表' in text for text in normalized),
                       'total_assets_label_pages': sum('资产总计' in text for text in normalized),
                       'current_year_label_pages': sum('2023' in text for text in normalized),
                       'native_complete_paragraph_pages': sum('。' in pdf[i].get_text('text') for i in range(len(pdf)))}
print(json.dumps({'structure_counts': result, 'private_content_returned': False}, sort_keys=True))
