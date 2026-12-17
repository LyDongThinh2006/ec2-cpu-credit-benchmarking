#!/usr/bin/env bash
# 2 CPU workers, tải thấp 5 phút hoặc tải cao 10 phút.
set -euo pipefail
export LC_ALL=C

case "${1:-}" in
    low)  load=10; duration=300 ;;
    high) load=100; duration=600 ;;
    *) echo "Usage: bash benchmark-stress.sh low|high" >&2; exit 2 ;;
esac

# --cpu-load là mức tải mục tiêu, không đảm bảo đạt được khi Standard hết credit.
phase=$(printf '%s' "$1" | tr '[:lower:]' '[:upper:]')
echo "STRESS_${phase}_START_UTC=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
stress-ng --cpu 2 --cpu-method sqrt --cpu-load "$load" \
    --timeout "${duration}s" --metrics-brief 2>&1
echo "STRESS_${phase}_END_UTC=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
