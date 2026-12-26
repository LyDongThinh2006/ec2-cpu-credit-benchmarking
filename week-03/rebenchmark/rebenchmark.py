#!/usr/bin/env python3
"""Run 1 controlled round of 4 existing tagged instances. Python + AWS CLI v2.
No creation, permissions change, deletion or force-stop. Explicit --execute.
"""
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
REGION = "us-east-1"
ACCOUNT = "590184001495"
TAGS = {"Project": "EC2-Benchmarking", "Owner": "24110337"}
CASES = {
    "t3-standard": ("i-0c8e45e0a399bd9d7", "t3.medium", "standard"),
    "t3-unlimited": ("i-00a914733efd4537f", "t3.medium", "unlimited"),
    "m5-large": ("i-00ec27e9ec66ca32b", "m5.large", None),
    "c5-large": ("i-0d2152d74892424b9", "c5.large", None),
}
IDS = [x[0] for x in CASES.values()]
ORIGINAL = HERE / "vendor/ssm-command.txt"
EXPORTER = HERE / "vendor/export-cloudwatch.py"
MIN_DATE = dt.datetime(2026, 12, 24, 18, 38, 6, tzinfo=dt.timezone.utc)
CANCEL = threading.Event()
PRINT_LOCK = threading.Lock()
TERMINAL = {"Success", "Failed", "TimedOut", "Cancelled", "Undeliverable", "Terminated",
            "Delivery Timed Out", "Execution Timed Out", "InvalidPlatform", "AccessDenied"}
spec = importlib.util.spec_from_file_location("week2_exporter", EXPORTER)
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)

def now():
    return dt.datetime.now(dt.timezone.utc)

def iso(t=None):
    return (t or now()).astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

def say(*args):
    with PRINT_LOCK:
        print(iso(), *args, flush=True)

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def aws(*args):
    cmd = ["aws", "--region", REGION, "--output", "json", "--no-cli-pager", *args]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=55,
                       env={**os.environ, "AWS_RETRY_MODE": "standard", "AWS_MAX_ATTEMPTS": "2"})
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "AWS CLI error")
    return json.loads(r.stdout or "{}")

def tags(x):
    return {v["Key"]: v["Value"] for v in x.get("Tags", [])}

def owned(x):
    return all(tags(x).get(k) == v for k,v in TAGS.items())

def account():
    actual = aws("sts", "get-caller-identity")["Account"]
    require(actual == ACCOUNT, f"Sai AWS account: {actual}; không thao tác.")
    return actual

def instance_map(*ids):
    results = aws("ec2", "describe-instances", "--instance-ids", *ids)
    return {i["InstanceId"]: i for r in results["Reservations"] for i in r["Instances"]}

def instance_state(iid):
    return instance_map(iid)[iid]["State"]["Name"]

