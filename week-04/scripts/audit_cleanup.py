#!/usr/bin/env python3
"""Kiểm kê AWS chỉ đọc. Không Stop/Terminate/Delete và không sửa tài nguyên."""
import argparse, datetime as dt, json, os, pathlib, re, subprocess, sys
ACCOUNT, REGION = "590184001495", "us-east-1"
PROJECT, OWNER = "EC2-Benchmarking", "24110337"
INSTANCES = {
    "t3-standard": "i-0c8e45e0a399bd9d7",
    "t3-unlimited": "i-00a914733efd4537f",
    "m5-large": "i-00ec27e9ec66ca32b",
    "c5-large": "i-0d2152d74892424b9",
}
VOLUMES = ["vol-051d48260f81f0b6d", "vol-02d43e2dbc9e976ae", "vol-0d94fc98d1dfa0fba", "vol-0d89b4a1fc130fab9"]
GROUP = "sg-0e8e38b03fc418749"
FILTERS = [f"Name=tag:Project,Values={PROJECT}", f"Name=tag:Owner,Values={OWNER}"]
ALLOWED = {
    ("sts", "get-caller-identity"), ("ec2", "describe-instances"),
    ("ec2", "describe-volumes"), ("ec2", "describe-security-groups"),
    ("ec2", "describe-addresses"), ("ec2", "describe-snapshots"),
    ("cloudwatch", "list-dashboards"), ("s3api", "list-buckets"),
}
NOT_FOUND = {"instances":"InvalidInstanceID.NotFound", "volumes":"InvalidVolume.NotFound", "security_groups":"InvalidGroup.NotFound"}

def call(*args):
    if tuple(args[:2]) not in ALLOWED:
        raise ValueError("Lệnh không nằm trong danh sách chỉ đọc")
    env = {**os.environ, "AWS_PAGER": "", "AWS_CLI_AUTO_PROMPT": "off"}
    try:
        p = subprocess.run(["aws", *args, "--region", REGION, "--output", "json", "--no-cli-pager"], capture_output=True, text=True, timeout=90, env=env)
        if p.returncode:
            # Chỉ lưu mã lỗi, không lưu ARN, credential hoặc stderr chứa thông tin cá nhân.
            match = re.search(r"\(([^()]+)\) when calling", p.stderr)
            return {"ok":False,"code":match.group(1) if match else "CLIError", "returncode":p.returncode}
        d = json.loads(p.stdout)
        if not isinstance(d, dict): raise ValueError("JSON không phải object")
        return {"ok":True,"data":d}
    except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
        return {"ok":False,"code":type(exc).__name__}

def tags(item):
    return {x["Key"]:x["Value"] for x in item.get("Tags",[]) if "Key" in x and "Value" in x}

def ownership(item):
    t=tags(item)
    if t.get("Project")==PROJECT and t.get("Owner")==OWNER: return "owned"
    return "unconfirmed"

def summarize(kind, item):
    own = ownership(item)
    if kind=="instances":
        return {"id":item.get("InstanceId"),"state":item.get("State",{}).get("Name"),"type":item.get("InstanceType"),"ownership":own,"tags":tags(item),
            "volumes":[{"id":b.get("Ebs",{}).get("VolumeId"),"delete_on_termination":b.get("Ebs",{}).get("DeleteOnTermination")} for b in item.get("BlockDeviceMappings",[]) if b.get("Ebs")],
            "security_groups":[g.get("GroupId") for g in item.get("SecurityGroups",[])]}
    if kind=="volumes":
        return {"id":item.get("VolumeId"),"state":item.get("State"),"size_gib":item.get("Size"),"ownership":own,"tags":tags(item),"attached_to":[a.get("InstanceId") for a in item.get("Attachments",[])]}
    if kind=="security_groups":
        return {"id":item.get("GroupId"),"name":item.get("GroupName"),"ownership":own,"tags":tags(item),"inbound_rule_count":len(item.get("IpPermissions",[]))}
    if kind=="addresses":
        return {"id":item.get("AllocationId"),"ownership":own,"tags":tags(item),"attached_to":item.get("InstanceId")}
    if kind=="snapshots":
        return {"id":item.get("SnapshotId"),"state":item.get("State"),"ownership":own,"tags":tags(item)}
    raise ValueError(kind)

CONFIG = {
    "instances":("describe-instances","--instance-ids","Reservations"),
    "volumes":("describe-volumes","--volume-ids","Volumes"),
    "security_groups":("describe-security-groups","--group-ids","SecurityGroups"),
    "addresses":("describe-addresses","","Addresses"),
    "snapshots":("describe-snapshots","","Snapshots"),
}

def items(kind, d):
    value = d.get(CONFIG[kind][2])
    if not isinstance(value,list): raise ValueError("Thiếu mảng kết quả")
    if kind=="instances": return [i for r in value for i in r["Instances"]]
    return value

def one(kind, rid):
    cmd, arg, _ = CONFIG[kind]
    r=call("ec2",cmd,arg,rid)
    if not r["ok"]:
        return {"id":rid,"state":"not-found" if r.get("code")==NOT_FOUND[kind] else "unknown","api":r.get("code")}
    try:
        vals=[summarize(kind,i) for i in items(kind,r["data"])]
        hits=[i for i in vals if i["id"]==rid]
        if len(hits)!=1:
            return {"id":rid,"state":"unknown","api":"UnexpectedEmptyOrMismatch"}
        return {**hits[0],"api":"OK"}
    except (KeyError, TypeError, ValueError):
        return {"id":rid,"state":"unknown","api":"InvalidResponse"}

