#!/usr/bin/env python3
"""Lấy log SSM và các metric AWS/EC2 thật bằng AWS CLI v2.

Không tạo tài nguyên AWS. Thiếu dữ liệu thì CSV để trống và báo lỗi,
không điền 0 giả. Chạy trên máy cá nhân sau khi đã dừng EC2.
"""
import argparse
import csv
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

CASES = {
    "t3-standard": "t3.medium",
    "t3-unlimited": "t3.medium",
    "m5-large": "m5.large",
    "c5-large": "c5.large",
}
PERIOD = 300
BASE_METRIC = ("CPUUtilization", "Average", True)
CREDIT_METRICS = [
    ("CPUCreditBalance", "Average", True),
    ("CPUCreditUsage", "Sum", True),
]
SURPLUS_METRICS = [
    ("CPUSurplusCreditBalance", "Average", False),
    ("CPUSurplusCreditsCharged", "Sum", False),
]


def parse_time(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Timestamp phải có múi giờ (ví dụ: ...Z).")
    return result.astimezone(timezone.utc)


def utc(value):
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def floor_5min(value):
    return value.replace(minute=value.minute - value.minute % 5, second=0, microsecond=0)


def query_window(start, end):
    """Thêm 1 bucket trước/sau bài đo để dễ đối chiếu."""
    floor_end = floor_5min(end)
    ceil_end = floor_end if end == floor_end else floor_end + timedelta(seconds=PERIOD)
    return floor_5min(start) - timedelta(seconds=PERIOD), ceil_end + timedelta(seconds=PERIOD)


def metric_list(case):
    return [BASE_METRIC] + (CREDIT_METRICS if case.startswith("t3-") else []) + (
        SURPLUS_METRICS if case == "t3-unlimited" else []
    )


def aws_json(args, *parts):
    command = ["aws", "--region", args.region, "--output", "json", "--no-cli-pager"]
    if args.profile:
        command += ["--profile", args.profile]
    command += parts
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=90)
    except FileNotFoundError as exc:
        raise RuntimeError("Chưa cài AWS CLI v2.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("AWS CLI quá thời gian chờ; kiểm tra mạng rồi thử lại.") from exc
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "AWS CLI trả về lỗi.")
    return json.loads(result.stdout)


def field(log, name):
    match = re.search(r"^" + re.escape(name) + r"=(.+)$", log, re.MULTILINE)
    if not match:
        raise ValueError(f"Log thiếu {name}; kiểm tra nội dung đầy đủ trong SSM.")
    return match.group(1).strip()


def read_sysbench(log):
    patterns = {
        "events_per_second": r"^\s*events per second:\s*(\d+(?:\.\d+)?)",
        "total_events": r"^\s*total number of events:\s*(\d+)",
        "avg_latency_ms": r"^\s*avg:\s*(\d+(?:\.\d+)?)",
        "p95_latency_ms": r"^\s*95th percentile:\s*(\d+(?:\.\d+)?)",
    }
    start = log.index("SYSBENCH_START_UTC=")
    end = log.index("SYSBENCH_END_UTC=", start)
    section = log[start:end]
    results = {}
    for key, pattern in patterns.items():
        match = re.search(pattern, section, re.MULTILINE)
        if not match:
            raise ValueError(f"Log sysbench thiếu {key}.")
        results[key] = int(match[1]) if key == "total_events" else float(match[1])
    return results