def preflight():
    acc = account()
    instances = instance_map(*IDS)
    require(set(instances) == set(IDS), "Thiếu instance của tuần 2.")
    modes = {x["InstanceId"]: x["CpuCredits"] for x in aws(
        "ec2", "describe-instance-credit-specifications", "--instance-ids",
        CASES["t3-standard"][0], CASES["t3-unlimited"][0])["InstanceCreditSpecifications"]}
    active_result = aws("ec2", "describe-instances", "--filters",
                        "Name=instance-state-name,Values=pending,running,stopping,shutting-down")
    active = [x["InstanceId"] for r in active_result["Reservations"] for x in r["Instances"]
              if x["InstanceId"] not in IDS]
    require(not active, f"Instance ngoài benchmark đang hoạt động: {active}; không tự dừng.")
    checked = []
    sgids, volumeids = set(), set()
    for case, (iid, typ, mode) in CASES.items():
        i = instances[iid]
        state = i["State"]["Name"]
        cpu = i.get("CpuOptions", {})
        profile = i.get("IamInstanceProfile", {}).get("Arn", "").split("/")[-1]
        require(i["InstanceType"] == typ and owned(i), f"{case}: sai type/tag.")
        require(cpu.get("CoreCount", 0) * cpu.get("ThreadsPerCore", 0) == 2,
                f"{case}: không đúng 2 vCPU.")
        require(profile == "LabInstanceProfile" and i.get("MetadataOptions", {}).get("HttpTokens") == "required",
                f"{case}: sai cấu hình IAM/IMDSv2.")
        require(i.get("Architecture") == "x86_64", f"{case}: sai architecture.")
        require(i.get("Monitoring", {}).get("State") == "disabled", f"{case}: không dùng basic monitoring như tuần 2.")
        require(i.get("InstanceLifecycle") is None, f"{case}: không phải On-Demand.")
        require(mode is None or modes.get(iid) == mode, f"{case}: sai credit mode.")
        sg = [g["GroupId"] for g in i["SecurityGroups"]]
        vol = [v["Ebs"]["VolumeId"] for v in i["BlockDeviceMappings"] if "Ebs" in v]
        require(bool(sg) and len(vol) == 1, f"{case}: kiểm tra SG/volume.")
        sgids.update(sg); volumeids.update(vol)
        checked.append({"case":case,"instance_id":iid,"instance_type":typ,"state":state,
                        "vcpu":2,"credit_mode":mode,"profile":profile,"imdsv2":"required",
                        "public_ipv4":bool(i.get("PublicIpAddress")),"ami":i.get("ImageId"),
                        "az":i.get("Placement",{}).get("AvailabilityZone"),"tags":tags(i),
                        "security_group_ids":sg,"volume_ids":vol})
    require(all(x["state"] == "stopped" for x in checked), "4 EC2 phải Stopped trước đợt chạy: " +
            str([(x["case"], x["state"]) for x in checked]))
    groups = aws("ec2", "describe-security-groups", "--group-ids", *sorted(sgids))["SecurityGroups"]
    require(len(groups) == len(sgids) and all(owned(g) and not g["IpPermissions"] for g in groups),
            "SG thiếu tag hoặc có inbound; không tự sửa.")
    volumes = aws("ec2", "describe-volumes")["Volumes"]
    selected = [v for v in volumes if v["VolumeId"] in volumeids]
    require(len(selected) == len(volumeids) == 4 and
            all(owned(v) and v["VolumeType"] == "gp3" and v["Size"] == 12 for v in selected),
            "EBS không khớp 4 gp3 12 GiB và tags.")
    require(sum(v["Size"] for v in volumes) <= 100, "Tổng EBS region vượt 100 GiB; dừng.")
    return {"time_utc":iso(),"account":acc,"region":REGION,"instances":checked,
            "security_groups":[{"id":g["GroupId"],"inbound_count":len(g["IpPermissions"]),
                                "tags":tags(g)} for g in groups],
            "region_ebs_gib":sum(v["Size"] for v in volumes),"benchmark_ebs_gib":48,
            "other_active_instances":[],"ssm_source_sha256":hash_file(ORIGINAL),
            "exporter_sha256":hash_file(EXPORTER)}

def wait_for(check, seconds, label, interrupt=True):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if interrupt and CANCEL.is_set():
            raise RuntimeError("Đã yêu cầu hủy.")
        result = check()
        if result:
            return result
        time.sleep(8)
    raise RuntimeError(f"Hết thời gian chờ {label}.")

def ready(iid):
    states = aws("ec2", "describe-instance-status", "--include-all-instances",
                 "--instance-ids", iid)["InstanceStatuses"]
    if not any(x["InstanceState"]["Name"]=="running" and x["InstanceStatus"]["Status"]=="ok"
               and x["SystemStatus"]["Status"]=="ok" for x in states):
        return False
    info = aws("ssm", "describe-instance-information", "--filters", f"Key=InstanceIds,Values={iid}")
    return any(x["InstanceId"] == iid and x["PingStatus"]=="Online" for x in info["InstanceInformationList"])

def build_payload(case, round_name):
    src = ORIGINAL.read_text(encoding="utf-8")
    require(src.count("CASE=t3-standard\n") == 1, "Unexpected week 2 source.")
    return f"echo REBENCHMARK_ROUND={round_name}\n" + src.replace("CASE=t3-standard\n",f"CASE={case}\n",1)

