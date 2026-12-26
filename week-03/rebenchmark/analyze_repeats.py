#!/usr/bin/env python3
"""Offline: validate eight new AWS runs and compare two rounds."""
import argparse
import csv
import hashlib
import math
from pathlib import Path
import re
import shutil
from statistics import mean
import sys
import tempfile
import rebenchmark as runner

E=runner.exporter
CASES=tuple(runner.CASES)
ROUNDS=("round-01","round-02")
LABELS=("T3 Standard","T3 Unlimited","M5 Large","C5 Large")
METRICS=("events_per_second","stress_high_bogo_ops_sec","avg_latency_ms")

def req(ok,msg):
    if not ok: raise ValueError(msg)

def read_csv(p):
    with p.open(encoding="utf-8-sig",newline="") as f: return list(csv.DictReader(f))

def write_csv(p,rows):
    with p.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def eq(a,b):
    return math.isclose(float(a),float(b),rel_tol=1e-9,abs_tol=1e-9)

def number(v):
    return None if v in ("",None) else float(v)

def parse_stress(log):
    metrics=re.findall(r"^stress-ng: metrc: \[\d+\] cpu\s+(\d+)\s+([\d.]+)\s+[\d.]+\s+[\d.]+\s+([\d.]+)\s+[\d.]+",log,re.M)
    req(len(metrics)==2 and abs(float(metrics[0][1])-300)<2 and abs(float(metrics[1][1])-600)<2,
        "stress-ng missing/wrong runtime")
    return float(metrics[0][2]),float(metrics[1][2])

def version(log,pattern):
    m=re.search(pattern,log,re.M)
    req(m is not None,"Missing tool version")
    return m.group(1)

