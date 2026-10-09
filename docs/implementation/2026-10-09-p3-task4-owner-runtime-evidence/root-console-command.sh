#!/usr/bin/env bash
# 在 CentOS 的 root 控制台执行；先固定 root-only 副本，再验证可信摘要。
set -euo pipefail
test "$(id -u)" = 0
d=/root/p3-task4-install-9112c81e27d8
mkdir -m 700 "$d"
install -m 600 /home/fintrace-engineer/p3-task4-owner-9112c81e27d8/owner-runtime.tar.gz "$d/package.tar.gz"
printf '%s  %s\n' 9112c81e27d87e842422472235d878bb72338bd65edc327026f18ee90e59357c "$d/package.tar.gz" | sha256sum -c -
mkdir -m 700 "$d/src"
tar -xzf "$d/package.tar.gz" -C "$d/src"
bash "$d/src/scripts/p3_install_owner_runtime.sh"