def validate_log(log, case, round_name):
    iid, typ, _ = CASES[case]
    for k,v in {"CASE":case,"INSTANCE_ID":iid,"INSTANCE_TYPE":typ,"REGION":REGION,
                "VCPU":"2","ARCH":"x86_64","BENCHMARK_STATUS":"success",
                "REBENCHMARK_ROUND":round_name}.items():
        require(exporter.field(log,k)==v, f"{case}: log sai {k}.")
    require(log.rstrip().endswith("BENCHMARK_STATUS=success"), f"{case}: marker kết thúc thiếu.")
    require(exporter.field(log,"OS").startswith("Ubuntu 24.04"), f"{case}: sai OS.")
    phase_times = [exporter.parse_time(exporter.field(log,k+"_UTC")) for k in
                   ("BENCHMARK_START","STRESS_LOW_START","STRESS_LOW_END","SYSBENCH_START",
                    "SYSBENCH_END","STRESS_HIGH_START","STRESS_HIGH_END","BENCHMARK_END")]
    require(phase_times == sorted(phase_times) and phase_times[0] > MIN_DATE, "Sai thứ tự/thời gian hoặc log tuần 2.")
    for a,b,wanted in ((1,2,300),(3,4,60),(5,6,600)):
        require(abs((phase_times[b]-phase_times[a]).total_seconds()-wanted)<=8, "Sai thời lượng pha benchmark.")
    require(950 <= (phase_times[-1]-phase_times[0]).total_seconds() <= 990, "Sai tổng thời lượng benchmark.")
    require(re.search(r"Number of threads: 2\b",log) and re.search(r"Prime numbers limit: 20000\b",log),
            "Sai tham số sysbench.")
    exporter.read_sysbench(log)
    return phase_times[0], phase_times[-1]

def invocation(iid, cid):
    try:
        return aws("ssm", "get-command-invocation", "--command-id", cid, "--instance-id", iid)
    except RuntimeError as e:
        if "InvocationDoesNotExist" in str(e):
            return None  # AWS eventual consistency
        raise

def save_invocation(directory, response):
    # no signed StandardOutputUrl / StandardErrorUrl.
    fields = ("CommandId","InstanceId","DocumentName","ResponseCode","Status","StatusDetails",
              "ExecutionStartDateTime","ExecutionEndDateTime","ExecutionElapsedTime")
    write(directory/"invocation.json", {k:response.get(k) for k in fields})
    (directory/"stdout.log").write_text(response.get("StandardOutputContent",""), encoding="utf-8")
    (directory/"stderr.log").write_text(response.get("StandardErrorContent",""), encoding="utf-8")

def stop_and_confirm(iid, record, path):
    record["stop_requested_utc"] = iso()
    write(path,record)
    # Retry state lookup even if one API call fails; never force stop.
    for n in range(3):
        try:
            state = instance_state(iid)
            if state not in ("stopped","stopping"):
                require(state in ("pending","running"), f"Unexpected state: {state}")
                aws("ec2","stop-instances","--instance-ids",iid)
            wait_for(lambda: instance_state(iid)=="stopped", 240, f"{iid} stopped", interrupt=False)
            record["stopped_observed_utc"] = iso()
            record["final_state"] = "stopped"
            write(path,record)
            say(iid,"STOPPED")
            return True
        except Exception as e:
            record["stop_error"] = str(e)
            write(path,record)
            say("STOP warning:", iid, e)
            time.sleep(3)
    record["final_state"] = "unknown"
    write(path,record)
    say("ALERT: MANUALLY STOP",iid)
    return False

