#!/usr/bin/env python3
"""Reproduce week 3 figures and tables from the unchanged week 2 evidence."""
import argparse
import csv
from datetime import datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import mean

CASES = ("t3-standard", "t3-unlimited", "m5-large", "c5-large")
LABELS = ("T3 Standard", "T3 Unlimited", "M5 Large", "C5 Large")
COLORS = ("#2563eb", "#d97706", "#64748b", "#059669")
METRICS = {
    "CPUUtilization": "CPUUtilization_Average",
    "CPUCreditBalance": "CPUCreditBalance_Average",
    "CPUCreditUsage": "CPUCreditUsage_Sum",
    "CPUSurplusCreditBalance": "CPUSurplusCreditBalance_Average",
    "CPUSurplusCreditsCharged": "CPUSurplusCreditsCharged_Sum",
}

def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def require(condition, message):
    if not condition:
        raise ValueError(message)

def number(value):
    return float(value) if value not in ("", None) else None

def check_close(a, b):
    return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-9)

def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def load_case(root, row):
    case, cmd = row["case"], row["command_id"]
    prefix = root / "cloudwatch" / case / cmd
    logprefix = root / "logs" / case / cmd
    files = [Path(str(prefix) + ext) for ext in (".csv", ".metadata.json", ".raw.json")]
    files += [Path(str(logprefix) + ext) for ext in (".log", ".ssm.json")]
    table, metadata, raw = read_csv(files[0]), read_json(files[1]), read_json(files[2])
    log, ssm = files[3].read_text(), read_json(files[4])
    for key in ("case", "instance_id", "instance_type", "region", "command_id",
                "benchmark_start_utc", "benchmark_end_utc"):
        require(metadata[key] == row[key], f"{case}: mismatch {key}")
    require(ssm["Status"] == metadata["ssm_status"] == "Success" and ssm["ResponseCode"] == 0
            and ssm["InstanceId"] == row["instance_id"] and ssm["CommandId"] == cmd,
            f"{case}: invalid SSM status/id")
    require("BENCHMARK_STATUS=success" in log and not metadata["required_missing_or_incomplete"],
            f"{case}: incomplete data")
    for flag, key in (("INSTANCE_ID", "instance_id"), ("CASE", "case"), ("INSTANCE_TYPE", "instance_type"),
                      ("REGION", "region"), ("BENCHMARK_START_UTC", "benchmark_start_utc"),
                      ("BENCHMARK_END_UTC", "benchmark_end_utc")):
        require(re.search(r"^" + flag + "=" + re.escape(row[key]) + r"$", log, re.M),
                f"{case}: log mismatch {flag}")
    raw_metrics = {}
    for m in raw["MetricDataResults"]:
        require(m["StatusCode"] == "Complete" and len(m["Timestamps"]) == len(m["Values"]),
                f"{case}: incomplete metric")
        raw_metrics[m["Label"]] = dict(zip(map(utc, m["Timestamps"]), m["Values"]))
    expected = {"CPUUtilization"}
    if case.startswith("t3"):
        expected |= {"CPUCreditBalance", "CPUCreditUsage"}
    if case == "t3-unlimited":
        expected |= {"CPUSurplusCreditBalance", "CPUSurplusCreditsCharged"}
    require(set(raw_metrics) == expected, f"{case}: wrong metrics")
    require(len({utc(r["timestamp_utc"]) for r in table}) == len(table),
            f"{case}: duplicate timestamp")
    start, end = utc(row["benchmark_start_utc"]), utc(row["benchmark_end_utc"])
    points = []
    for r in sorted(table, key=lambda r: utc(r["timestamp_utc"])):
        t = utc(r["timestamp_utc"])
        require(r["case"] == case and r["instance_id"] == row["instance_id"]
                and r["region"] == row["region"] and int(r["period_seconds"]) == 300,
                f"{case}: CSV identifiers or period mismatch")
        overlaps = t < end and t + timedelta(seconds=300) > start
        require(overlaps == bool(int(r["overlaps_benchmark"])), f"{case}: wrong overlap flag")
        p = {"case": case, "instance_id": row["instance_id"], "timestamp_utc": r["timestamp_utc"],
             "elapsed_minutes": round((t - start).total_seconds()/60, 6),
             "overlaps_benchmark": int(overlaps)}
        for metric, col in METRICS.items():
            v = number(r.get(col))
            raw_v = raw_metrics.get(metric, {}).get(t)
            require((v is None and raw_v is None) or
                    (v is not None and raw_v is not None and check_close(v, raw_v)),
                    f"{case}: CSV/raw mismatch {metric} at {t}")
            p[col] = v
        points.append(p)
    for metric, samples in raw_metrics.items():
        require(set(samples) == {utc(p["timestamp_utc"]) for p in points
                                 if p[METRICS[metric]] is not None},
                f"{case}: missing CSV timestamps {metric}")
    require(re.search(r"^VCPU=2$", log, re.M) and re.search(r"^OS=Ubuntu 24\.04\.5 LTS$", log, re.M),
            f"{case}: unexpected setup")
    def extract(pattern):
        m = re.search(pattern, log, re.M)
        require(m, f"{case}: log pattern missing {pattern}")
        return float(m.group(1))
    performance = {"events_per_second": extract(r"events per second:\s+([\d.]+)"),
                   "total_events": int(extract(r"total number of events:\s+(\d+)")),
                   "avg_latency_ms": extract(r"^\s+avg:\s+([\d.]+)"),
                   "p95_latency_ms": extract(r"95th percentile:\s+([\d.]+)")}
    for k, v in performance.items():
        require(check_close(v, row[k]) and check_close(v, metadata["sysbench"][k]), f"{case}: {k} mismatch")
    stress = re.findall(r"^stress-ng: metrc: \[\d+\] cpu\s+(\d+)\s+([\d.]+)\s+[\d.]+\s+[\d.]+\s+([\d.]+)\s+[\d.]+", log, re.M)
    require(len(stress) == 2 and abs(float(stress[0][1])-300) < 1 and abs(float(stress[1][1])-600) < 1,
            f"{case}: stress phases missing")
    cpu = [p["CPUUtilization_Average"] for p in points if p["overlaps_benchmark"]
           and p["CPUUtilization_Average"] is not None]
    require(abs(mean(cpu) - float(row["mean_cpu_overlapping_5min_buckets_pct"])) < 0.00011,
            f"{case}: CPU average mismatch")
    balance = [p["CPUCreditBalance_Average"] for p in points if p["CPUCreditBalance_Average"] is not None]
    surplus = [p["CPUSurplusCreditBalance_Average"] for p in points if p["CPUSurplusCreditBalance_Average"] is not None]
    charged = [p["CPUSurplusCreditsCharged_Sum"] for p in points if p["CPUSurplusCreditsCharged_Sum"] is not None]
    summary = {"case": case, "instance_type": row["instance_type"], "instance_id": row["instance_id"],
               "vcpu": 2, "duration_seconds": int((end-start).total_seconds()), **performance,
               "stress_low_bogo_ops_sec": float(stress[0][2]), "stress_high_bogo_ops_sec": float(stress[1][2]),
               "cpu_mean_overlapping_buckets_pct": round(mean(cpu), 4),
               "cpu_max_overlapping_buckets_pct": round(max(cpu), 4),
               "cpu_overlapping_bucket_count": len(cpu),
               "credit_first": balance[0] if balance else None, "credit_max": max(balance) if balance else None,
               "credit_last": balance[-1] if balance else None,
               "surplus_last_observed": surplus[-1] if surplus else None,
               "surplus_charged_sum_observed": sum(charged) if charged else None}
    return points, summary, files

