#!/bin/sh
set -eu

# Run inside WSL with PostgreSQL 16, vector and pg_jieba installed.
port=${1:-15547}
database=${2:-v0b_reviewed_first}
case "$database" in v0b_reviewed_*) ;; *) exit 2 ;; esac
pg=/usr/lib/postgresql/16/bin
cluster=$(mktemp -d /tmp/fintrace-v0b-reviewed.XXXXXXXX)
chown postgres:postgres "$cluster"
runuser -u postgres -- "$pg/initdb" -D "$cluster" -A trust -U postgres --no-locale -E UTF8 >/dev/null
runuser -u postgres -- "$pg/pg_ctl" -D "$cluster" -l "$cluster/server.log" -o "-h 127.0.0.1 -p $port -k $cluster" -w start
runuser -u postgres -- "$pg/createdb" -h "$cluster" -p "$port" "$database"
printf 'cluster=%s\n' "$cluster"