def run_case(root, name, case):
    iid, typ, mode = CASES[case]
    directory = root/name/"attempts"/case/now().strftime("%Y%m%dT%H%M%S%fZ")
    directory.mkdir(parents=True)
    p = directory/"run.json"
    payload = build_payload(case,name)
    record = {"round":name,"case":case,"instance_id":iid,"type":typ,"credit_mode":mode,
              "account":ACCOUNT,"region":REGION,"created_utc":iso(),"status":"started",
              "source_sha256":hash_file(ORIGINAL),"payload_sha256":hashlib.sha256(payload.encode()).hexdigest()}
    write(p,record)
    (directory/"ssm-payload.txt").write_text(payload,encoding="utf-8")
    attempted = False
    valid = False
    try:
        require(not CANCEL.is_set(),"Canceled before start")
        require(instance_state(iid)=="stopped", f"{iid} not stopped")
        attempted = True  # mark before mutating API to clean up uncertain response
        record["start_requested_utc"]=iso()
        write(p,record)
        aws("ec2","start-instances","--instance-ids",iid)
        say(name,case,"waiting for EC2 status checks / SSM Online")
        wait_for(lambda: ready(iid), 420, f"{case} SSM")
        # Capture actual configuration while running; not a claim no public IP while running.
        i = instance_map(iid)[iid]
        require(owned(i) and i["InstanceType"]==typ,"Unexpected running instance")
        record["running_observed_utc"]=iso()
        record["has_public_ipv4_while_running"]=bool(i.get("PublicIpAddress"))
        write(p,record)
        require(not CANCEL.is_set(),"Canceled before SSM")
        response=aws("ssm","send-command","--document-name","AWS-RunShellScript",
                     "--instance-ids",iid,"--comment",f"Week3 {name} {case}",
                     "--timeout-seconds","120","--parameters",
                     json.dumps({"commands":[payload],"executionTimeout":["1800"]}))
        cid=response["Command"]["CommandId"]
        record["command_id"]=cid
        record["ssm_sent_utc"]=iso()
        write(p,record)
        say(name,case,"SSM Command ID =",cid)
        previous=None
        def finished():
            nonlocal previous
            inv=invocation(iid,cid)
            if not inv:
                return None
            status=inv.get("Status")
            if status != previous:
                say(case,status); previous=status
            return inv if status in TERMINAL or inv.get("StatusDetails") in TERMINAL else None
        inv=wait_for(finished,1800,f"{case} benchmark")
        save_invocation(directory,inv)
        require(inv.get("Status")=="Success" and inv.get("ResponseCode")==0 and
                inv.get("InstanceId")==iid and inv.get("CommandId")==cid and
                inv.get("DocumentName")=="AWS-RunShellScript","SSM failed or ID mismatch")
        start,end = validate_log(inv.get("StandardOutputContent",""),case,name)
        record["benchmark_start_utc"]=iso(start);record["benchmark_end_utc"]=iso(end)
        record["ssm_success_observed_utc"]=iso()
        valid=True
        say(case,"SUCCESS; stop now")
    except Exception as e:
        record["error"]=str(e)
        say(case,"ERROR:",e)
        if record.get("command_id") and not valid:
            try:
                aws("ssm","cancel-command","--command-id",record["command_id"],"--instance-ids",iid)
            except Exception as exc:
                record["cancel_error"]=str(exc)
    finally:
        write(p,record)
        stopped=stop_and_confirm(iid,record,p) if attempted else False
        record["status"]="success" if valid and stopped else "failed"
        write(p,record)
    return record["status"]=="success"

def successes(root, round_name):
    result={}
    for case in CASES:
        files=list((root/round_name/"attempts"/case).glob("*/run.json"))
        good=[(p,read(p)) for p in files if read(p).get("status")=="success"]
        require(len(good)<=1,f"{round_name}: nhiều success cho {case}; chọn theo bằng chứng, không bỏ tùy ý.")
        if good:
            result[case]=good[0]
    return result

def require_stopped():
    states=instance_map(*IDS)
    require(set(states)==set(IDS) and all(x["State"]["Name"]=="stopped" for x in states.values()),
            "Không đủ 4 Stopped. Kiểm tra EC2 Console ngay.")