def load_run(root,rname,case,path,run,row):
    cid=run["command_id"]
    iid,typ,mode=runner.CASES[case]
    req(re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}",cid),"Bad command ID")
    req(run["round"]==rname and run["case"]==case and run["account"]==runner.ACCOUNT and
        run["region"]==runner.REGION and run["instance_id"]==iid and run["type"]==typ and
        run["credit_mode"]==mode and run["status"]=="success" and run["final_state"]=="stopped",
        f"{rname}/{case}: manifest wrong")
    payload=runner.build_payload(case,rname)
    req(run["source_sha256"]==runner.hash_file(runner.ORIGINAL) and
        run["payload_sha256"]==hashlib.sha256(payload.encode()).hexdigest() and
        (path.parent/"ssm-payload.txt").read_text()==payload,"Command source mismatch")
    cw=root/rname/"cloudwatch"/case/cid
    lp=root/rname/"logs"/case/cid
    files=[Path(str(cw)+s) for s in (".csv",".raw.json",".metadata.json")]
    files += [Path(str(lp)+s) for s in (".log",".ssm.json")]
    files += [path,path.parent/"stdout.log",path.parent/"stderr.log",
              path.parent/"invocation.json",path.parent/"ssm-payload.txt"]
    table=read_csv(files[0]);raw=runner.read(files[1]);meta=runner.read(files[2])
    log=files[3].read_text(encoding="utf-8");ssm=runner.read(files[4]);captured=runner.read(path.parent/"invocation.json")
    req(files[3].read_bytes()==(path.parent/"stdout.log").read_bytes(),"SSM log mismatch")
    for s in (ssm,captured):
        req(s["Status"]=="Success" and s["ResponseCode"]==0 and s["CommandId"]==cid and
            s["InstanceId"]==iid and s["DocumentName"]=="AWS-RunShellScript","Invalid SSM proof")
    start,end=runner.validate_log(log,case,rname)
    low,high=parse_stress(log)
    req(E.parse_time(run["benchmark_start_utc"])==start and E.parse_time(run["benchmark_end_utc"])==end,
        "Manifest timestamp mismatch")
    if run.get("manual"):
        req(run["start_requested_utc"] is None and run["stop_requested_utc"] is None and
            end<=E.parse_time(run["stopped_observed_utc"]),"Invalid manual stop observation")
    else:
        req(E.parse_time(run["start_requested_utc"]) <= E.parse_time(run["ssm_sent_utc"]) <= start < end <=
            E.parse_time(run["ssm_success_observed_utc"]) <= E.parse_time(run["stop_requested_utc"]) <=
            E.parse_time(run["stopped_observed_utc"]), "Invalid start/stop chronology")
    for k,v in {"case":case,"instance_id":iid,"instance_type":typ,"command_id":cid,
                "region":runner.REGION,"benchmark_start_utc":E.utc(start),"benchmark_end_utc":E.utc(end)}.items():
        req(meta[k]==row[k]==v,f"{rname}/{case}: metadata mismatch {k}")
    req(meta["ssm_status"]=="Success" and meta["period_seconds"]==300 and
        meta["required_missing_or_incomplete"]==[], "Incomplete metadata")
    qstart,qend=E.query_window(start,end)
    req(E.parse_time(meta["query_start_utc"])==qstart and E.parse_time(meta["query_end_utc_exclusive"])==qend,
        "Query window mismatch")
    specs=E.metric_list(case)
    req(not raw.get("NextToken") and {x["Id"] for x in raw["MetricDataResults"]}==
        {f"m{i}" for i in range(len(specs))} and len(raw["MetricDataResults"])==len(specs),"Incomplete query")
    for i,item in enumerate(sorted(raw["MetricDataResults"],key=lambda x:int(x["Id"][1:]))):
        req(item["Label"]==specs[i][0],"Metric label mismatch")
        times=[E.parse_time(t) for t in item["Timestamps"]]
        req(len(set(times))==len(times) and all(qstart<=t<qend and t==E.floor_5min(t) for t in times),
            "Raw timestamps invalid")
        req(all(isinstance(x,(int,float)) and math.isfinite(x) and x>=0 for x in item["Values"]),
            "Invalid raw metric value")
    values,statuses=E.parse_metrics(specs,raw)
    expected_ts={t for series in values.values() for t in series}
    req(len(table)==len(expected_ts) and {E.parse_time(r["timestamp_utc"]) for r in table}==expected_ts,
        "CSV timestamp mismatch")
    points=[]
    for r in sorted(table,key=lambda x:E.parse_time(x["timestamp_utc"])):
        t=E.parse_time(r["timestamp_utc"])
        overlap=E.overlaps(t,start,end)
        req(r["case"]==case and r["instance_id"]==iid and r["region"]==runner.REGION and
            int(r["period_seconds"])==300 and int(r["overlaps_benchmark"])==int(overlap),"CSV metadata mismatch")
        p={"round":rname,"case":case,"timestamp_utc":E.utc(t),"elapsed_minutes":round((t-start).total_seconds()/60,6),
           "overlaps_benchmark":int(overlap)}
        for metric,stat,_ in specs:
            col=f"{metric}_{stat}";x=number(r.get(col));y=values[col].get(t)
            req((x is None and y is None) or (x is not None and y is not None and eq(x,y)),
                f"CSV/JSON mismatch: {rname}/{case}/{col}")
        for name,stat in (("CPUUtilization","Average"),("CPUCreditBalance","Average"),("CPUCreditUsage","Sum"),
                          ("CPUSurplusCreditBalance","Average"),("CPUSurplusCreditsCharged","Sum")):
            col=f"{name}_{stat}"
            p[col]=number(r.get(col))
        points.append(p)
    for name,stat,required in specs:
        col=f"{name}_{stat}"
        if required:
            req(statuses[col]=={"Complete"} and sum(E.overlaps(t,start,end) for t in values[col])>=2,
                f"Required metric incomplete: {col}")
    perf=E.read_sysbench(log)
    for key,v in perf.items():
        req(eq(v,meta["sysbench"][key]) and eq(v,row[key]),f"Sysbench mismatch {key}")
    cpu=[v for t,v in values["CPUUtilization_Average"].items() if E.overlaps(t,start,end)]
    req(abs(mean(cpu)-float(row["mean_cpu_overlapping_5min_buckets_pct"]))<0.00011,"CPU summary mismatch")
    credit=sorted(values.get("CPUCreditBalance_Average",{}).items())
    usage=[v for t,v in values.get("CPUCreditUsage_Sum",{}).items() if E.overlaps(t,start,end)]
    charged=values.get("CPUSurplusCreditsCharged_Sum",{})
    charged_complete=statuses.get("CPUSurplusCreditsCharged_Sum")=={"Complete"}
    observed_charge=sum(charged.values()) if charged and charged_complete else None
    first=credit[0] if credit else (None,None)
    last=credit[-1] if credit else (None,None)
    pre=[(t,v) for t,v in credit if t+runner.dt.timedelta(seconds=300)<=start]
    summary={"round":rname,"case":case,"instance_id":iid,"command_id":cid,"benchmark_start_utc":E.utc(start),
             "benchmark_end_utc":E.utc(end),"query_start_utc":E.utc(qstart),"query_end_utc_exclusive":E.utc(qend),
             "stop_requested_utc":run["stop_requested_utc"],"stopped_observed_utc":run["stopped_observed_utc"],
             "seconds_end_to_stop_request":(E.parse_time(run["stop_requested_utc"])-end).total_seconds() if run["stop_requested_utc"] else None,
             "duration_seconds":(end-start).total_seconds(),**perf,"stress_low_bogo_ops_sec":low,
             "stress_high_bogo_ops_sec":high,"cpu_mean_overlapping_buckets_pct":round(mean(cpu),4),
             "cpu_max_overlapping_buckets_pct":max(cpu),"cpu_bucket_count":len(cpu),
             "first_credit_timestamp_utc":E.utc(first[0]) if first[0] else None,
             "first_observed_credit":first[1],"last_prebenchmark_credit":pre[-1][1] if pre else None,
             "last_prebenchmark_credit_timestamp_utc":E.utc(pre[-1][0]) if pre else None,
             "last_observed_credit":last[1],"credit_usage_overlapping_buckets_sum":sum(usage) if usage else None,
             "charged_credits_observed_sum":observed_charge,"charged_points":len(charged),
             "charged_usd_est_0_05_per_vcpu_hour":round(observed_charge*.05/60,8) if observed_charge is not None else None,
             "charged_metric_status":("not-applicable" if case!="t3-unlimited" else
                 ("observed-not-invoice" if observed_charge is not None else "missing-or-incomplete")),
             "cpu_model":E.field(log,"CPU_MODEL"),"os":E.field(log,"OS"),
             "sysbench_version":version(log,r"^sysbench ([\d.]+)\s*$"),
             "stress_ng_version":version(log,r"^stress-ng, version ([\d.]+)")}
    req(all(math.isfinite(float(summary[k])) and summary[k]>0 for k in METRICS),"Invalid performance value")
    return summary,points,files

