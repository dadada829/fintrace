# syntax=docker/dockerfile:1
# FTS 确定性镜像：pgvector/pgvector 基础 + pg_jieba（ADR-0030 方案 A）。
#
# 本文件是**构建定义**，不是已构建产物。规则（ADR-0030 已采纳）：
# - 基础镜像、pg_jieba 源 digest 在构建时显式提供并固定；仓库不内置未核验源地址；
# - 构建产物（镜像 digest、扩展版本、词典指纹）由 build.sh 采集后
#   回填 infra/postgres/versions.env，所有环境使用同一交付内容；
# - 缺 pg_jieba 的环境不降级为应用层分词（同 revision 不允许两套 schema）。
#
# 构建方式（2026-10-05 修订，实测上游结构后定稿）：
# pg_jieba 用 **cmake** 构建，且依赖链是**三层 git 子模块**——cppjieba
# （libjieba，词典来源）自己还带 deps/limonp 子模块。codeload tarball 不含
# 子模块内容，必须三源拉取后按子模块路径摆放（pg_jieba/libjieba 与
# pg_jieba/libjieba/deps/limonp）。原"单个 tarball + make"的写法跑不通：
# 上游没有 Makefile，且子模块目录在 tarball 里是空的。
#
# 用法见 infra/postgres/README.md。

ARG PG_VECTOR_IMAGE=pgvector/pgvector:pg16
ARG PG_VECTOR_IMAGE_DIGEST=

FROM ${PG_VECTOR_IMAGE}${PG_VECTOR_IMAGE_DIGEST:+@${PG_VECTOR_IMAGE_DIGEST}}

# pg_jieba 源与完整性（必填；ADR-0030 指纹表对应行）
ARG PG_JIEBA_SOURCE_URL
ARG PG_JIEBA_SOURCE_SHA256
# cppjieba（libjieba 子模块）源与完整性（必填；词典来源）
ARG CPPJIEBA_SOURCE_URL
ARG CPPJIEBA_SOURCE_SHA256
# limonp（cppjieba 的 deps/limonp 子模块）源与完整性（必填；日志/字符串工具）
ARG LIMONP_SOURCE_URL
ARG LIMONP_SOURCE_SHA256

RUN set -eu; \
    test -n "${PG_JIEBA_SOURCE_URL:-}" \
        || { echo "PG_JIEBA_SOURCE_URL 必填：ADR-0030 不内置未核验源地址"; exit 1; }; \
    test -n "${PG_JIEBA_SOURCE_SHA256:-}" \
        || { echo "PG_JIEBA_SOURCE_SHA256 必填：源码校验值缺失则拒绝构建"; exit 1; }; \
    test -n "${CPPJIEBA_SOURCE_URL:-}" \
        || { echo "CPPJIEBA_SOURCE_URL 必填：cppjieba 是 pg_jieba 的子模块（词典来源）"; exit 1; }; \
    test -n "${CPPJIEBA_SOURCE_SHA256:-}" \
        || { echo "CPPJIEBA_SOURCE_SHA256 必填：源码校验值缺失则拒绝构建"; exit 1; }; \
    test -n "${LIMONP_SOURCE_URL:-}" \
        || { echo "LIMONP_SOURCE_URL 必填：limonp 是 cppjieba 的子模块（deps/limonp）"; exit 1; }; \
    test -n "${LIMONP_SOURCE_SHA256:-}" \
        || { echo "LIMONP_SOURCE_SHA256 必填：源码校验值缺失则拒绝构建"; exit 1; }; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        build-essential cmake curl ca-certificates \
        postgresql-server-dev-16; \
    curl -fsSL "${PG_JIEBA_SOURCE_URL}" -o /tmp/pg_jieba.tar.gz; \
    curl -fsSL "${CPPJIEBA_SOURCE_URL}" -o /tmp/cppjieba.tar.gz; \
    curl -fsSL "${LIMONP_SOURCE_URL}" -o /tmp/limonp.tar.gz; \
    echo "${PG_JIEBA_SOURCE_SHA256}  /tmp/pg_jieba.tar.gz" | sha256sum -c -; \
    echo "${CPPJIEBA_SOURCE_SHA256}  /tmp/cppjieba.tar.gz" | sha256sum -c -; \
    echo "${LIMONP_SOURCE_SHA256}  /tmp/limonp.tar.gz" | sha256sum -c -; \
    mkdir -p /tmp/pg_jieba_src; \
    tar -xzf /tmp/pg_jieba.tar.gz -C /tmp/pg_jieba_src --strip-components=1; \
    mkdir -p /tmp/pg_jieba_src/libjieba/deps; \
    tar -xzf /tmp/cppjieba.tar.gz -C /tmp/pg_jieba_src/libjieba --strip-components=1; \
    mkdir -p /tmp/pg_jieba_src/libjieba/deps/limonp; \
    tar -xzf /tmp/limonp.tar.gz -C /tmp/pg_jieba_src/libjieba/deps/limonp --strip-components=1; \
    cd /tmp/pg_jieba_src; \
    mkdir build; cd build; \
    cmake .. \
        -DPostgreSQL_PG_CONFIG=/usr/lib/postgresql/16/bin/pg_config \
        -DPostgreSQL_CONFIG=/usr/lib/postgresql/16/bin/pg_config \
        -DPostgreSQL_INCLUDE_DIR=/usr/include/postgresql/16/server \
        -DPostgreSQL_TYPE_INCLUDE_DIR=/usr/include/postgresql/16/server/catalog; \
    make; \
    make install; \
    cd /; \
    rm -rf /tmp/pg_jieba_src /tmp/pg_jieba.tar.gz /tmp/cppjieba.tar.gz /tmp/limonp.tar.gz; \
    apt-get purge -y build-essential cmake postgresql-server-dev-16; \
    apt-get autoremove -y; \
    rm -rf /var/lib/apt/lists/*

# 校验值记录：构建参数固化为镜像 label，供 build.sh、verify 与 manifest 核对
LABEL org.fintrace.fts.pg_jieba_url="${PG_JIEBA_SOURCE_URL}"
LABEL org.fintrace.fts.pg_jieba_sha256="${PG_JIEBA_SOURCE_SHA256}"
LABEL org.fintrace.fts.cppjieba_url="${CPPJIEBA_SOURCE_URL}"
LABEL org.fintrace.fts.cppjieba_sha256="${CPPJIEBA_SOURCE_SHA256}"
LABEL org.fintrace.fts.limonp_url="${LIMONP_SOURCE_URL}"
LABEL org.fintrace.fts.limonp_sha256="${LIMONP_SOURCE_SHA256}"
