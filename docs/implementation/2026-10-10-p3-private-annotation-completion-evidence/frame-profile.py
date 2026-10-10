"""只返回定位门的计数；无金额、日期、引文或坐标。"""
import json
import pymupdf
from scripts.p3_private_annotation_assist import statement_headings
from scripts.p3_native_statement_cells import original_labels,original_period_glyphs,statement_unit,header_year

pdf=pymupdf.open('/private/incoming/ashare-002415-2023.PDF')
results=[]
for page in pdf:
    headings=statement_headings(page)
    if not headings:continue
    all_words=page.get_text('words')
    for i,(y0,y1,scope) in enumerate(headings):
        bottom=headings[i+1][0] if i+1<len(headings) else page.rect.height
        words=[w for w in all_words if y1<=w[1]<bottom]
        headers=original_period_glyphs(page,max(0,y0-45),bottom)
        result={'page':page.number+1,'scope':scope,'selected_words':len(words),'selected_labels':len(original_labels(words)),
                'period_headers_in_frame':len(headers),'distinct_header_years_in_frame':len({header_year(h[4]) for h in headers}),
                'unit_declared_in_frame':statement_unit(page.get_text('text',clip=pymupdf.Rect(0,max(0,y0-45),page.rect.width,bottom))) is not None,
                'all_page_words':len(all_words),'all_page_labels':len(original_labels(all_words)),
                'headers_more_than_45_before_title':sum(h[3]<y0-45 for h in original_period_glyphs(page,0,page.rect.height))}
        results.append(result)
print(json.dumps({'status':'statement_frame_gate_profile','frames':results,'private_content_returned':False}))