def write_json(path, content):
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def collect_log(args, logs):
    if args.manual_log:
        log = args.manual_log.read_text(encoding="utf-8")
        status = "manual-copied"
        error_log = ""
    else:
        resp = aws_json(args, "ssm", "get-command-invocation", "--command-id", args.command_id,
                        "--instance-id", args.instance_id)
        if resp.get("CommandId") != args.command_id or resp.get("InstanceId") != args.instance_id:
            raise ValueError("SSM trả về Command ID hoặc Instance ID không khớp.")
        log = resp.get("StandardOutputContent", "")
        error_log = resp.get("StandardErrorContent", "")
        status = resp.get("Status", "Unknown")
        # Không lưu các URL output (chúng có thể là link ký tạm thời).
        safe = {k: resp.get(k) for k in ("CommandId", "InstanceId", "DocumentName",
                                        "ResponseCode", "Status", "ExecutionStartDateTime",
                                        "ExecutionEndDateTime")}
        write_json(logs / f"{args.command_id}.ssm.json", safe)
    path = logs / f"{args.command_id}.log"
    path.write_text(log, encoding="utf-8")
    if error_log:
        (logs / f"{args.command_id}.stderr.log").write_text(error_log, encoding="utf-8")
    if status not in {"Success", "manual-copied"}:
        raise RuntimeError(f"SSM Status={status}; đã lưu log, chưa thể tổng hợp benchmark thành công.")
    expected = {"CASE": args.case, "INSTANCE_ID": args.instance_id,
                "INSTANCE_TYPE": CASES[args.case], "REGION": args.region,
                "BENCHMARK_STATUS": "success"}
    for name, value in expected.items():
        if field(log, name) != value:
            raise ValueError(f"{name} không khớp ({value}); kiểm tra log và đối số.")
    start = parse_time(field(log, "BENCHMARK_START_UTC"))
    end = parse_time(field(log, "BENCHMARK_END_UTC"))
    if not start < end or end - start > timedelta(hours=1):
        raise ValueError("Khoảng thời gian benchmark không hợp lệ.")
    return log, status, start, end


def get_metrics(args, start, end):
    specs = metric_list(args.case)
    queries = []
    for index, (metric, stat, _) in enumerate(specs):
        queries.append({
            "Id": f"m{index}", "MetricStat": {
                "Metric": {"Namespace": "AWS/EC2", "MetricName": metric,
                           "Dimensions": [{"Name": "InstanceId", "Value": args.instance_id}]},
                "Period": PERIOD, "Stat": stat,
            }, "ReturnData": True,
        })
    query_start, query_end = query_window(start, end)
    result = aws_json(args, "cloudwatch", "get-metric-data",
                      "--metric-data-queries", json.dumps(queries),
                      "--start-time", utc(query_start), "--end-time", utc(query_end),
                      "--scan-by", "TimestampAscending")
    if result.get("NextToken"):
        raise RuntimeError("CloudWatch trả dữ liệu chưa đầy đủ (NextToken).")
    return specs, result, query_start, query_end


def parse_metrics(specs, result):
    columns = {f"m{i}": f"{metric}_{stat}" for i, (metric, stat, _) in enumerate(specs)}
    values = {col: {} for col in columns.values()}
    statuses = {col: set() for col in columns.values()}
    for item in result.get("MetricDataResults", []):
        if item["Id"] not in columns:
            raise ValueError("CloudWatch trả về metric ID không mong đợi.")
        col = columns[item["Id"]]
        times, numbers = item.get("Timestamps", []), item.get("Values", [])
        if len(times) != len(numbers):
            raise ValueError(f"{col}: số timestamp và giá trị không khớp.")
        statuses[col].add(item.get("StatusCode", "Unknown"))
        for timestamp, number in zip(times, numbers):
            values[col][parse_time(timestamp)] = number
    return values, statuses


def overlaps(timestamp, start, end):
    return timestamp < end and timestamp + timedelta(seconds=PERIOD) > start


def write_metrics_csv(path, args, specs, values, start, end):
    columns = [f"{metric}_{stat}" for metric, stat, _ in specs]
    timestamps = sorted({t for series in values.values() for t in series})
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["timestamp_utc", "case", "instance_id", "region",
                         "period_seconds", "overlaps_benchmark", *columns])
        for t in timestamps:
            # None is written as an empty CSV field, not an invented zero.
            writer.writerow([utc(t), args.case, args.instance_id, args.region, PERIOD,
                             int(overlaps(t, start, end)), *(values[c].get(t) for c in columns)])


def update_summary(path, row):
    """Mỗi Command ID chỉ có một dòng, rerun sẽ cập nhật đúng dòng đó."""
    previous = []
    if path.exists():
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != list(row):
                raise ValueError("File tổng hợp có cột khác dự kiến; sao lưu/đổi tên trước khi chạy.")
            previous = [r for r in reader if r["command_id"] != row["command_id"]]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        writer.writeheader()
        writer.writerows(previous)
        writer.writerow(row)


