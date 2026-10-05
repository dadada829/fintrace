#!/usr/bin/env bash
# FTS 镜像构建与环境指纹采集（ADR-0030 采纳后动作第 1 步）。
#
# 职责：
# 1. 校验必填参数（源地址/校验值缺失即拒绝构建——ADR-0030 的"缺扩展不静默"精神）；
# 2. 以**内容寻址**构建：固定基础镜像 digest + 源码 sha256，不带缓存（--no-cache）；
# 3. 启动容器做真实验证：CREATE EXTENSION、扩展版本硬校验（1.1.1，不等即停）、
#    分词行为、词典文件 sha256；
# 4. 输出指纹块，由人工（或 CI）回填 infra/postgres/versions.env。
#
# 2026-10-05 修订：pg_jieba 的上游结构是 cmake 构建 + **三层子模块**
# （pg_jieba → libjieba/cppjieba → deps/limonp，词典与 limonp 工具全部来自
# 子模块，tarball 不含子模块内容），构建改为三源（build.sh 与 Dockerfile
# 同步）；词典指纹 glob 原来按 '*pg_jieba*' 路径匹配，而安装后的词典文件叫
# jieba_base.dict / jieba_hmm.model / jieba_user.dict / jieba.stop /
# jieba.idf（落在 tsearch_data，路径里没有 pg_jieba）——原写法会把最重要
# 的分词资源整个漏掉，已改为按 tsearch_data/jieba* 匹配。
#
# 不在本脚本里自动改 compose / versions.env：digest 与词典指纹必须先被人核对
# （历史教训：TodoWrite 式"自动登记"会把未核验值写成事实）。
set -euo pipefail

cd "$(dirname "$0")/.."

: "${PG_JIEBA_SOURCE_URL:?必填：pg_jieba 源码地址（tarball，按 commit 钉死）}"
: "${PG_JIEBA_SOURCE_SHA256:?必填：pg_jieba 源码 sha256}"
: "${CPPJIEBA_SOURCE_URL:?必填：cppjieba 源码地址（pg_jieba 的子模块，词典来源）}"
: "${CPPJIEBA_SOURCE_SHA256:?必填：cppjieba 源码 sha256}"
: "${LIMONP_SOURCE_URL:?必填：limonp 源码地址（cppjieba 的 deps/limonp 子模块）}"
: "${LIMONP_SOURCE_SHA256:?必填：limonp 源码 sha256}"
: "${PG_JIEBA_EXPVERSION:=1.1.1}"
: "${IMAGE_NAME:=fintrace/pg16-fts}"
: "${IMAGE_TAG:=$(date +%Y%m%d)}"
: "${PG_VECTOR_IMAGE:=pgvector/pgvector:pg16}"
# 基础镜像 digest 可选但强烈建议提供：留空 = FROM 可变 tag，重复构建可能拿到不同基础
: "${PG_VECTOR_IMAGE_DIGEST:=}"

if [ -z "${PG_VECTOR_IMAGE_DIGEST}" ]; then
    echo "警告：PG_VECTOR_IMAGE_DIGEST 未提供——基础镜像是可变 tag ${PG_VECTOR_IMAGE}，" >&2
    echo "      本次记录的 base_digest 只是拉取时点的镜像 ID；正式指纹必须补 digest 重构建。" >&2
fi

echo "== 构建镜像（no-cache，内容寻址） =="
docker build \
    --no-cache \
    --build-arg PG_JIEBA_SOURCE_URL="${PG_JIEBA_SOURCE_URL}" \
    --build-arg PG_JIEBA_SOURCE_SHA256="${PG_JIEBA_SOURCE_SHA256}" \
    --build-arg CPPJIEBA_SOURCE_URL="${CPPJIEBA_SOURCE_URL}" \
    --build-arg CPPJIEBA_SOURCE_SHA256="${CPPJIEBA_SOURCE_SHA256}" \
    --build-arg LIMONP_SOURCE_URL="${LIMONP_SOURCE_URL}" \
    --build-arg LIMONP_SOURCE_SHA256="${LIMONP_SOURCE_SHA256}" \
    --build-arg PG_VECTOR_IMAGE="${PG_VECTOR_IMAGE}" \
    --build-arg PG_VECTOR_IMAGE_DIGEST="${PG_VECTOR_IMAGE_DIGEST}" \
    -t "${IMAGE_NAME}:${IMAGE_TAG}" \
    -f postgres/Dockerfile postgres

