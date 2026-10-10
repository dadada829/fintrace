"""本阶段质量门与真实公开原件回归；输出目录必须新建。"""

from pathlib import Path
import hashlib
import json
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
PYTHON = ROOT / 'backend/.venv/Scripts/python.exe'


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    commands = [
        ('ruff', [str(PYTHON), '-m', 'ruff', 'check', 'app', 'tests', 'migrations', '../scripts']),
        ('format', [str(PYTHON), '-m', 'ruff', 'format', '--check', 'app', 'tests', 'migrations', '../scripts']),
        ('mypy', [str(PYTHON), '-m', 'mypy', 'app', 'tests']),
        ('lock', [str(PYTHON), str(ROOT / 'scripts/precommit_backend.py'), 'lock']),
        ('targeted', [str(PYTHON), '-m', 'pytest', 'tests/test_p3_private_annotation_assist.py', 'tests/test_p3_owner_annotation_workspace.py', '--junitxml=' + str(output / 'targeted.xml')]),
        ('unit', [str(PYTHON), '-m', 'pytest', '--junitxml=' + str(output / 'unit.xml')]),
    ]
    results = []
    for name, args in commands:
        completed = subprocess.run(args, cwd=ROOT / 'backend', capture_output=True)
        (output / (name + '.log')).write_bytes((completed.stdout + completed.stderr).replace(b'\r\n', b'\n'))
        results.append({'check': name, 'command': args, 'cwd': str(ROOT / 'backend'), 'exit_code': completed.returncode})
        print(json.dumps(results[-1]), flush=True)
        if completed.returncode:
            break
    totals = {}
    for name in ('targeted', 'unit'):
        xml = output / (name + '.xml')
        if xml.exists():
            xml.write_bytes(xml.read_bytes().rstrip(b'\r\n') + b'\n')
            suites = ET.parse(xml).getroot()
            totals[name] = {key: sum(int(s.get(key, '0')) for s in suites.iter('testsuite'))
                            for key in ('tests', 'failures', 'errors', 'skipped')}
    paths = ('scripts/p3_annotation_source_parts.py', 'scripts/p3_owner_annotation_workspace.py', 'scripts/p3_private_annotation_assist.py', 'scripts/p3_promote_annotation_draft.py', 'scripts/p3_native_statement_cells.py',
             'backend/tests/test_p3_private_annotation_assist.py',
             'backend/tests/fixtures/p3/annotation-assist/nvda-public-native-excerpt.htm',
             'backend/tests/fixtures/p3/annotation-assist/provenance.json')
    summary = {'checks': results, **totals,
               'code_and_fixture_sha256': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths},
               'passed': len(results) == len(commands) and all(r['exit_code'] == 0 for r in results)}
    (output / 'quality.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(summary), flush=True)
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
