#!/usr/bin/env python3
"""Vẽ biểu đồ từ CSV CloudWatch và log benchmark đã xuất; không gọi AWS."""
import argparse
import csv
import re
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt


def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def value(row, key):
    return float(row[key]) if row.get(key) not in (None, "") else float("nan")


def plot_metric(ax, run, data, metric, title, unit, limit=None):
    ax.plot([utc(row["timestamp_utc"]) for row in data],
            [value(row, metric) for row in data],
            marker="o", markersize=5, linewidth=1.8, color="#176B9B")
    ax.axvspan(utc(run["benchmark_start_utc"]), utc(run["benchmark_end_utc"]),
               color="#E69F00", alpha=0.13, label="Thời gian benchmark")
    ax.set_title(title, loc="left", fontweight="bold")
    ax.set_ylabel(unit)
    ax.set_xlabel(f"Giờ UTC ({utc(run['benchmark_start_utc']).strftime('%d/%m/%Y')})")
    ax.xaxis.set_major_locator(mdates.MinuteLocator(byminute=range(0, 60, 5), tz=timezone.utc))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=timezone.utc))
    ax.grid(axis="y", alpha=0.25)
    ax.set_ylim(bottom=0, top=limit)
    ax.legend(loc="upper left", fontsize=8)


def save(fig, path, heading, subtitle):
    fig.suptitle(heading, fontsize=16, fontweight="bold")
    fig.text(0.5, 0.02, subtitle, ha="center", fontsize=9, color="#454545")
    fig.tight_layout(rect=(0.02, 0.055, 0.98, 0.93))
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.evidence_dir
    out = root / "derived"
    out.mkdir(parents=True, exist_ok=True)
    runs = rows(root / "benchmark-summary.csv")
    names = {"t3-standard": "T3 Standard", "t3-unlimited": "T3 Unlimited",
             "m5-large": "M5 Large", "c5-large": "C5 Large"}
    assert [run["case"] for run in runs] == list(names)
    data = {}
    rates = {}
    for run in runs:
        case, command = run["case"], run["command_id"]
        data[case] = rows(root / "cloudwatch" / case / f"{command}.csv")
        log = (root / "logs" / case / f"{command}.log").read_text(encoding="utf-8")
        high = log.split("STRESS_HIGH_START_UTC=", 1)[1].split("STRESS_HIGH_END_UTC=", 1)[0]
        match = re.search(r"\bcpu\s+\d+\s+\d+(?:\.\d+)?\s+\d+(?:\.\d+)?\s+\d+(?:\.\d+)?\s+(\d+(?:\.\d+)?)", high)
        if not match:
            raise ValueError(f"Không đọc được bogo ops/s tải cao: {case}")
        rates[case] = float(match.group(1))

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 7.7), sharey=True)
    for ax, run in zip(axes.flat, runs):
        case = run["case"]
        plot_metric(ax, run, data[case], "CPUUtilization_Average",
                    names[case], "CPU (%)", 105)
    save(fig, out / "cpu-utilization.png", "CPUUtilization theo từng instance",
         "Nguồn: CSV CloudWatch AWS/EC2; Average, 5 phút/điểm. Các khung giờ khác nhau; không phải ảnh console.")

    for metric, filename, heading, unit, limit in [
        ("CPUCreditBalance_Average", "t3-credit-balance.png", "CPUCreditBalance", "Credit", 4.6),
        ("CPUCreditUsage_Sum", "t3-credit-usage.png", "CPUCreditUsage", "Credit / 5 phút", 11),
    ]:
        fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.6), sharey=True)
        for ax, run in zip(axes, runs[:2]):
            case = run["case"]
            plot_metric(ax, run, data[case], metric, names[case], unit, limit)
        save(fig, out / filename, heading + " – T3 Standard và Unlimited",
             f"Nguồn: CSV CloudWatch; {metric.split('_')[-1]}, 5 phút/điểm. Không điền dữ liệu thiếu bằng 0.")

    run = runs[1]
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    plot_metric(ax, run, data[run["case"]], "CPUSurplusCreditBalance_Average",
                "T3 Unlimited", "Surplus credit")
    save(fig, out / "t3-unlimited-surplus.png", "CPUSurplusCreditBalance",
         "Nguồn: CSV CloudWatch; Average, 5 phút/điểm. Surplus balance không phải phí đã tính.")

    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.6))
    labels = [names[run["case"]] for run in runs]
    colors = ["#B85C38", "#176B9B", "#52806C", "#7B62A3"]
    for ax, values, title, unit in [
        (axes[0], [float(run["events_per_second"]) for run in runs], "Sysbench – 60 giây", "events/s"),
        (axes[1], [rates[run["case"]] for run in runs], "Stress-ng – tải cao 600 giây", "bogo ops/s"),
    ]:
        bars = ax.bar(labels, values, color=colors, width=0.65)
        ax.bar_label(bars, fmt="%.2f", padding=3, fontsize=9)
        ax.set_title(title, loc="left", fontweight="bold")
        ax.set_ylabel(unit)
        ax.set_ylim(0, max(values) * 1.18)
        ax.tick_params(axis="x", rotation=13)
        ax.grid(axis="y", alpha=0.2)
        ax.set_axisbelow(True)
    save(fig, out / "benchmark-throughput.png", "So sánh hiệu năng CPU theo 4 trường hợp",
         "Nguồn: benchmark-summary.csv và log stress-ng (bogo ops/s theo thời gian thực). Mỗi trường hợp chạy một lần.")
    print("Đã tạo 5 biểu đồ từ dữ liệu đã đo:", out)


if __name__ == "__main__":
    main()