def spread(a,b):
    avg=(a+b)/2
    return {"round_01":a,"round_02":b,"mean":avg,"min":min(a,b),"max":max(a,b),
            "range":abs(a-b),"range_pct_of_mean":abs(a-b)/avg*100 if avg else None}

def validate(root):
    summaries=[];points=[];files=[];seen=set()
    for name in ROUNDS:
        good=runner.successes(root,name)
        req(set(good)==set(CASES),f"{name}: cần đúng 4 success (hiện {len(good)}).")
        summary_path=root/name/"benchmark-summary.csv"
        rows=read_csv(summary_path)
        req(len(rows)==4 and {r["case"] for r in rows}==set(CASES),f"{name}: summary phải có 4 dòng")
        files.append(summary_path)
        for case in CASES:
            path,run=good[case]
            req(run["command_id"] not in seen,"Command ID duplicated between runs")
            seen.add(run["command_id"])
            row=next(r for r in rows if r["case"]==case)
            s,p,f=load_run(root,name,case,path,run,row)
            summaries.append(s);points.extend(p);files.extend(f)
    for case in CASES:
        a,b=[s for s in summaries if s["case"]==case]
        req(E.parse_time(a["query_end_utc_exclusive"])<=E.parse_time(b["query_start_utc"]),
            f"{case}: query windows overlap")
        req(E.parse_time(a["stopped_observed_utc"])<E.parse_time(b["benchmark_start_utc"]),
            f"{case}: no stop between repeats")
    req(len(seen)==8,"Need eight distinct SSM Command IDs")
    variability=[]
    for case in CASES:
        a,b=[s for s in summaries if s["case"]==case]
        for k in METRICS:
            variability.append({"case":case,"metric":k,**spread(a[k],b[k]),
                                "same_cpu_model":a["cpu_model"]==b["cpu_model"],
                                "same_tool_versions":(a["sysbench_version"],a["stress_ng_version"])==
                                                     (b["sysbench_version"],b["stress_ng_version"])})
    return summaries,points,variability,files

