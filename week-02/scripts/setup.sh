#!/usr/bin/env bash
# Cài công cụ trên Ubuntu, không nâng cấp toàn bộ hệ thống.
set -euo pipefail
export LC_ALL=C
[[ $(id -u) -eq 0 ]] || { echo "Chạy bằng root (SSM Run Command)."; exit 1; }
export DEBIAN_FRONTEND=noninteractive

if ! command -v sysbench >/dev/null || ! command -v stress-ng >/dev/null; then
    install_log=$(mktemp)
    trap 'rm -f "$install_log"' EXIT
    if ! timeout 300 apt-get -o Acquire::Retries=1 update -qq >"$install_log" 2>&1; then
        tail -n 40 "$install_log" >&2
        exit 1
    fi
    if ! timeout 300 apt-get -o Acquire::Retries=1 -o DPkg::Lock::Timeout=60 install -y -qq sysbench stress-ng >"$install_log" 2>&1; then
        tail -n 40 "$install_log" >&2
        exit 1
    fi
fi
echo "SETUP_OK"
sysbench --version
stress-ng --version
