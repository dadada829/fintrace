"""记录此阶段质量门与公开来源审计；输出到新的目录，不覆盖历史证据。"""

from pathlib import Path
import hashlib
import json
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent
PYTHON = ROOT / 'backend/.venv/Scripts/python.exe'


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    commands = [
        ('ruff', [str(PYTHON), '-m', 'ruff', 'check', 'app', 'tests', 'migrations', '../scripts']),
        ('format', [str(PYTHON), '-m', 'ruff', 'format', '--check', 'app', 'tests', 'migrations', '../scripts']),
        ('mypy', [str(PYTHON), '-m', 'mypy', 'app', 'tests']),
        ('lock', [str(PYTHON), str(ROOT / 'scripts/precommit_backend.py'), 'lock']),
        ('unit', [str(PYTHON), '-m', 'pytest', '--junitxml=' + str(output / 'unit.xml')]),
        ('source-audit', [str(PYTHON), '-X', 'utf8', str(ROOT / 'scripts/p3_validate_public_train_dev.py'), '--packet-dir', str(ROOT / 'docs/evaluation/p3/public-train-dev-160-draft-v1'), '--output', str(output / 'source-audit.json')]),
    ]
    results = []
    for name, args in commands:
        completed = subprocess.run(args, cwd=ROOT / 'backend', capture_output=True)
        log = completed.stdout + completed.stderr
        (output / (name + '.log')).write_bytes(log.replace(b'\r\n', b'\n'))
        results.append({'check': name, 'command': args, 'cwd': str(ROOT / 'backend'), 'exit_code': completed.returncode})
        print(json.dumps(results[-1]), flush=True)
        if completed.returncode:
            break
    xml = output / 'unit.xml'
    if xml.exists():
        # pytest 的 XML 默认无末尾换行；与仓库文本钩子约定一致，保留全部 XML 内容。
        xml.write_bytes(xml.read_bytes().rstrip(b'\r\n') + b'\n')
    suites = ET.parse(xml).getroot() if xml.exists() else None
    totals = {key: sum(int(s.get(key, '0')) for s in suites.iter('testsuite'))
              for key in ('tests', 'failures', 'errors', 'skipped')} if suites is not None else None
    paths = ('scripts/p3_build_public_train_dev.py', 'scripts/p3_validate_public_train_dev.py',
             'backend/tests/test_p3_public_train_dev.py')
    summary = {'checks': results, 'unit': totals,
               'code_sha256': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths},
               'passed': len(results) == len(commands) and all(r['exit_code'] == 0 for r in results)}
    (output / 'quality.json').write_bytes(encoded(summary))
    print(json.dumps(summary), flush=True)
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
