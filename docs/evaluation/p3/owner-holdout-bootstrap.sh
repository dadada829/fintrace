#!/usr/bin/env bash
# 由项目负责人在 VM 本地执行；不向工程侧提供 owner.env / runner.env / Holdout 正文。
set -euo pipefail
umask 077

P3_BUNDLE_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
P3_PRIVATE_DIR=/root/fintrace-p3-holdout
P3_CONTAINER=fintrace-p3-holdout-postgres
P3_VOLUME=fintrace_p3_holdout_pgdata
P3_IMAGE=crpi-i56p0n8zj6pcavvi.cn-shanghai.personal.cr.aliyuncs.com/fintrace/fintrace-pg16-fts@sha256:832b8a6abf54644b6dec3712d048d849457650bf5370608906d7b5aa8857bf5d
P3_REVISION=20261005_1200_p3_blocks_anchor

command -v docker >/dev/null
command -v openssl >/dev/null
test -f "$P3_BUNDLE_DIR/owner-migrations-src.tar.gz"
test -f "$P3_BUNDLE_DIR/owner-migrations-requirements.txt"
test -f "$P3_BUNDLE_DIR/owner-package.sha256"
(cd "$P3_BUNDLE_DIR" && sha256sum -c owner-package.sha256)

if docker container inspect "$P3_CONTAINER" >/dev/null 2>&1; then
  echo '私有容器已存在：停止；不覆盖实例、口令、来源或消费记录。' >&2
  exit 2
fi
if docker volume inspect "$P3_VOLUME" >/dev/null 2>&1; then
  echo '私有卷已存在：停止；须由负责人核对恢复与未见状态。' >&2
  exit 2
fi
if test -e "$P3_PRIVATE_DIR/owner.env"; then
  echo '私有凭证已存在：停止；不重置历史环境。' >&2
  exit 2
fi
mkdir -p "$P3_PRIVATE_DIR"
chmod 700 "$P3_PRIVATE_DIR"
P3_OWNER_PASSWORD=$(openssl rand -hex 32)
P3_RUNNER_PASSWORD=$(openssl rand -hex 32)
printf 'POSTGRES_USER=fintrace_holdout_owner\nPOSTGRES_PASSWORD=%s\nPOSTGRES_DB=fintrace_p3_holdout\nPOSTGRES_INITDB_ARGS=--encoding=UTF8 --locale=C\n' \
  "$P3_OWNER_PASSWORD" > "$P3_PRIVATE_DIR/owner.env"
chmod 600 "$P3_PRIVATE_DIR/owner.env"

docker pull "$P3_IMAGE"
docker volume create "$P3_VOLUME" >/dev/null
docker run -d --name "$P3_CONTAINER" --restart unless-stopped \
  --env-file "$P3_PRIVATE_DIR/owner.env" \
  -p 127.0.0.1:15433:5432 -v "$P3_VOLUME:/var/lib/postgresql/data" \
  --health-cmd 'pg_isready -U fintrace_holdout_owner -d fintrace_p3_holdout' \
  --health-interval 3s --health-timeout 3s --health-retries 30 "$P3_IMAGE" >/dev/null
P3_HEALTHY=false
for P3_ATTEMPT in $(seq 1 30); do
  if test "$(docker inspect -f '{{.State.Health.Status}}' "$P3_CONTAINER")" = healthy; then
    P3_HEALTHY=true
    break
  fi
  sleep 3
done
if test "$P3_HEALTHY" != true; then
  echo '私有实例未就绪；保留环境，停止迁移与数据工作。' >&2
  exit 1
fi

P3_SOURCE_DIR=$(mktemp -d "$P3_PRIVATE_DIR/migration.XXXXXX")
tar -xzf "$P3_BUNDLE_DIR/owner-migrations-src.tar.gz" -C "$P3_SOURCE_DIR"
printf 'FINTRACE_MIGRATION_DATABASE_URL=postgresql+psycopg://fintrace_holdout_owner:%s@127.0.0.1:5432/fintrace_p3_holdout\nFINTRACE_DATABASE_URL=postgresql+psycopg://fintrace_holdout_owner:%s@127.0.0.1:5432/fintrace_p3_holdout\n' \
  "$P3_OWNER_PASSWORD" "$P3_OWNER_PASSWORD" > "$P3_PRIVATE_DIR/migration.env"

# 临时迁移工具的依赖与代码由包 hash 固定；数据库镜像使用上述 registry digest。
docker run --rm --network "container:$P3_CONTAINER" \
  --env-file "$P3_PRIVATE_DIR/migration.env" \
  -v "$P3_SOURCE_DIR:/work:ro" \
  -v "$P3_BUNDLE_DIR/owner-migrations-requirements.txt:/requirements.txt:ro" \
  -w /work/backend python:3.11.14-slim \
  sh -c "pip install --disable-pip-version-check -r /requirements.txt && python -m alembic upgrade $P3_REVISION"

printf 'CREATE ROLE fintrace_holdout_runner LOGIN PASSWORD '\''%s'\'' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;\nGRANT CONNECT ON DATABASE fintrace_p3_holdout TO fintrace_holdout_runner;\nGRANT USAGE ON SCHEMA public,fts TO fintrace_holdout_runner;\nGRANT SELECT ON ALL TABLES IN SCHEMA public TO fintrace_holdout_runner;\nALTER ROLE fintrace_holdout_runner IN DATABASE fintrace_p3_holdout SET default_transaction_read_only=on;\n' \
  "$P3_RUNNER_PASSWORD" > "$P3_PRIVATE_DIR/runner-install.sql"
docker exec -i "$P3_CONTAINER" psql -v ON_ERROR_STOP=1 -U fintrace_holdout_owner -d fintrace_p3_holdout \
  < "$P3_PRIVATE_DIR/runner-install.sql" > "$P3_PRIVATE_DIR/runner-install.log"
printf 'FINTRACE_DATABASE_URL=postgresql+asyncpg://fintrace_holdout_runner:%s@127.0.0.1:15433/fintrace_p3_holdout\n' \
  "$P3_RUNNER_PASSWORD" > "$P3_PRIVATE_DIR/runner.env"
chmod 600 "$P3_PRIVATE_DIR/runner.env" "$P3_PRIVATE_DIR/migration.env" "$P3_PRIVATE_DIR/runner-install.sql"
docker exec "$P3_CONTAINER" psql -v ON_ERROR_STOP=1 -U fintrace_holdout_owner -d fintrace_p3_holdout \
  -c 'SELECT version_num FROM alembic_version;' \
  -c "SELECT rolname,rolsuper,rolcreatedb,rolcreaterole FROM pg_roles WHERE rolname='fintrace_holdout_runner';"
echo '私有空库已建立。凭证与后续正文/Gold/输出只留 VM；尚未冻结名单、摄入或消费。'
