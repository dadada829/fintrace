"""CentOS 内建立附件草案工作区副本；原六份、旧工作区和 55 项内容不覆盖。"""

import json
from pathlib import Path

from scripts.p3_annotation_source_parts import SourcePart, extend_metadata, verify_part_link
from scripts.p3_gold_contract import Document, content_sha256
from scripts.p3_owner_annotation_workspace import frozen_metadata, prepare_root, read_object
from scripts.p3_seal_holdout import owner_file
from scripts.p3_split_contract import DocumentPlan
from scripts.p3_split_gold import write_new


def main():
    root = prepare_root(Path('/private'))
    old = root / 'annotation-workspace-v1'
    plan = DocumentPlan.model_validate_json(Path('metadata/document-split-v3.json').read_bytes())
    source = read_object(Path('metadata/source-roster-snapshot-v2.json').read_bytes())
    metadata = frozen_metadata(root, old, plan, source)
    parent = next(Document.model_validate(d) for d in metadata['documents'] if d['document_id'] == 'ibm-2024')
    authorization = {'user_message': '你使用啊', 'scope': '使用 IBM 同次 SEC 申报的官方财务附件，补齐剩余 6 条私有正例草案',
                     'source_url': 'https://www.sec.gov/Archives/edgar/data/51143/000005114325000015/ibm-20241231_d2.htm',
                     'historical_exposure_or_independent_review_attested': False}
    authorization_bytes = (json.dumps(authorization, ensure_ascii=False, indent=2) + '\n').encode()
    child = parent.model_copy(update={
        'document_id': 'ibm-2024-financial-part',
        'source_sha256': '141b66f3a6580cd937f0f104dd9f47394ef9c0d38fd68a6908cc6fd1bc1571b9',
        'source_url': authorization['source_url'],
    })
    part = SourcePart(parent_document_id=parent.document_id, document=child, report_year=2024,
                      private_source_path='annotation-source-supplements-v1/ibm-20241231_d2.htm',
                      use_authorization_sha256=content_sha256(authorization_bytes),
                      qualification_status='owner_history_confirmation_pending')
    verify_part_link(parent, owner_file(root, root / 'incoming/ibm-2024.htm'), part,
                     owner_file(root, root / part.private_source_path))
    updated = extend_metadata(metadata, [part], 'annotation-ai-draft-v15')
    originals = {p.name: owner_file(root, p) for p in old.iterdir() if p.is_file()}
    new = root / 'annotation-workspace-v2'
    if new.exists():
        if read_object(owner_file(root, new / 'workspace.json')) != updated:
            raise ValueError('existing_source_part_workspace_drift')
        for name, raw in originals.items():
            if name.startswith('owner-') and (read_object(raw).get('case') or read_object(raw).get('control')) is not None:
                if owner_file(root, new / name) != raw:
                    raise ValueError('original_authored_work_drift')
        print(json.dumps({'status': 'source_part_workspace_already_prepared', 'private_content_returned': False}))
        return
    new.mkdir(mode=0o700)
    for name, raw in originals.items():
        if name == 'workspace.json':
            continue
        with (new / name).open('xb') as stream:
            stream.write(raw)
        (new / name).chmod(0o600)
    write_new(new / 'workspace.json', updated)
    receipt_dir = root / 'annotation-source-part-preparation-v1'
    receipt_dir.mkdir(mode=0o700)
    with (receipt_dir / 'use-authorization.json').open('xb') as stream:
        stream.write(authorization_bytes)
    (receipt_dir / 'use-authorization.json').chmod(0o600)
    write_new(receipt_dir / 'original-workspace-sha256.json', {name: content_sha256(raw) for name, raw in originals.items()})
    if any(owner_file(root, old / name) != raw for name, raw in originals.items()):
        raise ValueError('original_workspace_changed_during_copy')
    result = {'status': 'source_part_workspace_prepared', 'workspace': new.name,
              'original_workspace_files_preserved': len(originals), 'copied_work_item_files': 61,
              'original_report_files': 6, 'supplementary_source_files': 1,
              'supplementary_source_qualification_complete': False,
              'new_report_denominator': False, 'independent_review_declarations_written': 0,
              'formal_acceptance': False, 'private_content_returned': False}
    write_new(receipt_dir / 'aggregate.json', result)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
