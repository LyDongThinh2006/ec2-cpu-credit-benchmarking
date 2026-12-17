#!/usr/bin/env bash
# Cùng tham số cho mọi instance; events/s và latency được ghi ra stdout.
set -euo pipefail
export LC_ALL=C
echo "SYSBENCH_START_UTC=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
sysbench cpu --threads=2 --time=60 --events=0 --cpu-max-prime=20000 run
echo "SYSBENCH_END_UTC=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
