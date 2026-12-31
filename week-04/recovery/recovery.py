#!/usr/bin/env python3
"""Recovery of the four EC2 benchmark cases; export/plan/dry-run are non-mutating.
Deploy, stop and cleanup require explicit flags. Standard library + AWS CLI v2.
"""
import argparse, datetime as dt, hashlib, json, os, pathlib, re, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASE = REPO / "evidence/week-04/recovery"
ACCOUNT = "590184001495"
REGION, AZ = "us-east-1", "us-east-1a"
PROJECT, OWNER = "EC2-Benchmarking", "24110337"
PROFILE = "LabInstanceProfile"
CASES = {
    "t3-standard": ("i-0c8e45e0a399bd9d7", "t3.medium", "standard"),
    "t3-unlimited": ("i-00a914733efd4537f", "t3.medium", "unlimited"),
    "m5-large": ("i-00ec27e9ec66ca32b", "m5.large", None),
    "c5-large": ("i-0d2152d74892424b9", "c5.large", None),
}
OLD_IDS = {v[0] for v in CASES.values()}
OLD_VOLS = {"vol-051d48260f81f0b6d","vol-02d43e2dbc9e976ae","vol-0d94fc98d1dfa0fba","vol-0d89b4a1fc130fab9"}
OLD_SG = "sg-0e8e38b03fc418749"
OLD_AMI = "ami-0a084a1652a5603a3"
BASE_TAGS = {"Project":PROJECT, "Owner":OWNER}
RUN_PATTERN = r"r-\d{8}T\d{6}Z-[a-f0-9]{8}"
READ = {("sts","get-caller-identity"),("ec2","describe-instances"),("ec2","describe-instance-credit-specifications"),
        ("ec2","describe-volumes"),("ec2","describe-security-groups"),("ec2","describe-subnets"),
        ("ec2","describe-images"),("ec2","describe-instance-status"),("ssm","describe-instance-information")}
MUTATE = {("ec2","create-security-group"),("ec2","run-instances"),("ec2","stop-instances"),
          ("ec2","terminate-instances"),("ec2","delete-volume"),("ec2","delete-security-group")}
class AwsError(RuntimeError):
    def __init__(self, code): self.code=code; super().__init__(code)

def require(cond,msg):
    if not cond: raise ValueError(msg)
def now(): return dt.datetime.now(dt.timezone.utc)
def timestamp(): return now().isoformat(timespec="seconds").replace("+00:00","Z")
def tags(v): return {x["Key"]:x["Value"] for x in v.get("Tags",[])}
def owns(v, extra=None): return all(tags(v).get(k)==val for k,val in {**BASE_TAGS,**(extra or {})}.items())
def aws(*args, mutate=False):
    pair=tuple(args[:2])
    require(pair in READ or (pair in MUTATE and (mutate or "--dry-run" in args)), "AWS action not allowed")
    env={**os.environ,"AWS_PAGER":"","AWS_CLI_AUTO_PROMPT":"off","AWS_RETRY_MODE":"standard","AWS_MAX_ATTEMPTS":"2"}
    try:
        p=subprocess.run(["aws",*args,"--region",REGION,"--output","json","--no-cli-pager"],capture_output=True,text=True,env=env,timeout=90)
    except (OSError,subprocess.TimeoutExpired) as e: raise AwsError(type(e).__name__) from e
    if p.returncode:
        m=re.search(r"\(([^()]+)\) when calling",p.stderr)
        # Avoid leaking session ARN / credentials in output saved to public repo.
        raise AwsError(m.group(1) if m else "CLIError")
    return json.loads(p.stdout or "{}")
def account():
    a=aws("sts","get-caller-identity").get("Account")
    require(a==ACCOUNT,f"BLOCKED_IDENTITY: expected {ACCOUNT}, got {a}. No mutation.")
    return a