def figures(out,points,sums):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    colors=["#2563eb","#e49027"]
    plt.rcParams.update({"font.size":10,"figure.dpi":150,"axes.spines.top":False,"axes.spines.right":False})
    fig,axes=plt.subplots(1,2,figsize=(12,5))
    pos=np.arange(4)
    for ax,key,title in zip(axes, METRICS[:2],("Sysbench (events/s)","Stress-ng high (bogo ops/s)")):
        for j,name in enumerate(ROUNDS):
            vals=[next(s[key] for s in sums if s["case"]==c and s["round"]==name) for c in CASES]
            bars=ax.bar(pos+(j-.5)*.35,vals,.35,label=name,color=colors[j]);ax.bar_label(bars,fmt="%.1f",fontsize=8,padding=2)
        ax.set_xticks(pos,LABELS,rotation=15,ha="right");ax.set_title(title);ax.grid(axis="y",alpha=.2)
        ax.set_ylim(0,ax.get_ylim()[1]*1.15);ax.legend()
    fig.suptitle("Two new AWS benchmark rounds (8 actual SSM commands)")
    fig.tight_layout();fig.savefig(out/"01-repeat-throughput.png",bbox_inches="tight");plt.close(fig)
    def line_figure(metric,stat,cases,labels,file,title,unit):
        fig,axes=plt.subplots(1,2,figsize=(12,4.8),sharey=True)
        palette=["#2563eb","#d97706","#64748b","#059669"]
        for ax,name in zip(axes,ROUNDS):
            for c,l,col in zip(cases,labels,palette):
                data=[p for p in points if p["round"]==name and p["case"]==c]
                ax.plot([p["elapsed_minutes"] for p in data],
                        [p[metric+"_"+stat] if p[metric+"_"+stat] is not None else float("nan") for p in data],
                        marker="o",label=l,color=col)
            ax.axvspan(0,5,color="#94a3b8",alpha=.1);ax.axvspan(5,6,color="#f59e0b",alpha=.12)
            ax.axvspan(6,16,color="#60a5fa",alpha=.1);ax.set_title(name)
            ax.set_xlabel("Minutes from benchmark start (5-min bucket start)");ax.grid(alpha=.2);ax.legend()
        axes[0].set_ylabel(unit);fig.suptitle(title);fig.tight_layout();fig.savefig(out/file,bbox_inches="tight");plt.close(fig)
    line_figure("CPUCreditBalance","Average",CASES[:2],LABELS[:2],"02-credit-balance.png",
                "CPU credit balance – T3, two independent rounds","Credits (Average)")
    line_figure("CPUCreditUsage","Sum",CASES[:2],LABELS[:2],"03-credit-usage.png",
                "CPU credit usage – T3, two independent rounds","Credits per bucket (Sum)")
    line_figure("CPUUtilization","Average",CASES,LABELS,"04-cpu-utilization.png",
                "CPU utilization across all four cases","CPU utilization (%)")