def round_gap(root):
    first=successes(root,"round-01")
    require(set(first)==set(CASES),"Round 1 chưa đủ 4 success.")
    # Query starts 1 bucket before next benchmark; allow previous padded end to fully finish.
    next_allowed=max(max(exporter.query_window(exporter.parse_time(r["benchmark_start_utc"]),
                       exporter.parse_time(r["benchmark_end_utc"]))[1],
                       exporter.parse_time(r["stopped_observed_utc"])) for _,r in first.values()) + dt.timedelta(minutes=5)
    require(now()>=next_allowed, f"Giữ máy stopped; Round 2 chỉ bắt đầu sau {iso(next_allowed)} (UTC).")

def collect(root, name):
    account(); require_stopped()
    good=successes(root,name)
    require(set(good)==set(CASES),f"{name}: thiếu lượt thành công: {sorted(set(CASES)-set(good))}")
    failed=[]
    for case,(p,r) in good.items():
        # Query beyond benchmark end is intentional, to include post-stop surplus.
        _,end=exporter.query_window(exporter.parse_time(r["benchmark_start_utc"]),
                                   exporter.parse_time(r["benchmark_end_utc"]))
        if now()<end+dt.timedelta(minutes=3):
            say("WAIT:",case,"CloudWatch window not ready until",iso(end+dt.timedelta(minutes=3)))
            failed.append(case);continue
        cmd=[sys.executable,str(EXPORTER),"--case",case,"--instance-id",r["instance_id"],
             "--command-id",r["command_id"],"--region",REGION,"--evidence-dir",str(root/name)]
        if subprocess.run(cmd).returncode:
            failed.append(case)
        else:
            # Compare fetched log byte-for-byte against captured stdout from actual invocation.
            log=root/name/"logs"/case/(r["command_id"]+".log")
            require(log.read_bytes()==(p.parent/"stdout.log").read_bytes(),f"{case}: SSM log mismatch.")
    if failed:
        say("INCOMPLETE:",failed,"Giữ EC2 stopped; chờ 5-10 phút và collect lại. Không chạy benchmark lại.")
        return 2
    say(name,"COLLECTED 4/4")
    return 0

def register_manual(root,name,case,cid):
    # Manual fallback: read actual SSM invocation/config after user stopped the machine.
    # Do not invent start/stop request timestamps; screenshot is required separately.
    require(re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}",cid),
            "Command ID không hợp lệ.")
    require(case not in successes(root,name),"Case này đã có success; không đăng ký trùng.")
    require(not any(cid==r["command_id"] for n in ("round-01","round-02") for _,r in successes(root,n).values()),
            "Command ID đã được dùng.")
    snapshot=preflight()
    iid,typ,mode=CASES[case]
    inv=invocation(iid,cid)
    require(inv and inv.get("Status")=="Success" and inv.get("ResponseCode")==0 and
            inv.get("InstanceId")==iid and inv.get("CommandId")==cid and
            inv.get("DocumentName")=="AWS-RunShellScript","SSM chưa Success hoặc sai ID.")
    start,end=validate_log(inv["StandardOutputContent"],case,name)
    if name=="round-02":
        first=successes(root,"round-01")
        require(set(first)==set(CASES),"Round 1 chưa đủ.")
        prior=first[case][1]
        old_end=exporter.query_window(exporter.parse_time(prior["benchmark_start_utc"]),
                     exporter.parse_time(prior["benchmark_end_utc"]))[1]
        require(old_end<=exporter.query_window(start,end)[0] and
                exporter.parse_time(prior["stopped_observed_utc"])<start,
                "Khoảng hai lượt bị chồng hoặc chưa xác nhận stop lượt 1.")
    directory=root/name/"attempts"/case/("manual-"+now().strftime("%Y%m%dT%H%M%S%fZ"))
    directory.mkdir(parents=True)
    save_invocation(directory,inv)
    payload=build_payload(case,name)
    (directory/"ssm-payload.txt").write_text(payload,encoding="utf-8")
    # Verify the actual SSM command parameters when permission allows. Fail closed.
    commands=aws("ssm","list-commands","--command-id",cid).get("Commands",[])
    require(len(commands)==1 and commands[0].get("Parameters",{}).get("commands")==[payload],
            "Không xác nhận được SSM payload nguyên văn; không đăng ký. Gửi lỗi để đối chiếu.")
    write(directory/"run.json",{"round":name,"case":case,"instance_id":iid,"type":typ,"credit_mode":mode,
        "account":ACCOUNT,"region":REGION,"status":"success","final_state":"stopped","manual":True,
        "source_sha256":hash_file(ORIGINAL),"payload_sha256":hashlib.sha256(payload.encode()).hexdigest(),
        "command_id":cid,"benchmark_start_utc":iso(start),"benchmark_end_utc":iso(end),
        "start_requested_utc":None,"ssm_sent_utc":None,"ssm_success_observed_utc":iso(),
        "stop_requested_utc":None,"stopped_observed_utc":snapshot["time_utc"],
        "note":"Manual stop observed after run; exact stop request time unavailable. Require console image."})
    write(directory/"manual-postflight.json",snapshot)
    say(name,case,"registered actual SSM Success and Stopped; no exact stop latency available.")
    return 0

