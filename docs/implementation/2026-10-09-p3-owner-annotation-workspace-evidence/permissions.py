# -*- coding: utf-8 -*-
"""VM 内只取文件 stat 和普通账号可读性，不读取标注内容（兼容系统 Python 2）。"""
from __future__ import print_function
import json
import os
import pwd
import stat
import subprocess


def read_denied(return_code, stderr):
    # 42 是 test -r 明确拒绝后专用退出码；runuser/启动错误不能计为权限拒绝。
    if stderr or return_code not in (0, 42):
        raise ValueError('role read probe execution failed')
    return return_code == 42


def main():
    root = '/root/fintrace-p3-holdout/annotation-workspace-v1'
    paths = [os.path.join(root, n) for n in os.listdir(root)]
    files = [p for p in paths if os.path.isfile(p)]
    bad = [p for p in files if os.lstat(p).st_uid != 0 or stat.S_IMODE(os.lstat(p).st_mode) != 0o600 or os.path.islink(p)]
    actors = {pwd.getpwuid(uid).pw_name: uid for uid in (1000, 1001, 1002)}
    if len(actors) != 3 or any(pwd.getpwnam(actor).pw_uid != uid for actor, uid in actors.items()):
        raise ValueError('role identity mismatch')
    denials = {}
    for actor in actors:
        denials[actor] = 0
        for path in files:
            child = subprocess.Popen(['runuser', '-u', actor, '--', '/bin/sh', '-c',
                                      'if test -r "$1"; then exit 0; else exit 42; fi', 'read-probe', path],
                                     cwd='/tmp', stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            stdout, stderr = child.communicate()
            if stdout:
                raise ValueError('role read probe unexpected output')
            denials[actor] += read_denied(child.returncode, stderr)
    result = {'files': len(files), 'root_owned_0600_files': len(files) - len(bad),
              'workspace_owner_uid': os.stat(root).st_uid,
              'workspace_mode': oct(stat.S_IMODE(os.stat(root).st_mode)),
              'ordinary_actor_uids': actors, 'ordinary_actor_read_denials': denials,
              'probe_execution_errors': 0,
              'private_drafts_exist': os.path.exists(os.path.join(root, 'drafts')),
              'formal_namespace_entries': len(os.listdir('/srv/fintrace-p3-sealed')),
              'private_content_returned': False, 'formal_acceptance': False,
              'engineering_privileged_isolation_verified': False}
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