def findings(sums,var):
    lines=["# Kết quả chạy lại tuần 3 – dữ liệu AWS thực",
           "", "Đã đối chiếu 8 Command ID khác nhau, 2 lượt mới mỗi case; dữ liệu tuần 2 giữ nguyên và không tính vào trung bình dưới đây.",
           "", "## So sánh hai lượt", "",
           "| Case | Sysbench L1 | L2 | TB | Biến động % | Stress-ng cao L1 | L2 | TB | Biến động % |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    def v(c,k):return next(x for x in var if x["case"]==c and x["metric"]==k)
    for c in CASES:
        a,b=v(c,METRICS[0]),v(c,METRICS[1])
        vals=[a[x] for x in ("round_01","round_02","mean","range_pct_of_mean")]+[b[x] for x in ("round_01","round_02","mean","range_pct_of_mean")]
        lines.append("| "+c+" | "+" | ".join(f"{x:.2f}" for x in vals)+" |")
    lines += ["","Sysbench: events/s; stress-ng: bogo ops/s (real time). Biến động = (max − min) / trung bình × 100%; không phải độ lệch chuẩn hay kiểm định thống kê.",
              "", "## CPU Credit và điều kiện đo", "",
              "| Lượt | Case | Mẫu credit đầu (không phải giá trị chính xác lúc bắt đầu) | Credit cuối | CPU cao nhất (%) | Charged credit quan sát |",
              "|---|---|---:|---:|---:|---:|"]
    def fmt(x):return "N/A" if x is None else f"{x:.4f}"
    for s in sums:
        lines.append(f"| {s['round']} | {s['case']} | {fmt(s['first_observed_credit'])} | {fmt(s['last_observed_credit'])} | {s['cpu_max_overlapping_buckets_pct']:.2f} | {fmt(s['charged_credits_observed_sum'])} |")
    lines += ["","Mẫu credit trước benchmark và timestamp (nếu có) nằm trong per-run.csv; thời gian dừng/độ trễ dừng cũng được lưu. M5/C5 không áp dụng CPU Credit. Nếu charged metric thiếu, để N/A, không thay bằng 0; nếu ghi nhận 0 cũng chỉ là cửa sổ truy vấn. Ước tính USD theo mức tham khảo 0,05 USD/vCPU-giờ, không phải hóa đơn.",
              "", "## Nhận xét dựa trên số liệu", ""]
    for k,label in zip(METRICS[:2],("sysbench","stress-ng tải cao")):
        best=max(CASES,key=lambda c:v(c,k)["mean"])
        most=max(CASES,key=lambda c:v(c,k)["range_pct_of_mean"])
        lines.append(f"- {label}: trung bình cao nhất thuộc {best} ({v(best,k)['mean']:.2f}); độ biến động lớn nhất thuộc {most} ({v(most,k)['range_pct_of_mean']:.2f}%).")
    a,b=v(CASES[0],METRICS[1]),v(CASES[1],METRICS[1])
    lines.append(f"- Stress-ng tải cao: T3 Standard trung bình {a['mean']:.2f}, T3 Unlimited {b['mean']:.2f} bogo ops/s. Đối chiếu hai biểu đồ credit và từng lượt trước khi giải thích nguyên nhân; điều kiện credit ban đầu có thể khác nhau.")
    for c in CASES:
        a,b=[s for s in sums if s["case"]==c]
        if a["cpu_model"]!=b["cpu_model"] or (a["sysbench_version"],a["stress_ng_version"])!=(b["sysbench_version"],b["stress_ng_version"]):
            lines.append(f"- Lưu ý {c}: CPU model hoặc phiên bản công cụ thay đổi giữa hai lượt; không kết luận do instance family đơn thuần.")
    lines += ["","## Khuyến nghị cần xác nhận khi viết báo cáo","",
              "- T3 Standard: tải nhẹ, burst ngắn và chấp nhận giới hạn khi hết credit. Đối chiếu mức credit và kết quả tải cao ở cả hai lượt.",
              "- T3 Unlimited: tải biến động cần tiếp tục burst, cân nhắc surplus credit. Kiểm tra charged metric sau khi dừng và báo giá thực; không mặc định phí bằng 0.",
              "- M5: workload tổng quát cần RAM 8 GiB và CPU ổn định, chưa thực nghiệm RAM/I/O.",
              "- C5: ứng viên cho CPU-bound, cần đối chiếu thông lượng trung bình và biến động thực tế ở bảng trên, không mặc định luôn nhanh nhất.",
              "", "Mỗi case chỉ có hai lượt mới, không đủ suy rộng thống kê; bài đo CPU ngắn, không đo hiệu năng web, RAM, đĩa hoặc mạng. Không suy diễn hóa đơn từ chi phí giả định.",
              "", "Ảnh SSM và End Lab phải do sinh viên chụp trong phiên thật; script không xác nhận ảnh hay thao tác End Lab."]
    return "\n".join(lines)+"\n"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=runner.HERE.parents[1]/"evidence/week-03/rebenchmark")
    args=p.parse_args();root=args.root.resolve()
    try:
        sums,points,var,files=validate(root)
        tmp=Path(tempfile.mkdtemp(prefix=".comparison-",dir=root))
        try:
            write_csv(tmp/"per-run.csv",sums);write_csv(tmp/"aligned-cloudwatch.csv",points)
            write_csv(tmp/"variability.csv",var)
            (tmp/"source-sha256.txt").write_text("".join(f"{runner.hash_file(f)}  {f.relative_to(root).as_posix()}\n" for f in sorted(set(files))),encoding="utf-8")
            (tmp/"findings.md").write_text(findings(sums,var),encoding="utf-8")
            figures(tmp,points,sums)
            out=root/"comparison";out.mkdir(exist_ok=True)
            for f in tmp.iterdir(): f.replace(out/f.name)
        finally: shutil.rmtree(tmp)
        print(f"PASS: {len(sums)} real runs, {len(points)} metric rows, {len(set(files))} source files. Output {out}")
        return 0
    except Exception as e:
        print("BLOCKED: "+str(e)+"\nKhông sử dụng kết quả cũ/mẫu. Chỉ báo cáo khi đủ 8 lượt thật.",file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())
