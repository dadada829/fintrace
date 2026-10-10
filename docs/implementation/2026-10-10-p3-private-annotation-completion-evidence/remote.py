"""固定 CentOS SSH 地址执行公开探针；仅保存聚合收据，私有错误留 VM。"""

import json
import ast
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).parent
SSH = ['ssh','-i','C:/Users/wyh30/.ssh/fintrace_vm','-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','ConnectTimeout=8','root@192.168.100.128']
TOOLS = '/srv/fintrace-p3-annotation-assist-756b88791a99fedd'
IMAGE = 'sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d'


def main():
    source = Path(sys.argv[1]).resolve()
    output = Path(sys.argv[2]).resolve()
    if output.exists():
        raise FileExistsError('聚合收据禁止覆盖')
    fetch = len(sys.argv)>3 and sys.argv[3]=='--fetch-official-supplement'
    network = 'bridge' if fetch else 'none'
    mount = 'rw' if fetch else 'ro'
    tools=TOOLS
    if '--tools' in sys.argv:
        version=sys.argv[sys.argv.index('--tools')+1]
        if not re.fullmatch('[0-9a-f]{16}',version):raise ValueError('工具版本名非法')
        tools='/srv/fintrace-p3-annotation-assist-'+version
    command = ('docker run --rm -i --network '+network+' --read-only --cap-drop ALL --security-opt no-new-privileges '
               '--user 0:0 -e PYTHONPATH=/tools/vendor:/tools/backend:/tools '
               '-v '+tools+':/tools:ro -v /root/fintrace-p3-holdout:/private:'+mount+' -w /tools '
               +IMAGE+' python - 2>/root/fintrace-p3-holdout/completion-profile-error.log')
    payload=source.read_bytes()
    if fetch:
        root=BASE.parents[2]
        tree=ast.parse((root/'scripts/p1_fetch_samples.py').read_text(encoding='utf-8'))
        assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='UA' for t in n.targets))
        agent=ast.literal_eval(assignment.value)
        payload=payload.decode().replace("'fintrace-local-evaluation/1.0'",repr(agent)).encode()
    result = subprocess.run(SSH+[command],input=payload,capture_output=True)
    lines = result.stdout.decode().splitlines()
    aggregate = json.loads(lines[-1]) if lines else {'status':'remote_profile_failed','private_content_returned':False}
    record = {'exit_code':result.returncode,'ssh_stderr_bytes':len(result.stderr),'aggregate':aggregate}
    output.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(record,ensure_ascii=False))
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