def tagged(kind):
    extra = ["--owner-ids","self"] if kind=="snapshots" else []
    r=call("ec2",CONFIG[kind][0],*extra,"--filters",*FILTERS)
    if not r["ok"]: return r
    try: return {"ok":True,"items":[summarize(kind,i) for i in items(kind,r["data"])]}
    except (KeyError, TypeError, ValueError): return {"ok":False,"code":"InvalidResponse"}

def overview(service,cmd,key,field):
    r=call(service,cmd)
    if not r["ok"]: return r
    vals=r["data"].get(key)
    if not isinstance(vals,list): return {"ok":False,"code":"InvalidResponse"}
    # Chỉ tên; không xác nhận quyền sở hữu từ tên.
    return {"ok":True,"names":[v.get(field) for v in vals if isinstance(v,dict)],"ownership":"manual-review"}

def audit(phase):
    report={"time_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"phase":phase,"expected_account":ACCOUNT,"region":REGION,"scope":{"project":PROJECT,"owner":OWNER},"read_only":True}
    ident=call("sts","get-caller-identity")
    report["account"]=ident.get("data",{}).get("Account") if ident["ok"] else None
    if report["account"]!=ACCOUNT:
        report.update(status="BLOCKED_IDENTITY",identity_error=ident.get("code","ACCOUNT_MISMATCH"))
        return report
    names={"instances":list(INSTANCES.values()),"volumes":VOLUMES,"security_groups":[GROUP]}
    report["known"]={k:[one(k,rid) for rid in ids] for k,ids in names.items()}
    report["tagged"]={k:tagged(k) for k in CONFIG}
    report["manual_review"]={"s3":overview("s3api","list-buckets","Buckets","Name"),"cloudwatch_dashboards":overview("cloudwatch","list-dashboards","DashboardEntries","DashboardName")}
    known=report["known"]
    unknown=any(x.get("state")=="unknown" for xs in known.values() for x in xs)
    unowned=any(x.get("ownership")!="owned" and x.get("state") not in ("not-found","terminated","unknown") for xs in known.values() for x in xs)
    errors=any(not r["ok"] for r in report["tagged"].values())
    extra=[]
    for k,r in report["tagged"].items():
        if not r["ok"]: continue
        extra.extend(x for x in r["items"] if x["id"] not in names.get(k,[]) and x.get("state")!="terminated")
    report["extra_tagged"]=extra
    pending=any(x.get("state") not in ("terminated","not-found") for x in known["instances"]) or any(x.get("state")!="not-found" for k in ("volumes","security_groups") for x in known[k]) or bool(extra)
    manual_denied=any(not x["ok"] for x in report["manual_review"].values())
    if unknown or unowned or errors: status="BLOCKED_REVIEW"
    elif phase=="before": status="INVENTORY_OK_REVIEW_BEFORE_ACTION"
    elif pending: status="PENDING_RESOURCES"
    else: status="KNOWN_EC2_SCOPE_CLEAR_MANUAL_REVIEW_PENDING"
    report.update(status=status,manual_list_denied=manual_denied)
    return report

def summary(r):
    lines=[f"UTC: {r['time_utc']}",f"Account: {r['account']} / {r['expected_account']} | Region: {r['region']}",f"Phase: {r['phase']} | {r['status']}", "READ ONLY — no resource modified"]
    for k,vals in r.get("known",{}).items():
        for v in vals: lines.append(f"{k}: {v['id']} | {v.get('state',v.get('name','present'))} | {v.get('ownership','-')} | {v.get('api','-')}")
    for k,v in r.get("tagged",{}).items(): lines.append(f"Tagged {k}: {len(v['items']) if v['ok'] else 'UNKNOWN ('+v.get('code','error')+')'}")
    for k,v in r.get("manual_review",{}).items(): lines.append(f"Manual {k}: {', '.join(str(x) for x in v['names']) or '(none returned)' if v['ok'] else 'UNKNOWN ('+v.get('code','error')+')'}")
    lines.append("Không coi AccessDenied/empty unexpected là đã xóa. S3/dashboard/untagged/shared resources cần kiểm tra thủ công.")
    return "\n".join(lines)+"\n"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--phase",choices=["before","after"],required=True)
    p.add_argument("--out",type=pathlib.Path,default=pathlib.Path("evidence/week-04/aws-audit"))
    args=p.parse_args()
    r=audit(args.phase); s=summary(r); args.out.mkdir(parents=True,exist_ok=True)
    # Tên theo timestamp để không ghi đè dấu vết cũ.
    stamp=dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    stem=args.out/f"{args.phase}-{stamp}"
    stem.with_suffix(".json").write_text(json.dumps(r,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    stem.with_suffix(".txt").write_text(s,encoding="utf-8")
    print(s,end=""); print("Saved:",stem.with_suffix(".json"))
    return 2 if r["status"].startswith("BLOCKED") else (3 if r["status"]=="PENDING_RESOURCES" else 0)

if __name__=="__main__": sys.exit(main())
