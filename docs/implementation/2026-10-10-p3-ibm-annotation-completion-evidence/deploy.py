"""私有 VM 中执行辅助标注；原件/逐项输出/错误仅留在 root 目录，工程只接收聚合。"""

from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent
KEY = 'C:/Users/wyh30/.ssh/fintrace_vm'
TARGET = 'root@192.168.100.128'
SSH = ['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes', '-o', 'ConnectTimeout=8', TARGET]
IMAGE = 'sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d'


def main():
    bundle = Path(sys.argv[1]).resolve()
    run_name = sys.argv[2]
    if not re.fullmatch('annotation-ai-draft-v[0-9]+', run_name):
        raise ValueError('运行版本名不安全')
    summary_path = BASE / (run_name + '-execution.json')
    if summary_path.exists():
        raise FileExistsError('版本执行收据已存在，禁止覆盖')
    manifest = json.loads((bundle / 'build.json').read_bytes())
    digest = manifest['archive_sha256']
    data = (bundle / 'annotation-assist.tar.gz').read_bytes()
    if not re.fullmatch('[0-9a-f]{64}', digest) or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('包摘要不符')
    directory = '/srv/fintrace-p3-annotation-assist-' + digest[:16]
    if directory != manifest['install_directory']:
        raise ValueError('安装目录不符')
    remote = '/tmp/fintrace-annotation-assist-' + digest + '.tar.gz'
    subprocess.run(['scp', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes',
                    str(bundle / 'annotation-assist.tar.gz'), TARGET + ':' + remote], check=True, capture_output=True)
    wheel = manifest['pdf_dependency']['url'].rsplit('/', 1)[1]
    shell = '''set -eu
umask 077
test "$(id -u)" = 0
test ! -e "$2"
test ! -e "/root/fintrace-p3-holdout/$4"
printf '%s  %s\\n' "$1" "$3" | sha256sum -c - >/dev/null
install -d -m 755 "$2"
tar -xzf "$3" -C "$2" 2>"/tmp/fintrace-annotation-tar-$1.log"
cd "$2"
sha256sum -c package-files.sha256 >/dev/null
docker run --rm --network none --user 0:0 -v "$2:/tools:rw" \\
    ''' + IMAGE + ''' python -m pip install --no-index --no-deps --no-compile \\
    --target /tools/vendor /tools/wheels/''' + wheel + ''' >"$2/dependency-install.log" 2>&1
chmod -R a+rX "$2"
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \\
    --user 0:0 -e PYTHONPATH=/tools/vendor:/tools/backend:/tools \\
    -v "$2:/tools:ro" -v /root/fintrace-p3-holdout:/private:rw -w /tools \\
    ''' + IMAGE + ''' python /tools/prepare-source-part.py \\
    >"/root/fintrace-p3-holdout/source-part-preparation-v2.log" 2>&1
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \\
    --user 0:0 -e PYTHONPATH=/tools/vendor:/tools/backend:/tools \\
    -v "$2:/tools:ro" -v /root/fintrace-p3-holdout:/private:rw -w /tools \\
    ''' + IMAGE + ''' python scripts/p3_private_annotation_assist.py \\
    --root /private --workspace annotation-workspace-v2 --run "$4" \\
    >"/root/fintrace-p3-holdout/$4-execution.log" 2>&1 && exit_code=0 || exit_code=$?
if [ -f "/root/fintrace-p3-holdout/$4/aggregate.json" ]; then
    cat "/root/fintrace-p3-holdout/$4/aggregate.json"
else
    printf '{"status":"private_annotation_assist_failed","error_type":"RuntimeSetupError","private_content_returned":false,"independent_review_complete":false,"formal_acceptance":false}\\n'
fi
exit "$exit_code"
'''
    (BASE / (run_name + '-execute.sh')).write_text(shell, encoding='utf-8', newline='\n')
    completed = subprocess.run(SSH + ['bash -s -- ' + digest + ' ' + directory + ' ' + remote + ' ' + run_name], input=shell.encode(), capture_output=True)
    # 这里的 stdout 只来自已知 aggregate.json；完整 stderr 不保存或返回，避免误读私有异常。
    result = json.loads(completed.stdout) if completed.stdout.strip() else {'status': 'remote_execution_failed', 'private_content_returned': False}
    record = {'archive_sha256': digest, 'install_directory': directory, 'run': run_name,
              'exit_code': completed.returncode, 'aggregate': result, 'ssh_stderr_bytes': len(completed.stderr),
              'private_execution_log_retained_on_vm': True, 'private_body_or_answers_returned': False}
    summary_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(record, ensure_ascii=False), flush=True)
    return 0 if completed.returncode in (0, 2) else 1


if __name__ == '__main__':
    raise SystemExit(main())
