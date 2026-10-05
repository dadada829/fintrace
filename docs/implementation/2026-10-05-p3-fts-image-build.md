# P3 步骤 3 续：FTS 确定性镜像构建与指纹登记（2026-10-05）

> 范围：[ADR-0030](../adr/0030-p3-fts-environment-and-persistence.md)（已采纳）
> 采纳后动作第 1 步——"先供给并核验冻结镜像"（§5 发布顺序）。构建定义在
> [FTS 步骤记录](./2026-10-04-p3-fts-step.md) 同日落盘，本记录是构建执行与
> 指纹登记的结果。

## 交付清单

| 产物 | 内容 |
|---|---|
| `infra/postgres/Dockerfile` | 三源构建定义：pg_jieba（cmake）+ cppjieba 子模块 + limonp 子模块，逐源 sha256 校验，PG16 头路径显式化，三个源 URL/校验值固化为镜像 label |
| `infra/postgres/build.sh` | 构建 + 容器内验证（CREATE EXTENSION、**扩展版本硬校验**、分词实测、词典五文件指纹）+ 指纹块输出 |
| `infra/postgres/versions.env` | **已登记实测指纹**（build.sh 输出经人工核对填入） |
| `infra/postgres/README.md` | 上游钉死版本、构建命令、当前状态与剩余步骤 |

## 过程中发现并修复的四个坑（都会让首次构建失败或指纹失效）

1. **构建方式错**：pg_jieba 没有 Makefile，是 cmake 构建——原定义里的
   `make PG_CONFIG=…` 必挂；
2. **子模块是两层不是一层**：依赖链 pg_jieba → libjieba（cppjieba，词典来源）
   → deps/limonp，codeload tarball 不含子模块内容，单源/双源都装不出来；
3. **CMake 挑错 libpq**：基础镜像带 PGDG 的 libpq-dev 18.6，FindPostgreSQL
   认它导致 `PostgreSQL_TYPE_INCLUDE_DIR-NOTFOUND`——显式传 PG16 server /
   catalog 头路径后 configure 通过（实测认到 16.15）；
4. **词典指纹 glob 失效**：原按路径含 `pg_jieba` 匹配，安装后的词典叫
   `jieba_base.dict`/`jieba_hmm.model`/`jieba_user.dict`/`jieba.stop`/
   `jieba.idf`（落 tsearch_data，路径里没有 pg_jieba）——会把最核心的分词
   资源整个漏掉；改为 `tsearch_data/jieba*`，并在 build.sh 加了
   **扩展版本硬校验**（非 1.1.1 拒绝出指纹）。

## 钉死的三个源码（commit 级 + sha256，与开发库实例核对）

| 源 | commit | sha256 |
|---|---|---|
| jaiminpan/pg_jieba | `d0ffac8` | `a7ee376d…d00fa5` |
| yanyiwu/cppjieba | `391121d` | `c02907db…830f9` |
| yanyiwu/limonp | `a269e34` | `54b77a01…65a912` |

佐证：开发库 `pg_jieba 1.1.1` 的 control 注释与上游逐字一致；pg_jieba
master 的子模块指针即上述 cppjieba/limonp 提交。

## 验证结果（真实运行）

- **构建机**：开发库所在机器 192.168.100.128（Docker 26.1.4，root via SSH）；
- **构建**：`build.sh` 三源 + 基础镜像 digest 钉死（`pgvector/pgvector:pg16
  @sha256:7b822b0a…`），no-cache 构建成功；
- **容器内验证**：`CREATE EXTENSION vector/pg_jieba` 成功；
  **pg_jieba=1.1.1、vector=0.8.7**（版本硬校验通过）；分词实测
  `'归属于母公司股东的净利润 416,161 百万元' → 归属于/母公司/股东/的/
  净利润/416/161/百万元`，与开发库 golden 一致；
- **指纹**：本地镜像 ID `sha256:cee69fb9…`；词典五文件齐全，
  `dict_dir_sha256=32ac6dfa…` **经独立容器重算复核一致**；三个源 URL/校验值
  已固化为镜像 label（`docker image inspect` 实测在位）；
- **推送 ACR 个人版并复验**：`crpi-i56p0n8zj6pcavvi.cn-shanghai.personal.cr.
  aliyuncs.com/fintrace/fintrace-pg16-fts:20261005`，registry manifest
  digest `sha256:832b8a6a…`（push 返回值，已登记 versions.env）；推送后
  **按 digest 重新拉取复验**（镜像就绪、词典五文件在位）。过程中处理一起
  环境故障：构建机 DNS 经宿主加速器对 `*.aliyuncs.com` 返回假 IP
  （fd00::/198.18 段）导致登录超时，已在 VM `/etc/hosts` 按 DoH 真值钉住
  两个 ACR 域名；
- 构建前另在保温容器内做过一次全链路预演（cmake/make/make install/临时 PG
  CREATE EXTENSION），修正了 limonp 解压路径后才执行正式构建。

## 边界与下一步

- 镜像已推送 ACR 个人版并按 digest 拉取复验；`docker-compose.yml` 已切到
  registry digest、`init/00-extensions.sql` 已补 `CREATE EXTENSION pg_jieba`；
  CI/测试环境后续从同一 digest 拉取即满足 ADR-0030 的“同一交付内容”；
- 开发库实例（postgres:16.14 + 手工安装扩展：PG 16.15 / pg_jieba 1.1.1 /
  vector 0.8.6）与锁定镜像版本不完全相同（vector 0.8.6 vs 0.8.7）——指纹
  以各自 manifest 分别记录，行为等价走 golden 对照，不用版本字符串假装一致；
- **FTS 迁移的正式验证门**（ADR-0030 验证计划）待执行：干净库 `upgrade head`、
  存量库迁移、downgrade → re-upgrade、`alembic check` 零漂移、GIN 查询计划
  ——以隔离库/隔离 schema 为场地，不对共享开发库直接 upgrade；
- ACR 登录凭据由用户单独保管；`/etc/hosts` 的 ACR 域名钉住是构建机本地
  环境修复，换机器需重做（README 已记）。
