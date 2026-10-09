# -*- coding: utf-8 -*-
"""VM 内核对六份冻结字节后收紧为 0600；不读取/返回正文（兼容系统 Python 2）。"""
from __future__ import print_function
import hashlib
import json
import os
import stat

root = '/root/fintrace-p3-holdout'
tool = '/srv/fintrace-p3-annotation-tools-3316586c26ffeb0b'
plan = json.load(open(tool + '/metadata/document-split-v3.json'))
expected = [d for d in plan['roster']['documents'] if d['exposure'] == 'owner_certified_unseen']
if os.geteuid() != 0 or len(expected) != 6:
    raise ValueError('owner identity or six frozen source metadata mismatch')
paths = []
for doc in expected:
    suffix = '.htm' if doc['source_kind'] == 'html_filing' else '.PDF'
    path = root + '/incoming/' + doc['document_id'] + suffix
    info = os.lstat(path)
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or os.path.islink(path):
        raise ValueError('source owner or ordinary-file requirement mismatch')
    digest = hashlib.sha256(open(path, 'rb').read()).hexdigest()
    if digest != doc['source_sha256']:
        raise ValueError('frozen source byte mismatch')
    paths.append((path, digest, stat.S_IMODE(info.st_mode)))
for path, digest, mode in paths:
    os.chmod(path, 0o600)
if any(hashlib.sha256(open(path, 'rb').read()).hexdigest() != digest for path, digest, mode in paths):
    raise ValueError('source bytes changed')
print(json.dumps({'source_files': len(paths), 'source_hashes_preserved': len(paths),
                  'original_modes': [oct(mode) for path, digest, mode in paths],
                  'root_owned_0600_files': sum(stat.S_IMODE(os.stat(path).st_mode) == 0o600 for path, digest, mode in paths),
                  'private_content_returned': False, 'ssh_changed': False}))
