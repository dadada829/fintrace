# FTS / Postgres 16 确定性镜像（ADR-0030 方案 A）

本目录定义 FinTrace 全项目统一的 PostgreSQL 16 镜像：pgvector + **pg_jieba**
（中文分词）。所有环境（开发 / 测试 / CI / 验收）使用同一构建产物，
不允许任何环境回退到应用层分词或使用不同 schema 的 revision。

## 文件

| 文件 | 作用 |
|---|---|
| `Dockerfile` | 构建定义。基础镜像 digest、pg_jieba 与 cppjieba 源地址/校验值**构建时必须显式提供**，仓库不内置未核验源地址 |
| `build.sh` | 构建 + 容器内验证 + 指纹采集（镜像 label、扩展版本硬校验、词典 sha256），输出待回填的指纹块 |
| `versions.env.example` | 指纹登记模板；构建验证通过后复制为 `versions.env` 并填入实测值 |

## 上游与钉死版本（2026-10-05 核对）

- pg_jieba：<https://github.com/jaiminpan/pg_jieba>（cmake 构建；
  cppjieba 是 git 子模块，分词词典全部来自它）。开发库实测 `pg_jieba 1.1.1`
  与上游 master 的 control 文件（`default_version = '1.1.1'`、注释
  `a parser for full-text search of Chinese`）逐字一致。
- **三源都要钉**：依赖链是三层子模块（pg_jieba → libjieba/cppjieba →
  deps/limonp），codeload tarball 不含子模块内容，只拉一层装不出来
  （缺词典或缺 limonp，分词/编译直接坏）。
- 构建时还要显式传 PG16 头路径（`-DPostgreSQL_INCLUDE_DIR` 等）：基础镜像
  里有 PGDG 的 libpq-dev 18.6，CMake `FindPostgreSQL` 会挑中它而找不到
  16 的服务器类型头（`pg_type_d.h`），configure 直接失败。

## 构建（在有 docker 的环境执行；本仓库开发机不一定有）

```bash
cd infra/postgres
PG_JIEBA_SOURCE_URL=https://codeload.github.com/jaiminpan/pg_jieba/tar.gz/d0ffac8028328b2566a889ff4db3d74ba63d1b42 \
PG_JIEBA_SOURCE_SHA256=a7ee376de977b9aa6e5a867a5fbbadbaeab1b40233e90dcf6bd1214897d00fa5 \
CPPJIEBA_SOURCE_URL=https://codeload.github.com/yanyiwu/cppjieba/tar.gz/391121d5db0f31dd5ce9795d4d34812f20eeb25c \
CPPJIEBA_SOURCE_SHA256=c02907dbe41da72bba15cae39fe0b09bb6916ea03173f92090c4fc9e78c830f9 \
LIMONP_SOURCE_URL=https://codeload.github.com/yanyiwu/limonp/tar.gz/a269e34dc4948d5a9209e21a7887b52daa0d3e78 \
LIMONP_SOURCE_SHA256=54b77a01176815b70190ed5f546c32aeb47e6cce646d930d73cb02c5c465a912 \
PG_VECTOR_IMAGE_DIGEST=<pgvector/pgvector:pg16 的 digest，docker buildx imagetools inspect 可取；留空会警告并在指纹里记 unpinned> \
bash build.sh
```

三个源码 URL/校验值是**上游结构与开发库实例核对后的钉死值**（commit 级），
换版本 = 重新核对 + 新值，不是“顺手升个级”。构建完成后：把输出的指纹块人工
核对并填入 `versions.env`，再切换 `infra/docker-compose.yml` 的 `image:` 为
本目录镜像 digest。

## 当前状态（2026-10-05，镜像已构建、已推送 ACR）

- **镜像已构建并推送 ACR 个人版**：
  `crpi-i56p0n8zj6pcavvi.cn-shanghai.personal.cr.aliyuncs.com/fintrace/fintrace-pg16-fts:20261005`，
  registry manifest digest `sha256:832b8a6abf54644b6dec3712d048d849457650bf5370608906d7b5aa8857bf5d`
  （本地镜像 ID `sha256:cee69fb9…` 不同：manifest digest ≠ 本地 image ID，
  **compose/CI 按 registry digest 拉取**）。实测值见
  [versions.env](./versions.env)（build.sh 输出经人工核对填入，词典指纹经
  独立容器重算复核一致，push 后已按 digest 重新拉取复验）；
- 构建前在开发库所在机器（192.168.100.128）的保温容器内完成全链路预演：
  三源 sha256 校验 → cmake/make/make install → 临时 PG `CREATE EXTENSION`
  → extversion 1.1.1、分词输出与开发库 golden 一致；
- **各环境拉取**（密码只在 push 侧需要；拉公开/私有仓库按 ACR 访问控制）：
  `docker pull crpi-i56p0n8zj6pcavvi.cn-shanghai.personal.cr.aliyuncs.com/fintrace/fintrace-pg16-fts@sha256:832b8a6a…`；
  `infra/docker-compose.yml` 已切到该 digest，`init/00-extensions.sql` 已补
  `CREATE EXTENSION pg_jieba`；
- 开发库（目标实例）为 `postgres:16.14` 容器 + 手工安装的扩展（PG 16.15 +
  pg_jieba 1.1.1 + vector 0.8.6），与锁定镜像**版本不完全相同**（vector
  0.8.6 vs 0.8.7、PG 16.15 vs 16.14）——指纹以各自 manifest 分别记录，
  等价性核对走 [环境指纹探针](../../docs/reviews/2026-10-04-p3-env-fingerprint.md)
  的 golden 对照，不假设版本字符串一致即行为一致；
- **环境备注**：构建机（192.168.100.128）的 DNS 经宿主加速器给
  `*.aliyuncs.com` 返回假 IP（fd00::/198.18 段），已在 VM `/etc/hosts`
  按 DoH 真值钉住 `dockerauth.cn-hangzhou` 与 `crpi-…personal.cr` 两条；
  换机器/重装环境时若同类失败，先查 `getent ahosts`。

## 纪律

- 同一 Alembic revision 在所有环境产生同一 schema；`alembic check` 零漂移。
- 缺 pg_jieba、列/函数/索引不符合 revision、指纹与登记不符：阻断 FTS 候选
  发布与 CI/验收，不改 schema、不静默空结果（ADR-0030 §1/§6）。
- 词典与源版本变更 = 新 revision + 全量重算 + 索引更新（ADR-0030 §4）。

## 分词冷启动

[Compose](../docker-compose.yml) 让 PostgreSQL 主进程预加载 `pg_jieba`，Linux 下新建的后端进程继承已加载的词典。该配置沿用锁定镜像和默认词典路径。使用其他启动方式时，把 `pg_jieba` 加入现有的 `shared_preload_libraries` 列表。参数在 PostgreSQL 启动时生效，部署后用 `SHOW shared_preload_libraries` 核对。[锁定版本的初始化实现](https://github.com/jaiminpan/pg_jieba/blob/d0ffac8028328b2566a889ff4db3d74ba63d1b42/pg_jieba.c) · [PostgreSQL 16 预加载配置](https://www.postgresql.org/docs/16/runtime-config-client.html#GUC-SHARED-PRELOAD-LIBRARIES)
