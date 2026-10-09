"""从固定公开 NVIDIA 原件截取原 DOM 财务表/上下文，供无网络回归；不读私有源。"""

from pathlib import Path
import hashlib
import json
import sys
from xml.etree.ElementTree import tostring

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend'))
from scripts.p2_original_html import OriginalDOM, text_of


def main():
    raw = (ROOT / 'backend/var/samples/p3-public-source-completion-v1/nvda-2024.htm').read_bytes()
    expected = '04b77516be52fbf7050119fb9a1bab10d93475c6fbd1945f56874aad91f6e5e9'
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('公开原件摘要不符')
    dom = OriginalDOM(raw)
    relevant = {'Assets', 'Liabilities', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'NetIncomeLoss', 'OperatingIncomeLoss'}
    tables = [t for t in dom.root.iter('table') if any(n.get('name', '').split(':')[-1] in relevant for n in t.iter())]
    resources = [n for n in dom.root.iter() if n.tag == 'ix:resources']
    dei = [n for n in dom.root.iter() if n.get('name', '').split(':')[-1] in {'DocumentPeriodEndDate', 'DocumentFiscalYearFocus'}]
    parts = [tostring(n, encoding='utf-8') for n in [*resources, *dei, *tables]]
    excerpt = b'<html><body>' + b'\n'.join(parts) + b'</body></html>\n'
    # 测试 excerpt 是独立字节身份；遵守仓库文本钩子，保留数值/属性/归一化原文。
    excerpt = b'\n'.join(line.rstrip(b' \t\r') for line in excerpt.split(b'\n')).rstrip(b'\n') + b'\n'
    output = ROOT / 'backend/tests/fixtures/p3/annotation-assist'
    output.mkdir(parents=True, exist_ok=True)
    target = output / 'nvda-public-native-excerpt.htm'
    if target.exists() and target.read_bytes() != excerpt:
        raise ValueError('公开原件逐字重建与现有 excerpt 不符，禁止覆盖')
    if not target.exists():
        target.write_bytes(excerpt)
    manifest = {'schema_version': 'p3-public-native-excerpt-fixture-v1',
                'full_source_sha256': expected,
                'full_source_url': 'https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm',
                'excerpt_sha256': hashlib.sha256(excerpt).hexdigest(),
                'excerpt_bytes': len(excerpt), 'original_tables_included': len(tables),
                'method': '原 DOM 子树序列化，按文本钩子清除行末空白；数值/属性/归一化引用保持；excerpt 是独立字节身份，不冒充全报告 hash',
                'original_report_end_display': [text_of(n) for n in dei if n.get('name', '').split(':')[-1] == 'DocumentPeriodEndDate'],
                'private_report_body_read': False}
    (output / 'provenance.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(manifest), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
