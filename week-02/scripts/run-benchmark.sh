#!/usr/bin/env bash
# Chạy trên EC2 bằng SSM Run Command. Không tạo hoặc dừng instance.
set -euo pipefail
export LC_ALL=C
script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
case "${1:-}" in
    t3-standard|t3-unlimited) expected_type=t3.medium ;;
    m5-large) expected_type=m5.large ;;
    c5-large) expected_type=c5.large ;;
    *) echo "Usage: bash run-benchmark.sh t3-standard|t3-unlimited|m5-large|c5-large" >&2; exit 2 ;;
esac

# IMDSv2 chỉ để đọc thông tin EC2; không lấy IAM credentials.
command -v curl >/dev/null || { echo "Cần curl (có sẵn trên AMI Ubuntu chính thức)." >&2; exit 1; }
metadata=http://169.254.169.254/latest
token=$(curl -fsS --noproxy '*' --connect-timeout 2 --max-time 5 -X PUT \
    "$metadata/api/token" -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')
read_meta() {
    curl -fsS --noproxy '*' --connect-timeout 2 --max-time 5 \
        -H "X-aws-ec2-metadata-token: $token" "$metadata/meta-data/$1"
}
instance_id=$(read_meta instance-id)
instance_type=$(read_meta instance-type)
region=$(read_meta placement/region)
unset token

[[ "$instance_type" == "$expected_type" ]] || { echo "Sai instance type: $instance_type, cần $expected_type." >&2; exit 1; }
[[ "$region" == us-east-1 || "$region" == us-west-2 ]] || { echo "Region không được phép: $region." >&2; exit 1; }
[[ $(nproc) -eq 2 && $(uname -m) == x86_64 ]] || { echo "Cần đúng 2 vCPU, x86_64." >&2; exit 1; }
# shellcheck disable=SC1091
source /etc/os-release
[[ "$ID" == ubuntu && "$VERSION_ID" == 24.04 ]] || { echo "Cần Ubuntu 24.04 LTS." >&2; exit 1; }

echo "CASE=$1"
echo "INSTANCE_ID=$instance_id"
echo "INSTANCE_TYPE=$instance_type"
echo "REGION=$region"
echo "OS=$PRETTY_NAME"
echo "ARCH=$(uname -m)"
echo "VCPU=$(nproc)"
echo "CPU_MODEL=$(awk -F': *' '/^model name/{print $2; exit}' /proc/cpuinfo)"
# Mode không được đọc qua IMDS. Kiểm tra Standard/Unlimited ở EC2 Console trước Run.
echo "SETUP_START_UTC=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
bash "$script_dir/setup.sh"
echo "SETUP_END_UTC=$(date -u +%Y-%m-%dT%H:%M:%SZ)"

echo "BENCHMARK_START_UTC=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
trap 'echo "BENCHMARK_STATUS=failed" >&2' ERR
bash "$script_dir/benchmark-stress.sh" low
bash "$script_dir/benchmark-sysbench.sh"
bash "$script_dir/benchmark-stress.sh" high
echo "BENCHMARK_END_UTC=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "BENCHMARK_STATUS=success"
