"""固定辅助脚本和 uv.lock 中的 Linux 原生 PDF wheel；不打包私有报告。"""

from pathlib import Path
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tomllib

import httpx

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend'))
from scripts.p3_build_seal_owner_package import archive


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    paths = subprocess.check_output(['git', 'ls-files'], cwd=ROOT).decode().splitlines() + ['.zcodeignore']
    mutable = {'README.md', 'TODO.md', 'docs/evaluation/p3/README.md', 'docs/implementation/README.md', 'scripts/p3_annotation_source_parts.py', 'scripts/p3_owner_annotation_workspace.py', 'scripts/p3_private_annotation_assist.py', 'scripts/p3_promote_annotation_draft.py', 'backend/tests/test_p3_private_annotation_assist.py', 'docs/evaluation/p3/private-annotation-assist-v1/guide.md'}
    baseline = {p: sha((ROOT / p).read_bytes()) for p in paths if p not in mutable and (ROOT / p).is_file()}
    if not (BASE / 'protected-baseline.json').exists():
        (BASE / 'protected-baseline.json').write_bytes(encoded(baseline))
    else:
        original = json.loads((BASE / 'protected-baseline.json').read_bytes())
        if any(sha((ROOT / p).read_bytes()) != d for p, d in original.items()):
            raise ValueError('历史/用户文件漂移，不能重写基线')
    lock = (ROOT / 'backend/uv.lock').read_bytes()
    package = next(p for p in tomllib.loads(lock.decode())['package'] if p['name'] == 'pymupdf')
    wheel = next(w for w in package['wheels'] if w['url'].endswith('cp310-abi3-manylinux_2_28_x86_64.whl'))
    cache = ROOT / 'backend/var/p3-private-annotation-wheel'
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / wheel['url'].rsplit('/', 1)[1]
    if not target.exists():
        response = httpx.get(wheel['url'], follow_redirects=True, timeout=180)
        response.raise_for_status()
        if sha(response.content) != wheel['hash'].removeprefix('sha256:') or len(response.content) != wheel['size']:
            raise ValueError('wheel 与 uv.lock 摘要/大小不符')
        target.write_bytes(response.content)
    data = target.read_bytes()
    if sha(data) != wheel['hash'].removeprefix('sha256:'):
        raise ValueError('已缓存 wheel 摘要不符')
    base = (ROOT / 'backend/var/p3-owner-annotation-tools-v1/owner-annotation-tools.tar.gz').read_bytes()
    if sha(base) != '3316586c26ffeb0b78ede560615e9e96fbfc8b4951b3fc1b2e468dd5f659bd8f':
        raise ValueError('已部署负责人基础工具包摘要不符')
    files = {}
    with tarfile.open(fileobj=io.BytesIO(base), mode='r:gz') as tar:
        for member in tar.getmembers():
            if not member.isfile():
                raise ValueError('只接受普通归档成员')
            if member.name in ('package-manifest.json', 'package-files.sha256'):
                continue
            files[member.name] = tar.extractfile(member).read()
    files['scripts/p3_private_annotation_assist.py'] = (ROOT / 'scripts/p3_private_annotation_assist.py').read_bytes()
    files['scripts/p3_native_statement_cells.py'] = (ROOT / 'scripts/p3_native_statement_cells.py').read_bytes()
    files['scripts/p3_promote_annotation_draft.py'] = (ROOT / 'scripts/p3_promote_annotation_draft.py').read_bytes()
    for name in ('p3_owner_annotation_workspace.py', 'p3_annotation_source_parts.py'):
        files['scripts/' + name] = (ROOT / 'scripts' / name).read_bytes()
    files['prepare-source-part.py'] = (BASE / 'prepare-source-part.py').read_bytes()
    files['owner-workspace'] = files['owner-workspace'].replace(b'annotation-workspace-v1', b'annotation-workspace-v2')
    files['scripts/p2_original_html.py'] = (ROOT / 'scripts/p2_original_html.py').read_bytes()
    files['wheels/' + target.name] = data
    manifest = {'schema_version': 'p3-private-annotation-assist-package-v1',
                'source_sha256': {n: sha(d) for n, d in sorted(files.items())},
                'base_public_package_sha256': sha(base), 'uv_lock_sha256': sha(lock),
                'pdf_dependency': {'name': 'pymupdf', 'version': package['version'], 'url': wheel['url'],
                                   'sha256': sha(data), 'bytes': len(data)},
                'runtime_image': 'sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d',
                'private_report_bodies_included': False, 'independent_review_complete': False,
                'formal_acceptance': False}
    files['package-manifest.json'] = encoded(manifest)
    files['package-files.sha256'] = ''.join(sha(d) + '  ' + n + '\n' for n, d in sorted(files.items())).encode()
    compressed = archive(files)
    (output / 'annotation-assist.tar.gz').write_bytes(compressed)
    result = {**manifest, 'archive_sha256': sha(compressed), 'archive_bytes': len(compressed),
              'archive_files': len(files), 'install_directory': '/srv/fintrace-p3-annotation-assist-' + sha(compressed)[:16]}
    (output / 'build.json').write_bytes(encoded(result))
    evidence = BASE / ('build-' + sha(compressed)[:16] + '.json')
    if not evidence.exists():
        evidence.write_bytes(encoded(result))
    print(json.dumps({k: result[k] for k in ('archive_sha256', 'archive_bytes', 'install_directory', 'pdf_dependency')}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
