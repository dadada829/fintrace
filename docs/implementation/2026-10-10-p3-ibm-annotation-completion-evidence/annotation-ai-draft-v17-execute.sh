set -eu
umask 077
test "$(id -u)" = 0
test ! -e "$2"
test ! -e "/root/fintrace-p3-holdout/$4"
printf '%s  %s\n' "$1" "$3" | sha256sum -c - >/dev/null
install -d -m 755 "$2"
tar -xzf "$3" -C "$2" 2>"/tmp/fintrace-annotation-tar-$1.log"
cd "$2"
sha256sum -c package-files.sha256 >/dev/null
docker run --rm --network none --user 0:0 -v "$2:/tools:rw" \
    sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d python -m pip install --no-index --no-deps --no-compile \
    --target /tools/vendor /tools/wheels/pymupdf-1.28.2-cp310-abi3-manylinux_2_28_x86_64.whl >"$2/dependency-install.log" 2>&1
chmod -R a+rX "$2"
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
    --user 0:0 -e PYTHONPATH=/tools/vendor:/tools/backend:/tools \
    -v "$2:/tools:ro" -v /root/fintrace-p3-holdout:/private:rw -w /tools \
    sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d python /tools/prepare-source-part.py \
    >"/root/fintrace-p3-holdout/source-part-preparation-v2.log" 2>&1
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
    --user 0:0 -e PYTHONPATH=/tools/vendor:/tools/backend:/tools \
    -v "$2:/tools:ro" -v /root/fintrace-p3-holdout:/private:rw -w /tools \
    sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d python scripts/p3_private_annotation_assist.py \
    --root /private --workspace annotation-workspace-v2 --run "$4" \
    >"/root/fintrace-p3-holdout/$4-execution.log" 2>&1 && exit_code=0 || exit_code=$?
if [ -f "/root/fintrace-p3-holdout/$4/aggregate.json" ]; then
    cat "/root/fintrace-p3-holdout/$4/aggregate.json"
else
    printf '{"status":"private_annotation_assist_failed","error_type":"RuntimeSetupError","private_content_returned":false,"independent_review_complete":false,"formal_acceptance":false}\n'
fi
exit "$exit_code"