def plot_all(output, points, summaries):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "figure.dpi": 150})
    def phase(ax):
        ax.axvspan(0, 5, color="#94a3b8", alpha=.12)
        ax.axvspan(5, 6, color="#f59e0b", alpha=.14)
        ax.axvspan(6, 16, color="#60a5fa", alpha=.10)
        for x in (0, 5, 6, 16):
            ax.axvline(x, color="#94a3b8", linestyle=":", linewidth=.8)
        ax.grid(axis="y", alpha=.18)
        ax.set_xlabel("Minutes from benchmark start (bucket start)")
        ax.set_xlim(-8, 18)
    def line(ax, col, cases=CASES):
        for case, label, color in zip(CASES, LABELS, COLORS):
            if case not in cases:
                continue
            p = [p for p in points if p["case"] == case]
            ax.plot([p["elapsed_minutes"] for p in p], [p[col] if p[col] is not None else float("nan") for p in p],
                    label=label, marker="o", markersize=4, color=color, linewidth=2)
        phase(ax)
        ax.legend(loc="best", frameon=False, fontsize=9)
    def finish(fig, name, note):
        fig.text(.02, .015, note, color="#475569", fontsize=8)
        fig.tight_layout(rect=(0, .055, 1, .97))
        fig.savefig(output/name, dpi=160, facecolor="white")
        plt.close(fig)
    note = "Source: Week 2 CloudWatch CSV / raw JSON. 5-minute buckets; lines guide the eye, not interpolated measurements."
    fig, ax = plt.subplots(figsize=(9.5, 5.4))
    line(ax, "CPUUtilization_Average")
    ax.axhline(20, color="#2563eb", linewidth=1, linestyle="--", label="T3 baseline (20%)")
    ax.legend(frameon=False, ncol=2, loc="upper left")
    ax.set_ylim(0, 109); ax.set_ylabel("CPU utilization (%)")
    ax.set_title("CPU utilization across the four benchmark cases")
    ax.text(2.5, 104, "Low", ha="center", fontsize=9)
    ax.text(5.5, 104, "Sysbench", ha="center", fontsize=8)
    ax.text(11, 104, "High", ha="center", fontsize=9)
    finish(fig, "01-cpu-comparison.png", note)
    fig, axs = plt.subplots(2,1, figsize=(9.5, 7.7), sharex=True)
    line(axs[0], "CPUCreditBalance_Average", CASES[:2])
    axs[0].set_title("T3 CPU credit balance: Standard vs Unlimited")
    axs[0].set_ylabel("Credits (vCPU-min)")
    line(axs[1], "CPUCreditUsage_Sum", CASES[:2])
    axs[1].set_title("CPU credits used per 5-minute bucket (Sum)")
    axs[1].set_ylabel("Credits (vCPU-min)")
    axs[0].set_xlabel("")
    finish(fig, "02-t3-credit-comparison.png", note + " M5/C5: not applicable.")
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    line(ax, "CPUSurplusCreditBalance_Average", ("t3-unlimited",))
    ax.set_title("T3 Unlimited: accumulated surplus credits")
    ax.set_ylabel("Credits (vCPU-min)")
    finish(fig, "03-t3-unlimited-surplus.png", note + " Observed balance is not billed credits.")
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.9))
    for ax, key, title, unit in zip(axs, ("events_per_second", "stress_high_bogo_ops_sec"),
                                   ("Sysbench CPU (60 s)", "Stress-ng high load (600 s)"),
                                   ("events/s", "bogo ops/s")):
        vals = [r[key] for r in summaries]
        bars = ax.barh(LABELS[::-1], vals[::-1], color=COLORS[::-1], height=.61)
        ax.bar_label(bars, fmt="%.2f", padding=4, fontsize=9)
        ax.set_xlim(0, max(vals)*1.23); ax.set_xlabel(unit); ax.set_title(title)
        ax.grid(axis="x", alpha=.15)
    finish(fig, "04-benchmark-throughput.png", "Source: Week 2 SSM logs. Each case measured once; different tools use different units.")

