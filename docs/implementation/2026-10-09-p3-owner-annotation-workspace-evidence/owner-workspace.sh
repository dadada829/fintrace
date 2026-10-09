#!/bin/bash
# 只回传聚合状态；运行镜像和公开工具包固定，私有文件不复制到工程环境。
set -eu
if [ "$(id -u)" != 0 ]; then
    echo '{"status":"owner_entry_denied","private_content_returned":false}'
    exit 1
fi
tool_dir=$(cd -- "$(dirname -- "$0")" && pwd -P)
action=${1:-check}
shift "$(( $# > 0 ? 1 : 0 ))"
case "$action" in init|check|assemble) ;; *) exit 1 ;; esac
exec docker run --rm --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --user 0:0 \
    -e PYTHONPATH=/tools/backend:/tools \
    -v "$tool_dir:/tools:ro" \
    -v /root/fintrace-p3-holdout:/private:rw -w /tools \
    sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d \
    python scripts/p3_owner_annotation_workspace.py "$action" \
    --root /private --workspace annotation-workspace-v1 \
    --plan metadata/document-split-v3.json \
    --source-roster metadata/source-roster-snapshot-v2.json "$@"
