"""原工作区和原六份输入逐字节核对；只输出分子/分母，不返回私有标注。"""

import json
from pathlib import Path

from scripts.p3_gold_contract import content_sha256
from scripts.p3_owner_annotation_workspace import read_object
from scripts.p3_seal_holdout import owner_file

root = Path('/private')
original = root / 'annotation-workspace-v1'
current = root / 'annotation-workspace-v2'
snapshot = read_object(owner_file(root, root / 'annotation-source-part-preparation-v1/original-workspace-sha256.json'))
metadata = read_object(owner_file(root, original / 'workspace.json'))
retained, authored, added = 0, 0, 0
for name, sha in snapshot.items():
    raw = owner_file(root, original / name)
    retained += content_sha256(raw) == sha
    if name.startswith('owner-'):
        old = read_object(raw)
        value = old['case'] or old['control']
        now = owner_file(root, current / name)
        if value is not None:
            authored += now == raw
        elif read_object(now)['case'] is not None:
            added += 1
sources = 0
for doc in metadata['documents']:
    suffix = '.htm' if doc['source_kind'] == 'html_filing' else '.PDF'
    sources += content_sha256(owner_file(root, root / 'incoming' / (doc['document_id'] + suffix))) == doc['source_sha256']
print(json.dumps({'original_workspace_files': len(snapshot), 'original_workspace_files_unchanged': retained,
                  'authored_original_items_unchanged': authored, 'new_positive_items': added,
                  'original_source_files_unchanged': sources, 'private_content_returned': False}))
