"""只统计重叠字形与定位门，不回传文本或数值。"""
import json
import re
from collections import Counter
from pathlib import Path
import pymupdf
from scripts.p3_native_statement_cells import original_labels,original_headers,original_period_glyphs,header_year
from scripts.p3_private_annotation_assist import compact,original_number,statement_headings

pdf=pymupdf.open('/private/incoming/ashare-002415-2023.PDF')
results=[]
for page in pdf:
    if not statement_headings(page):continue
    words=page.get_text('words')
    counts=Counter(tuple(w[:5]) for w in words)
    unique=list({tuple(w[:5]):w for w in reversed(words)}.values())
    numeric=0
    for w in words:
        try:original_number(w[4]);numeric+=1
        except ValueError:pass
    headings=statement_headings(page)
    glyph_headers=original_period_glyphs(page,headings[0][1],page.rect.height)
    all_glyphs=original_period_glyphs(page,0,page.rect.height)
    results.append({'page':page.number+1,'words':len(words),'unique_box_text_words':len(unique),
                    'coincident_word_instances':sum(n-1 for n in counts.values()),
                    'raw_labels':len(original_labels(words)),'deduplicated_labels':len(original_labels(unique)),
                    'raw_headers':len(original_headers(words)),'unique_headers':len(original_headers(unique)),
                    'numeric_word_instances':numeric,'glyph_header_count':len(glyph_headers),
                    'distinct_glyph_header_years':len({header_year(h[4]) for h in glyph_headers}),
                    'glyph_headers_with_month_day':sum('月' in compact(h[4]) and '日' in compact(h[4]) for h in glyph_headers)})
    results[-1].update(all_glyph_headers=len(all_glyphs),date_headers_above_title_end=sum(h[1]<headings[0][1] for h in all_glyphs))
print(json.dumps({'status':'coincident_glyph_profile','pages':results,'private_content_returned':False}))