def write(path,obj,new=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    if new:
        with path.open("x",encoding="utf-8") as f: json.dump(obj,f,indent=2,ensure_ascii=False); f.write("\n")
    else:
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf-8");tmp.replace(path)
def read(path): return json.loads(path.read_text(encoding="utf-8"))
def digest(obj): return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def imap(d): return {x["InstanceId"]:x for r in d["Reservations"] for x in r["Instances"]}
def instances(*ids): return imap(aws("ec2","describe-instances","--instance-ids",*ids))
def state_name(i): return i["State"]["Name"]
def ebs_roots(i):
    b=[x for x in i["BlockDeviceMappings"] if "Ebs" in x]
    require(len(b)==1 and b[0]["DeviceName"]==i["RootDeviceName"],"Expected exactly one EBS root")
    return b[0]
def one(kind,rid):
    cmd,arg,key,idkey,nf = {
        "instance":("describe-instances","--instance-ids","Reservations","InstanceId","InvalidInstanceID.NotFound"),
        "volume":("describe-volumes","--volume-ids","Volumes","VolumeId","InvalidVolume.NotFound"),
        "sg":("describe-security-groups","--group-ids","SecurityGroups","GroupId","InvalidGroup.NotFound"),
    }[kind]
    try:
        raw=aws("ec2",cmd,arg,rid)
    except AwsError as e:
        if e.code==nf: return None
        raise
    objs=list(imap(raw).values()) if kind=="instance" else raw[key]
    require(len(objs)==1 and objs[0][idkey]==rid,f"Unexpected empty/mismatched result {kind} {rid}; not proof of deletion")
    return objs[0]
def modes(t3ids):
    return {x["InstanceId"]:x["CpuCredits"] for x in aws("ec2","describe-instance-credit-specifications","--instance-ids",*t3ids)["InstanceCreditSpecifications"]}
def valid_id(v,prefix): return isinstance(v,str) and re.fullmatch(prefix+r"-[0-9a-f]{8,17}",v) is not None
def run_id_ok(rid): require(isinstance(rid,str) and re.fullmatch(RUN_PATTERN,rid),"Invalid run-id")
def run_dir(runid): run_id_ok(runid); return BASE/"runs"/runid

def security_ok(s):
    # Original group had no ingress and unrestricted IPv4 egress. Reject unexpected config.
    if s.get("IpPermissions") != []: return False
    out=s.get("IpPermissionsEgress",[])
    return len(out)==1 and out[0].get("IpProtocol")=="-1" and [x.get("CidrIp") for x in out[0].get("IpRanges",[])]==["0.0.0.0/0"] and not any(out[0].get(k) for k in ("Ipv6Ranges","PrefixListIds","UserIdGroupPairs"))
def verify_instance(i,case,mode_map,cfg=None,runid=None,sg=None):
    _,typ,mode=CASES[case]; t=tags(i); extra={"RecoveryRun":runid,"RecoveryCase":case} if runid else {}
    require(owns(i,extra),f"{case}: ownership mismatch")
    require(i.get("InstanceType")==typ and i.get("Architecture")=="x86_64" and i.get("InstanceLifecycle") is None,f"{case}: type/arch/market")
    cpu=i.get("CpuOptions",{})
    require(cpu.get("CoreCount",0)*cpu.get("ThreadsPerCore",0)==2,f"{case}: vCPU mismatch")
    require(i.get("MetadataOptions",{}).get("HttpTokens")=="required" and i.get("MetadataOptions",{}).get("HttpEndpoint")=="enabled",f"{case}: IMDSv2")
    require(i.get("IamInstanceProfile",{}).get("Arn","").split("/")[-1]==PROFILE,f"{case}: IAM profile mismatch")
    require(i.get("Monitoring",{}).get("State")=="disabled",f"{case}: basic monitoring required")
    require(i.get("Placement",{}).get("AvailabilityZone")==AZ and i.get("Placement",{}).get("Tenancy","default")=="default",f"{case}: AZ/tenancy")
    require(mode is None or mode_map.get(i["InstanceId"])==mode,f"{case}: CPU credit mode mismatch")
    require(i.get("ImageId")==OLD_AMI,f"{case}: original AMI mismatch")
    require([g["GroupId"] for g in i.get("SecurityGroups",[])]==[sg or OLD_SG],f"{case}: SG mismatch")
    if cfg:
        require(i["SubnetId"]==cfg["subnet_id"] and i["VpcId"]==cfg["vpc_id"],f"{case}: subnet/VPC mismatch")
        require(i["MetadataOptions"].get("HttpPutResponseHopLimit")==cfg["cases"][case]["hop_limit"],f"{case}: IMDS hop limit mismatch")
    if runid:
        require(t.get("Name")==f"recovery-{runid}-{case}","Unexpected recovery instance name")
        require(ebs_roots(i)["Ebs"].get("DeleteOnTermination") is True,"Recovery root must delete on termination")

def verify_volume(v,case,runid=None):
    require(owns(v,{"RecoveryRun":runid,"RecoveryCase":case} if runid else {}),f"{case}: EBS ownership mismatch")
    require(v.get("VolumeType")=="gp3" and v.get("Size")==12 and v.get("Encrypted") is False and v.get("AvailabilityZone")==AZ,f"{case}: EBS layer mismatch")
    require(type(v.get("Iops")) is int and type(v.get("Throughput")) is int,"Missing actual gp3 parameters")

def validate_config(c):
    require(c.get("schema")==1 and c.get("source")=="AWS_DESCRIBE_ORIGINAL_STOPPED" and c.get("account")==ACCOUNT and c.get("region")==REGION and c.get("az")==AZ,"Invalid/not actual exported config")
    require(c.get("source_ami")==OLD_AMI and c.get("profile")==PROFILE and c.get("original_sg")==OLD_SG,"Invalid AMI/profile/SG")
    require(c.get("tags")==BASE_TAGS and valid_id(c.get("subnet_id"),"subnet") and valid_id(c.get("vpc_id"),"vpc"),"Invalid VPC/subnet/tag")
    require(c.get("sg_egress")=="all-ipv4" and c.get("sg_ingress_count")==0,"Unexpected SG configuration")
    require(type(c.get("associate_public_ipv4")) is bool and type(c.get("subnet_auto_public_ipv4")) is bool,"Public IPv4 choice must be explicit")
    require(set(c.get("cases",{}))==set(CASES),"Expected exactly four cases")
    volumes=set()
    for case,(old,typ,mode) in CASES.items():
        v=c["cases"][case]; require(v["old_instance_id"]==old and v["type"]==typ and v["credit_mode"]==mode and v["vcpu"]==2,"Invalid case")
        require(v["source_volume_id"] in OLD_VOLS,"Unknown source volume")
        volumes.add(v["source_volume_id"])
        require(v["volume_gib"]==12 and v["volume_type"]=="gp3" and v["encrypted"] is False,"Invalid volume")
        require(v["root_device"] in ("/dev/sda1","/dev/xvda"),"Unexpected root device")
        require(type(v["iops"]) is int and 3000<=v["iops"]<=16000 and type(v["throughput"]) is int and 125<=v["throughput"]<=1000,"Invalid gp3")
        require(type(v["hop_limit"]) is int and 1<=v["hop_limit"]<=64,"Invalid metadata hop limit")
    require(volumes==OLD_VOLS,"Original volumes not unique and complete")
    dt.datetime.fromisoformat(c["exported_utc"].replace("Z","+00:00"))
    return c

def export_config(public):
    account()
    seen=instances(*sorted(OLD_IDS))
    require(set(seen)==OLD_IDS,"Missing original instances")
    mode_map=modes([CASES[x][0] for x in CASES if x.startswith("t3-")])
    sg=one("sg",OLD_SG);require(sg is not None and owns(sg) and security_ok(sg),"Original SG mismatch")
    subnet_ids={i["SubnetId"] for i in seen.values()};vpc_ids={i["VpcId"] for i in seen.values()}
    require(len(subnet_ids)==len(vpc_ids)==1,"Original network differs between cases")
    subnet_id=next(iter(subnet_ids));vpc_id=next(iter(vpc_ids))
    sub=aws("ec2","describe-subnets","--subnet-ids",subnet_id)["Subnets"]
    require(len(sub)==1 and sub[0]["SubnetId"]==subnet_id and sub[0]["VpcId"]==vpc_id and sub[0]["AvailabilityZone"]==AZ and sg["VpcId"]==vpc_id,"Network mismatch")
    c={"schema":1,"source":"AWS_DESCRIBE_ORIGINAL_STOPPED","exported_utc":timestamp(),"account":ACCOUNT,"region":REGION,"az":AZ,
        "source_ami":OLD_AMI,"profile":PROFILE,"subnet_id":subnet_id,"vpc_id":vpc_id,
        "original_sg":OLD_SG,"sg_ingress_count":0,"sg_egress":"all-ipv4","tags":BASE_TAGS,
        "subnet_auto_public_ipv4":sub[0]["MapPublicIpOnLaunch"],"associate_public_ipv4":public,
        "public_ipv4_note":"Explicit replay choice; stopped instances have released dynamic public IP. Original running screenshots show public DNS. Not a live inspection of stopped association.",
        "cases":{}}
    for case,(iid,typ,mode) in CASES.items():
        i=seen[iid];require(state_name(i)=="stopped",f"{case}: stop original before export")
        verify_instance(i,case,mode_map)
        b=ebs_roots(i);vid=b["Ebs"]["VolumeId"];v=one("volume",vid)
        require(v is not None and vid in OLD_VOLS,"Missing original root volume")
        verify_volume(v,case)
        require([a["InstanceId"] for a in v.get("Attachments",[])]==[iid],"Original volume attachment mismatch")
        c["cases"][case]={"old_instance_id":iid,"type":typ,"credit_mode":mode,"vcpu":2,"source_volume_id":vid,
            "volume_gib":v["Size"],"volume_type":v["VolumeType"],"encrypted":v["Encrypted"],"iops":v["Iops"],"throughput":v["Throughput"],
            "root_device":b["DeviceName"],"source_delete_on_termination":b["Ebs"].get("DeleteOnTermination"),
            "hop_limit":i["MetadataOptions"]["HttpPutResponseHopLimit"]}
    return validate_config(c)

def environment_plan(c):
    account();validate_config(c)
    sub=aws("ec2","describe-subnets","--subnet-ids",c["subnet_id"])["Subnets"]
    require(len(sub)==1 and sub[0]["VpcId"]==c["vpc_id"] and sub[0]["AvailabilityZone"]==AZ and sub[0]["State"]=="available","Original subnet unavailable / changed")
    require(sub[0].get("AvailableIpAddressCount",0)>=4,"Fewer than four IPs available")
    images=aws("ec2","describe-images","--image-ids",c["source_ami"])["Images"]
    require(len(images)==1 and images[0]["ImageId"]==c["source_ami"] and images[0]["State"]=="available" and images[0]["Architecture"]=="x86_64" and images[0]["RootDeviceType"]=="ebs","Original AMI unavailable; no silent substitution")
    require(all(x["root_device"]==images[0]["RootDeviceName"] for x in c["cases"].values()),"AMI root mismatch")
    all_i=imap(aws("ec2","describe-instances"))
    all_v=aws("ec2","describe-volumes")["Volumes"]
    all_g=aws("ec2","describe-security-groups")["SecurityGroups"]
    existing_i=[i["InstanceId"] for i in all_i.values() if state_name(i)!="terminated" and (owns(i) or i["InstanceId"] in OLD_IDS)]
    existing_v=[v["VolumeId"] for v in all_v if owns(v) or v["VolumeId"] in OLD_VOLS]
    existing_g=[g["GroupId"] for g in all_g if owns(g) or g["GroupId"]==OLD_SG]
    other_active=[i["InstanceId"] for i in all_i.values() if state_name(i) in ("pending","running","stopping","shutting-down") and i["InstanceId"] not in existing_i]
    total=sum(v["Size"] for v in all_v)
    can=not (existing_i or existing_v or existing_g or other_active) and total+48<=100
    return {"time_utc":timestamp(),"account":ACCOUNT,"region":REGION,"config_sha256":digest(c),"instance_count":4,"planned_vcpu":8,"planned_ebs_gib":48,
            "existing_project_instances":existing_i,"existing_project_volumes":existing_v,"existing_project_groups":existing_g,"other_active":other_active,
            "region_ebs_gib":total,"associate_public_ipv4":c["associate_public_ipv4"],"launchable_now":can,
            "status":"PLAN_READY" if can else "PLAN_BLOCKED_EXISTING_RESOURCES_OR_QUOTA"}

def tag_specs(kind,runid,case=None):
    t={**BASE_TAGS,"RecoveryRun":runid,"Name":f"recovery-{runid}"+(f"-{case}" if case else "")}
    if case: t["RecoveryCase"]=case
    return {"ResourceType":kind,"Tags":[{"Key":k,"Value":v} for k,v in t.items()]}
def group_args(c,runid):
    return ["ec2","create-security-group","--group-name",f"recovery-{runid}","--description","EC2 benchmark recovery; no ingress","--vpc-id",c["vpc_id"],"--tag-specifications",json.dumps([tag_specs("security-group",runid)])]
def launch_request(c,case,sg,runid):
    v=c["cases"][case]
    req={"ImageId":c["source_ami"],"InstanceType":v["type"],"MinCount":1,"MaxCount":1,"ClientToken":f"{runid}-{case}",
        "IamInstanceProfile":{"Name":PROFILE},"Monitoring":{"Enabled":False},"MetadataOptions":{"HttpTokens":"required","HttpEndpoint":"enabled","HttpPutResponseHopLimit":v["hop_limit"]},
        "NetworkInterfaces":[{"DeviceIndex":0,"SubnetId":c["subnet_id"],"Groups":[sg],"AssociatePublicIpAddress":c["associate_public_ipv4"],"DeleteOnTermination":True}],
        "BlockDeviceMappings":[{"DeviceName":v["root_device"],"Ebs":{"VolumeType":"gp3","VolumeSize":12,"Iops":v["iops"],"Throughput":v["throughput"],"Encrypted":False,"DeleteOnTermination":True}}],
        "TagSpecifications":[tag_specs("instance",runid,case),tag_specs("volume",runid,case)],
        "InstanceInitiatedShutdownBehavior":"stop"}
    if v["credit_mode"]: req["CreditSpecification"]={"CpuCredits":v["credit_mode"]}
    return req
def launch_args(c,case,sg,runid): return ["ec2","run-instances","--cli-input-json",json.dumps(launch_request(c,case,sg,runid))]
def dry_run(args):
    try: aws(*args,"--dry-run")
    except AwsError as e:
        if e.code=="DryRunOperation": return "PERMISSION_DRYRUN_OK"
        raise
    raise ValueError("Unexpected dry-run success; cannot verify response")
def permission_check(c):
    account(); validate_config(c)
    sg=one("sg",OLD_SG); require(sg and owns(sg) and security_ok(sg),"Original SG unavailable; run permission check BEFORE deletion")
    rid="r-20000101T000000Z-00000000"
    out={"time_utc":timestamp(),"scope":"permission checks using original SG (no mutations)","results":{}}
    requests=[("create-security-group",group_args(c,rid))]+[(case,launch_args(c,case,OLD_SG,rid)) for case in CASES]
    for name,args in requests:
        try: out["results"][name]=dry_run(args)
        except (AwsError,ValueError) as e: out["results"][name]="BLOCKED: "+str(e)
    out["status"]="PERMISSIONS_DRYRUN_OK" if all(v=="PERMISSION_DRYRUN_OK" for v in out["results"].values()) else "PERMISSIONS_BLOCKED"
    return out

def new_state(c,rid):
    return {"schema":1,"account":ACCOUNT,"region":REGION,"run_id":rid,"config_sha256":digest(c),"created_utc":timestamp(),"sg_id":None,
            "instances":{},"volumes":{},"phase":"creating","pending_create":None}
def validate_state(s,c,rid):
    require(s.get("pending_create") in (None,"sg",*CASES),"Invalid pending phase")
    require(s.get("schema")==1 and s.get("account")==ACCOUNT and s.get("region")==REGION and s.get("run_id")==rid and s.get("config_sha256")==digest(c),"State/config identity mismatch")
    require(set(s["instances"])<=set(CASES) and set(s["volumes"])<=set(CASES),"Unknown case in manifest")
    require(all(valid_id(x,"i") and x not in OLD_IDS for x in s["instances"].values()),"Old or invalid instance in recovery manifest")
    require(len(set(s["instances"].values()))==len(s["instances"]),"Duplicate instance ID")
    require(all(valid_id(x,"vol") and x not in OLD_VOLS for x in s["volumes"].values()),"Old or invalid volume in recovery manifest")
    require(len(set(s["volumes"].values()))==len(s["volumes"]),"Duplicate volume ID")
    require(s["sg_id"] is None or (valid_id(s["sg_id"],"sg") and s["sg_id"]!=OLD_SG),"Original or invalid SG in recovery manifest")
    return s
def load_state(c,rid): return validate_state(read(run_dir(rid)/"state.json"),c,rid)
def save_state(s): write(run_dir(s["run_id"])/"state.json",s)

def discover(c,s):
    """Reconcile live tagged resources + all recorded IDs. Missing tag / denied is NOT clear."""
    account();rid=s["run_id"];validate_state(s,c,rid)
    fs=[f"Name=tag:{k},Values={v}" for k,v in {**BASE_TAGS,"RecoveryRun":rid}.items()]
    ti=imap(aws("ec2","describe-instances","--filters",*fs))
    tv={v["VolumeId"]:v for v in aws("ec2","describe-volumes","--filters",*fs)["Volumes"]}
    tg={g["GroupId"]:g for g in aws("ec2","describe-security-groups","--filters",*fs)["SecurityGroups"]}
    for rid2,kind,m in [(x,"instance",ti) for x in s["instances"].values()]+[(x,"volume",tv) for x in s["volumes"].values()]+([(s["sg_id"],"sg",tg)] if s["sg_id"] else []):
        if rid2 not in m:
            found=one(kind,rid2)
            if found is not None: m[rid2]=found
    im,vm={},{}
    for iid,i in ti.items():
        case=tags(i).get("RecoveryCase")
        require(iid not in OLD_IDS and case in CASES and owns(i,{"RecoveryRun":rid,"RecoveryCase":case}) and tags(i).get("Name")==f"recovery-{rid}-{case}","Unexpected recovery instance; no mutation")
        require(i.get("VpcId")==c["vpc_id"] and i.get("SubnetId")==c["subnet_id"] and i.get("InstanceType")==CASES[case][1],"Recovery instance network/type mismatch")
        require(case not in im and s["instances"].get(case,iid)==iid,"Duplicate or conflicting recovery instance")
        im[case]=i
        bs=[b for b in i.get("BlockDeviceMappings",[]) if b.get("Ebs",{}).get("VolumeId")]
        require(len(bs)<=1,"Unexpected extra EBS attachment; no mutation")
        if bs:
            vid=bs[0]["Ebs"]["VolumeId"]
            require(vid not in OLD_VOLS and s["volumes"].get(case,vid)==vid,"Unexpected old/mismatched volume")
            s["volumes"][case]=vid
            if vid not in tv:
                found=one("volume",vid)
                if found is not None: tv[vid]=found
                else: require(state_name(i) in ("terminated","shutting-down"),"Root volume missing from live recovery instance")
    for vid,v in tv.items():
        case=tags(v).get("RecoveryCase")
        require(vid not in OLD_VOLS and case in CASES and owns(v,{"RecoveryRun":rid,"RecoveryCase":case}) and tags(v).get("Name")==f"recovery-{rid}-{case}","Unexpected recovery volume")
        verify_volume(v,case,rid)
        require(case not in vm and s["volumes"].get(case,vid)==vid,"Duplicate or conflicting recovery volume")
        require(all(a["InstanceId"]==(im.get(case,{}).get("InstanceId") or s["instances"].get(case)) for a in v.get("Attachments",[])),"Volume attached to unexpected EC2")
        vm[case]=v
    require(len(tg)<=1,"Multiple recovery groups")
    for gid,g in tg.items():
        require(gid!=OLD_SG and owns(g,{"RecoveryRun":rid}) and g["GroupName"]==f"recovery-{rid}" and g["VpcId"]==c["vpc_id"] and (not s["sg_id"] or s["sg_id"]==gid),"Unexpected recovery group")
    # Record discovered IDs for an uncertain create response.
    for case,i in im.items(): s["instances"][case]=i["InstanceId"]
    for case,v in vm.items(): s["volumes"][case]=v["VolumeId"]
    if tg: s["sg_id"]=next(iter(tg))
    # An unacknowledged create is unresolved unless its uniquely tagged resource appears.
    pending=s.get("pending_create")
    if pending=="sg" and tg: s["pending_create"]=None
    elif pending in im: s["pending_create"]=None
    return im,vm,tg

def wait_until(fn,label,seconds=420):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        out=fn()
        if out: return out
        time.sleep(8)
    raise RuntimeError(f"TIMEOUT {label}; check console")
def ready(iid):
    statuses=aws("ec2","describe-instance-status","--include-all-instances","--instance-ids",iid)["InstanceStatuses"]
    if not any(x["InstanceState"]["Name"]=="running" and x["InstanceStatus"]["Status"]=="ok" and x["SystemStatus"]["Status"]=="ok" for x in statuses): return False
    info=aws("ssm","describe-instance-information","--filters",f"Key=InstanceIds,Values={iid}")["InstanceInformationList"]
    return any(x["InstanceId"]==iid and x["PingStatus"]=="Online" for x in info)
def stop_owned(c,s):
    im,_,_=discover(c,s);save_state(s)
    # Stop running machines individually, so a pending/failed one cannot block all others.
    attempts={}
    def stopped():
        im,_,_=discover(c,s)
        for i in im.values():
            iid=i["InstanceId"]
            if state_name(i)=="running" and attempts.get(iid,0)<3:
                attempts[iid]=attempts.get(iid,0)+1
                try:
                    account();aws("ec2","stop-instances","--instance-ids",iid,mutate=True)
                except AwsError as e:
                    print("STOP warning:",iid,e.code,file=sys.stderr)
        return all(state_name(i) in ("stopped","terminated") for i in im.values())
    wait_until(stopped,"recovery EC2 stopped",300)
    require(s.get("pending_create") is None,"Unresolved create response, even if known EC2 stopped; inspect tags/console and retry status")
    print("STOP VERIFIED: recorded/tagged recovery instances stopped or terminated; inspect console.")

def verify(c,s,expected):
    im,vm,tg=discover(c,s);rid=s["run_id"]
    require(set(im)==set(vm)==set(CASES) and len(tg)==1,"Incomplete recovery resources")
    gid=next(iter(tg));require(security_ok(tg[gid]),"Recovery SG rules differ")
    mm=modes([im[case]["InstanceId"] for case in CASES if case.startswith("t3-")])
    for case in CASES:
        i=im[case];v=vm[case]
        verify_instance(i,case,mm,c,rid,gid);verify_volume(v,case,rid)
        require(ebs_roots(i)["Ebs"]["VolumeId"]==v["VolumeId"] and v.get("Iops")==c["cases"][case]["iops"] and v.get("Throughput")==c["cases"][case]["throughput"],"Root mapping / gp3 mismatch")
        require([a["InstanceId"] for a in v.get("Attachments",[])]==[i["InstanceId"]],"Recovery volume not attached to correct instance")
        require(state_name(i)==expected,f"{case}: expected {expected}, got {state_name(i)}")
        if expected=="running": require(bool(i.get("PublicIpAddress"))==c["associate_public_ipv4"],f"{case}: public IPv4 replay mismatch")
    return {"time_utc":timestamp(),"run_id":rid,"account":ACCOUNT,"region":REGION,"sg":gid,"state":expected,
            "instances":[{"case":case,"instance_id":im[case]["InstanceId"],"instance_type":im[case]["InstanceType"],"credit_mode":CASES[case][2],"volume_id":vm[case]["VolumeId"],"public_ipv4_observed":bool(im[case].get("PublicIpAddress"))} for case in CASES]}

DEFINITE_REJECT={"UnauthorizedOperation","AccessDenied","AccessDeniedException","InvalidParameterValue","InvalidParameterCombination","InsufficientInstanceCapacity","InstanceLimitExceeded","VcpuLimitExceeded","InvalidAMIID.NotFound","InvalidGroup.NotFound","InvalidSubnetID.NotFound","TagPolicyViolation"}
def create_request(s,phase,args):
    s["pending_create"]=phase;save_state(s)
    try:
        account()
        return aws(*args,mutate=True)
    except AwsError as e:
        if e.code in DEFINITE_REJECT:
            s["pending_create"]=None
        s["last_create_error"]=e.code;save_state(s)
        raise

def deploy(c,rid,execute,confirm):
    require(execute and confirm=="DEPLOY","Creation requires --execute --confirm DEPLOY")
    p=environment_plan(c);require(p["launchable_now"],"Existing project resources, other active EC2 or 100 GiB guard; no creation")
    sp=run_dir(rid)/"state.json"
    require(not sp.exists(),"Existing run manifest: do not deploy again; inspect/cleanup the same run")
    dry_run(group_args(c,rid))
    s=new_state(c,rid);write(sp,s,new=True)
    complete=False
    try:
        # Each launch assigns both instance and volume tags, unique stable ClientToken.
        g=create_request(s,"sg",group_args(c,rid));s["sg_id"]=g["GroupId"];s["pending_create"]=None;save_state(s)
        sg=one("sg",s["sg_id"]);require(sg and owns(sg,{"RecoveryRun":rid}) and security_ok(sg),"Unexpected created SG")
        for case in CASES:
            dry_run(launch_args(c,case,s["sg_id"],rid))
        for case in CASES:
            result=create_request(s,case,launch_args(c,case,s["sg_id"],rid))
            values=result["Instances"];require(len(values)==1,"Unexpected launch count")
            iid=values[0]["InstanceId"];require(valid_id(iid,"i") and iid not in OLD_IDS,"Invalid/old returned ID")
            s["instances"][case]=iid;s["pending_create"]=None;save_state(s);print(case,iid,flush=True)
        # All four wait in parallel by checking readiness per poll, not four separate waits.
        wait_until(lambda: all(ready(x) for x in s["instances"].values()),"EC2 checks + SSM Online",540)
        # Volume tag/attachment eventual consistency: do not mutate config to force pass.
        report=verify(c,s,"running");save_state(s);write(run_dir(rid)/"running-verification.json",report)
        complete=True
    except BaseException as e:
        s["failure"]=str(e) or type(e).__name__;save_state(s)
        raise
    finally:
        # On failed or partial deployment stop only discovered tagged recovery EC2.
        # If process dies or credentials expire, check Console immediately; no claim of auto cleanup.
        try:
            stop_owned(c,s)
            s["phase"]="stopped_pending_verification" if complete else "partial_stopped"
            save_state(s)
        except Exception:
            s["phase"]="STOP_UNCONFIRMED";save_state(s)
            print("ALERT: STOP UNCONFIRMED. Inspect EC2 console immediately; use recovery stop/cleanup after ownership check.",file=sys.stderr)
            raise
    report=verify(c,s,"stopped");s["phase"]="ready_stopped";save_state(s)
    write(run_dir(rid)/"stopped-verification.json",report)
    print("DEPLOY VERIFIED: 4 new EC2 + SSM readiness; all stopped. No benchmark run.")
    return report

def inventory(c,s):
    im,vm,tg=discover(c,s)
    report={"time_utc":timestamp(),"run_id":s["run_id"],"account":ACCOUNT,"region":REGION,
      "instances":{k:{"id":i["InstanceId"],"state":state_name(i)} for k,i in im.items()},
      "volumes":{k:{"id":v["VolumeId"],"state":v["State"]} for k,v in vm.items()},"groups":list(tg),
      "unresolved_create":s.get("pending_create"),"clear":s.get("pending_create") is None and not vm and not tg and all(state_name(i)=="terminated" for i in im.values())}
    return report

def cleanup(c,s,execute=False,confirm=None,backup=False):
    im,vm,tg=discover(c,s)
    if not execute: return inventory(c,s)
    require(confirm==s["run_id"] and backup,"Require --execute --confirm RUN_ID --backup-confirmed")
    require(s.get("pending_create") is None,"Unresolved create; inspect Console, retry read-only status. Do not assume absent.")
    require(all(state_name(i) in ("stopped","terminated") for i in im.values()),"Stop all recovery EC2 before terminate; no force termination")
    for case,i in im.items():
        if state_name(i)=="stopped":
            b=ebs_roots(i)
            require(case in vm and vm[case]["VolumeId"]==b["Ebs"]["VolumeId"] and b["Ebs"].get("DeleteOnTermination") is True,"Stopped root ownership/deletion mismatch; review manually")
    save_state(s)
    ids=[i["InstanceId"] for i in im.values() if state_name(i)=="stopped"]
    if ids:
        account();aws("ec2","terminate-instances","--instance-ids",*ids,mutate=True)
    def terminated():
        im,_,_=discover(c,s)
        return all(state_name(i)=="terminated" for i in im.values())
    wait_until(terminated,"termination",420)
    def volumes_ready():
        _,vs,_=discover(c,s)
        return all(v["State"]=="available" and not v.get("Attachments") for v in vs.values())
    wait_until(volumes_ready,"root volumes deleted or detached",300)
    _,vm,_=discover(c,s)
    for v in vm.values():
        require(v["State"]=="available" and not v.get("Attachments"),"Volume not detached")
        account();aws("ec2","delete-volume","--volume-id",v["VolumeId"],mutate=True)
    def volumes_gone(): return not discover(c,s)[1]
    wait_until(volumes_gone,"volumes deleted",300)
    _,_,tg=discover(c,s)
    if tg:
        account();aws("ec2","delete-security-group","--group-id",next(iter(tg)),mutate=True)
    wait_until(lambda: not discover(c,s)[2],"SG deleted",180)
    report=inventory(c,s);require(report["clear"],"Recovery cleanup incomplete")
    s["phase"]="cleared";save_state(s);write(run_dir(s["run_id"])/"cleanup-after.json",report)
    print("RECOVERY_SCOPE_CLEAR: only this run. Other services need manual review.")
    return report

def show(o): print(json.dumps(o,indent=2,ensure_ascii=False))
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["export","validate","plan","permissions","deploy","verify","status","stop","cleanup"])
    p.add_argument("--config",type=pathlib.Path,default=BASE/"config.json")
    p.add_argument("--public-ip",choices=["yes","no"])
    p.add_argument("--run-id");p.add_argument("--execute",action="store_true")
    p.add_argument("--confirm");p.add_argument("--backup-confirmed",action="store_true")
    a=p.parse_args(argv)
    try:
        if a.action=="export":
            require(a.public_ip is not None,"Choose --public-ip yes/no explicitly; original running evidence showed public DNS")
            require(not a.config.exists(),"Config already exists. Use new --config path; do not overwrite evidence.")
            c=export_config(a.public_ip=="yes");write(a.config,c,new=True);show(c)
            print("EXPORT PASS (read-only). Saved:",a.config);return 0
        c=validate_config(read(a.config))
        if a.action=="validate": print("CONFIG PASS (offline schema); source config SHA-256:",digest(c));return 0
        if a.action=="plan":
            report=environment_plan(c);show(report)
            print("PLAN ONLY — no resources modified");return 0
        if a.action=="permissions":
            report=permission_check(c);show(report)
            out=BASE/("permissions-"+now().strftime("%Y%m%dT%H%M%S%fZ")+".json");write(out,report,new=True)
            print("PERMISSIONS dry-run only; no resources created. Not an actual launch guarantee.");return 0 if report["status"]=="PERMISSIONS_DRYRUN_OK" else 2
        run_id_ok(a.run_id)
        if a.action=="deploy": show(deploy(c,a.run_id,a.execute,a.confirm));return 0
        s=load_state(c,a.run_id)
        if a.action=="verify":
            report=verify(c,s,"stopped");require(s.get("pending_create") is None,"Unresolved create; do not mark ready")
            s["phase"]="ready_stopped";save_state(s)
            write(run_dir(a.run_id)/("verify-"+now().strftime("%Y%m%dT%H%M%S%fZ")+".json"),report,new=True)
            show(report);print("VERIFY PASS; AWS read-only, local state updated");return 0
        if a.action=="status": show(inventory(c,s));return 0
        if a.action=="stop":
            require(a.execute and a.confirm==a.run_id,"Stop requires --execute --confirm RUN_ID")
            stop_owned(c,s);return 0
        if a.action=="cleanup": show(cleanup(c,s,a.execute,a.confirm,a.backup_confirmed));return 0
    except (Exception,KeyboardInterrupt) as e:
        print("BLOCKED:",str(e) or type(e).__name__,file=sys.stderr)
        print("Do not assume resources are gone. On deploy/stop/cleanup failure inspect the Console and saved run state.",file=sys.stderr)
        return 2
if __name__=="__main__": sys.exit(main())