def cost_scenarios(rates):
    """Steady, long-duration illustrative estimate after earned credits are exhausted."""
    t3, m5, c5, surplus_rate = rates
    rows = []
    for load in (.10, .20, .40, .70, 1.0):
        extra = 2*max(0, load-.20)*surplus_rate
        rows.append({"assumed_cpu_utilization_pct": int(load*100), "t3_standard_base_usd_per_hour": t3,
                     "t3_standard_sustainable_at_load": "yes" if load <= .20 else "no",
                     "t3_unlimited_surplus_est_usd_per_hour": round(extra, 6),
                     "t3_unlimited_total_est_usd_per_hour": round(t3+extra,6),
                     "m5_base_usd_per_hour": m5, "c5_base_usd_per_hour": c5})
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    repo = Path(__file__).resolve().parents[2]
    parser.add_argument("--source", type=Path, default=repo/"evidence/week-02")
    parser.add_argument("--output", type=Path, default=repo/"evidence/week-03/analysis")
    parser.add_argument("--rates", nargs=4, type=float, default=[.0416,.096,.085,.05],
                        metavar=("T3","M5","C5","SURPLUS"))
    args = parser.parse_args()
    require(all(math.isfinite(x) and x >= 0 for x in args.rates), "Invalid rates")
    table = read_csv(args.source/"benchmark-summary.csv")
    require(len(table) == len(CASES) and set(r["case"] for r in table) == set(CASES), "Expected 4 distinct cases")
    points, summaries, inputs = [], [], [args.source/"benchmark-summary.csv"]
    for case in CASES:
        p, s, files = load_case(args.source, next(r for r in table if r["case"] == case))
        points.extend(p); summaries.append(s); inputs.extend(files)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output/"comparison.csv", summaries)
    write_csv(args.output/"aligned-cloudwatch.csv", points)
    write_csv(args.output/"cost-scenarios-estimate.csv", cost_scenarios(args.rates))
    (args.output/"source-sha256.txt").write_text("".join(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(args.source).as_posix()}\n" for p in sorted(inputs)))
    plot_all(args.output, points, summaries)
    print(f"Validated {len(summaries)} cases, {len(points)} CloudWatch timestamps, {len(inputs)} source files.")
    print("Output:", args.output)

if __name__ == "__main__":
    main()
