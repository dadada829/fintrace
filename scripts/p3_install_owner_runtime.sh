#!/usr/bin/env bash
# 负责人在 CentOS 控制台执行；维持工程 root SSH 关闭，仅部署公开 pilot 环境。
set -euo pipefail
umask 077
test "$(id -u)" = 0
P3_PACKAGE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$P3_PACKAGE"
sha256sum -c package-files.sha256
test "$(uname -m)" = x86_64
/usr/sbin/sshd -T -C user=root,host=localhost,addr=192.168.100.1 | grep -qx 'permitrootlogin no'
id fintrace-engineer >/dev/null
P3_RUNTIME=/srv/fintrace-p3-runtime
P3_SEALED=/srv/fintrace-p3-sealed
P3_PILOT=/srv/fintrace-p3-role-pilot
for P3_TARGET in "$P3_RUNTIME" "$P3_SEALED" "$P3_PILOT"; do
  if test -e "$P3_TARGET" || test -L "$P3_TARGET"; then
    echo '部署目标已存在：停止，不覆盖代码、私有输入或消费历史。' >&2
    exit 2
  fi
done
for P3_ROLE in fintrace-runner fintrace-scorer; do
  if id "$P3_ROLE" >/dev/null 2>&1; then
    echo '角色已存在：停止，须核对实际部署状态。' >&2
    exit 2
  fi
done
# 用已缓存的迁移工具镜像，先绑定实际 image ID；不改变 CentOS 系统 Python。
P3_BASE_ID=$(docker image inspect python:3.11.14-slim --format '{{.Id}}')
P3_BASE_TAG="fintrace-p3-runtime-base:${P3_BASE_ID#sha256:}"
docker image tag "$P3_BASE_ID" "$P3_BASE_TAG"
printf 'FROM %s\nCOPY runtime-requirements.txt /requirements.txt\nRUN python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r /requirements.txt\n' "$P3_BASE_TAG" > Dockerfile.owner
docker build --pull=false -f Dockerfile.owner -t fintrace-p3-owner-runtime:task4-v1 .
P3_IMAGE_ID=$(docker image inspect fintrace-p3-owner-runtime:task4-v1 --format '{{.Id}}')
docker run --rm --network none "$P3_IMAGE_ID" python -c 'import sys; assert sys.version_info[:3] == (3,11,14)'
mkdir -m 700 "$P3_RUNTIME" "$P3_SEALED" "$P3_PILOT"
mkdir -m 700 "$P3_RUNTIME/package"
while read -r P3_SUM P3_NAME; do
  install -D -m 600 "$P3_PACKAGE/$P3_NAME" "$P3_RUNTIME/package/$P3_NAME"
done < package-files.sha256
install -m 600 package-files.sha256 "$P3_RUNTIME/package/package-files.sha256"
useradd --user-group --no-create-home --home-dir /nonexistent --shell /sbin/nologin fintrace-runner
useradd --user-group --no-create-home --home-dir /nonexistent --shell /sbin/nologin fintrace-scorer
printf '%s\n' "$P3_BASE_ID" > "$P3_RUNTIME/base-image-id"
printf '%s\n' "$P3_IMAGE_ID" > "$P3_RUNTIME/runtime-image-id"
docker run --rm --userns=host --network none --read-only --security-opt no-new-privileges \
  --pids-limit 64 --memory 512m --tmpfs /tmp:rw,nosuid,nodev,noexec \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$P3_RUNTIME/package:/work:ro" -v "$P3_PILOT:/pilot" \
  -v /etc/passwd:/etc/passwd:ro -v /etc/group:/etc/group:ro \
  -w /work "$P3_IMAGE_ID" python scripts/p3_owner_role_probe.py --root /pilot \
  > "$P3_RUNTIME/public-deployment-receipt.json"
# 核实宿主真实路径也可达，不能仅靠容器内挂载绕过父目录权限。
runuser -u fintrace-runner -- test -r "$P3_PILOT/batches/public-pilot/runner/input.json"
runuser -u fintrace-scorer -- test -r "$P3_PILOT/batches/public-pilot/scorer/input.json"
if runuser -u fintrace-engineer -- test -r "$P3_PILOT/batches/public-pilot/scorer/input.json"; then
  echo '工程侧可读评分输入：停止，不宣布部署通过。' >&2
  exit 1
fi
cat "$P3_RUNTIME/public-deployment-receipt.json"
echo '公开 pilot 与账号已部署；未初始化正式账本、未开放 Holdout。宿主机隔离仍未成立。'