def main(args):
    root = args.evidence_dir
    logs = root / "logs" / args.case
    output = root / "cloudwatch" / args.case
    logs.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    log, status, start, end = collect_log(args, logs)
    benchmark = read_sysbench(log)
    specs, raw, query_start, query_end = get_metrics(args, start, end)
    write_json(output / f"{args.command_id}.raw.json", raw)
    values, statuses = parse_metrics(specs, raw)
    csv_path = output / f"{args.command_id}.csv"
    write_metrics_csv(csv_path, args, specs, values, start, end)

    required_missing = []
    for metric, stat, required in specs:
        col = f"{metric}_{stat}"
        count = sum(overlaps(t, start, end) for t in values[col])
        complete = statuses[col] == {"Complete"}
        print(f"{col}: {len(values[col])} điểm thực, {count} bucket giao bài đo.")
        if required and (count < 2 or not complete):
            required_missing.append(col)
        elif not required and (not values[col] or not complete):
            print(f"  Lưu ý: {col} chưa có đủ dữ liệu; ô CSV để trống nếu không có điểm.")
    meta = {
        "case": args.case, "instance_id": args.instance_id, "command_id": args.command_id,
        "instance_type": CASES[args.case], "region": args.region,
        "ssm_status": status, "benchmark_start_utc": utc(start), "benchmark_end_utc": utc(end),
        "query_start_utc": utc(query_start), "query_end_utc_exclusive": utc(query_end),
        "period_seconds": PERIOD, "required_missing_or_incomplete": required_missing,
        "sysbench": benchmark, "cpu_model": field(log, "CPU_MODEL"),
    }
    write_json(output / f"{args.command_id}.metadata.json", meta)
    print(f"CSV: {csv_path}")
    if required_missing:
        print("Metric bắt buộc chưa đủ điểm: " + ", ".join(required_missing), file=sys.stderr)
        print("Giữ EC2 Stopped. Đợi CloudWatch cập nhật rồi chạy lại đúng lệnh này.", file=sys.stderr)
        return 2

    # Chỉ tổng hợp giá trị AWS có thật; các bucket 5 phút có thể chứa cả
    # thời gian cài đặt hoặc dừng instance ở hai đầu bài đo.
    cpu = [v for t, v in values["CPUUtilization_Average"].items() if overlaps(t, start, end)]
    credit = sorted(values.get("CPUCreditBalance_Average", {}).items())
    credit_first = credit[0] if credit else (None, "")
    credit_last = credit[-1] if credit else (None, "")
    row = {
        "case": args.case, "instance_type": CASES[args.case], "instance_id": args.instance_id,
        "region": args.region, "command_id": args.command_id, "cpu_model": field(log, "CPU_MODEL"),
        "benchmark_start_utc": utc(start), "benchmark_end_utc": utc(end), **benchmark,
        "mean_cpu_overlapping_5min_buckets_pct": round(sum(cpu) / len(cpu), 4),
        "credit_first_observed": credit_first[1],
        "credit_first_timestamp_utc": utc(credit_first[0]) if credit_first[0] else "",
        "credit_last_observed": credit_last[1],
        "credit_last_timestamp_utc": utc(credit_last[0]) if credit_last[0] else "",
    }
    update_summary(root / "benchmark-summary.csv", row)
    print(f"Tổng hợp: {root / 'benchmark-summary.csv'}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, choices=CASES)
    parser.add_argument("--instance-id", required=True)
    parser.add_argument("--command-id", required=True)
    parser.add_argument("--region", choices=["us-east-1", "us-west-2"], default="us-east-1")
    parser.add_argument("--profile", help="Tên profile AWS CLI nếu chạy local; bỏ qua trên CloudShell.")
    parser.add_argument("--evidence-dir", type=Path,
                        default=Path.cwd() / "evidence" / "week-02")
    parser.add_argument("--manual-log", type=Path,
                        help="Log stdout thực copy từ SSM Console nếu CLI không đọc được SSM.")
    args = parser.parse_args()
    if not re.fullmatch(r"i-[0-9a-f]{8}(?:[0-9a-f]{9})?", args.instance_id):
        parser.error("Instance ID không hợp lệ.")
    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", args.command_id):
        parser.error("Command ID phải là UUID từ SSM.")
    try:
        sys.exit(main(args))
    except (RuntimeError, ValueError, OSError, KeyError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        sys.exit(1)