DIGEST="$(docker image inspect "${IMAGE_NAME}:${IMAGE_TAG}" --format '{{.Id}}')"
BASE_DIGEST="$(docker image inspect "${PG_VECTOR_IMAGE}" --format '{{.Id}}' || echo unknown)"
echo "final_digest=${DIGEST}"
echo "base_digest=${BASE_DIGEST}"

echo "== 容器内验证（扩展可用 + 版本硬校验 + 分词行为 + 词典指纹） =="
CID="$(docker run -d -e POSTGRES_PASSWORD=probe "${IMAGE_NAME}:${IMAGE_TAG}")"
trap 'docker rm -f "${CID}" >/dev/null 2>&1 || true' EXIT
for i in $(seq 1 30); do
    docker exec "${CID}" pg_isready -U postgres >/dev/null 2>&1 && break
    sleep 1
done
docker exec "${CID}" psql -U postgres -v ON_ERROR_STOP=1 -c \
    "CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS pg_jieba;"

EXTVER="$(docker exec "${CID}" psql -U postgres -tAc \
    "SELECT extversion FROM pg_extension WHERE extname='pg_jieba'")"
VECVER="$(docker exec "${CID}" psql -U postgres -tAc \
    "SELECT extversion FROM pg_extension WHERE extname='vector'")"
if [ "${EXTVER}" != "${PG_JIEBA_EXPVERSION}" ]; then
    echo "pg_jieba 扩展版本 ${EXTVER} != 期望 ${PG_JIEBA_EXPVERSION}：拒绝登记指纹" >&2
    exit 1
fi
echo "pg_jieba=${EXTVER} vector=${VECVER}"

docker exec "${CID}" psql -U postgres -v ON_ERROR_STOP=1 -c \
    "SELECT to_tsvector('jiebacfg', '归属于母公司股东的净利润 416,161 百万元');"
# 词典/资源指纹：安装后的 jieba* 词典落在 tsearch_data（路径里没有 pg_jieba，
# 按文件名匹配；见文件头修订说明）
DICT_SHA="$(docker exec "${CID}" bash -c \
    "find /usr/share/postgresql -path '*/tsearch_data/*' -name 'jieba*' -type f | sort | xargs -r sha256sum | sha256sum" || true)"
echo "dict_dir_sha256=${DICT_SHA}"

cat <<EOF

== 回填以下指纹到 infra/postgres/versions.env（人工核对后） ==
IMAGE_NAME=${IMAGE_NAME}
IMAGE_TAG=${IMAGE_TAG}
final_digest=${DIGEST}
base_image=${PG_VECTOR_IMAGE}
base_digest=${BASE_DIGEST}
base_image_digest=${PG_VECTOR_IMAGE_DIGEST:-unpinned}
pg_jieba_url=${PG_JIEBA_SOURCE_URL}
pg_jieba_sha256=${PG_JIEBA_SOURCE_SHA256}
pg_jieba_extversion=${EXTVER}
cppjieba_url=${CPPJIEBA_SOURCE_URL}
cppjieba_sha256=${CPPJIEBA_SOURCE_SHA256}
limonp_url=${LIMONP_SOURCE_URL}
limonp_sha256=${LIMONP_SOURCE_SHA256}
vector_extversion=${VECVER}
dict_dir_sha256=${DICT_SHA}
EOF