def main():
    pa=argparse.ArgumentParser(description=__doc__)
    pa.add_argument("action",choices=("check","run","collect","status","payload","register-manual"))
    pa.add_argument("--round",type=int,choices=(1,2))
    pa.add_argument("--case",choices=CASES)
    pa.add_argument("--command-id")
    pa.add_argument("--root",type=Path,default=HERE.parents[1]/"evidence/week-03/rebenchmark")
    pa.add_argument("--execute",action="store_true",help="Cho phép start/stop đúng 4 máy đã xác thực.")
    args=pa.parse_args()
    root=args.root.resolve()
    try:
        if args.action=="payload":
            require(args.round and args.case,"Cần --round và --case.")
            print(build_payload(args.case,f"round-{args.round:02d}"),end="")
            return 0
        if args.action=="check":
            if args.round==2:
                round_gap(root)
            snapshot=preflight()
            write(root/"preflight"/(now().strftime("%Y%m%dT%H%M%SZ")+".json"),snapshot)
            print(json.dumps(snapshot,indent=2))
            say("PREFLIGHT PASS; no resource modified.")
            return 0
        if args.action=="status":
            account()
            states=instance_map(*IDS)
            for case,(iid,typ,mode) in CASES.items():
                say(case,iid,states[iid]["State"]["Name"])
            for n in (1,2):
                good=successes(root,f"round-{n:02d}")
                say(f"round-{n:02d}",len(good),"/4 recorded successful + stopped.")
            return 0 if all(x["State"]["Name"]=="stopped" for x in states.values()) else 2
        require(args.round is not None,"Chỉ định --round 1 hoặc 2.")
        name=f"round-{args.round:02d}"
        if args.action=="collect":
            return collect(root,name)
        if args.action=="register-manual":
            require(args.case and args.command_id,"Cần --case, --command-id.")
            return register_manual(root,name,args.case,args.command_id)
        require(args.execute,"Không start/stop nếu thiếu --execute.")
        if args.round==2:
            round_gap(root)
        good=successes(root,name)
        todo=[c for c in CASES if c not in good]
        require(bool(todo),"Đợt này đủ 4 success; không chạy trùng.")
        p=preflight()
        write(root/name/"preflight"/(now().strftime("%Y%m%dT%H%M%SZ")+".json"),p)
        for s in (signal.SIGINT,signal.SIGTERM):
            signal.signal(s,lambda *_: CANCEL.set())
        say("Running cases:",todo,". Stay in CloudShell and watch EC2 Console.")
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(lambda c:run_case(root,name,c),todo))
        require_stopped()
        done=successes(root,name)
        say(name,"SUCCESS + STOPPED",len(done),"/4")
        return 0 if all(results) and len(done)==4 else 2
    except Exception as e:
        say("ERROR:",e)
        say("Check EC2 Console. Nếu bất kỳ máy benchmark còn Running, Stop ngay.")
        return 1

if __name__=="__main__":
    sys.exit(main())
