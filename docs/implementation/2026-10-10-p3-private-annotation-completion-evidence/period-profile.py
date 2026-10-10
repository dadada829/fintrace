"""仅统计原表期间声明的模板类别；不输出金额、实际日期或引文。"""
import json
import pymupdf
from scripts.p3_private_annotation_assist import compact,statement_headings

pdf=pymupdf.open('/private/incoming/ashare-002415-2023.PDF')
terms=('期末余额','年初余额','期初余额','本期发生额','上期发生额','本期金额','上期金额','期末数','期初数','年初数','本期数','上期数','上年同期数','本年','上年')
result=[]
for page in pdf:
    if not statement_headings(page):continue
    text=compact(page.get_text('text'))
    result.append({'page':page.number+1,'period_header_categories':{t:text.count(t) for t in terms if t in text}})
print(json.dumps({'status':'original_period_declaration_profile','pages':result,'private_content_returned':False},ensure_ascii=False))
