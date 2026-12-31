#!/usr/bin/env python3
"""Use verified historical runner with recovery IDs in memory, never old evidence paths.
Only run if explicitly required after a new deployment, not for routine week 4 submission.
"""
import argparse, datetime as dt, fcntl, hashlib, importlib.util, pathlib, sys
import recovery as r

SOURCES={
 "rebenchmark.py":"97d3bd7425e93550fabfda43dbcb38b525779ca6e18feb28e6d2b2196243f685",
 "vendor/ssm-command.txt":"bd10f581a8b5552e52856cd2532ed0c5c2b72d1cf76976a856469dc7aa54053b",
 "vendor/export-cloudwatch.py":"63c7dc04e6d9235df519b51914d60c00ebaa5c25b4662d1e6020c4dbc36cf81f",
}
def check_sources(root):
    for rel,h in SOURCES.items():
        p=root/rel
        r.require(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==h,f"Historical source hash mismatch: {rel}")
def load_runner(root):
    check_sources(root)
    spec=importlib.util.spec_from_file_location("recovery_historical_runner",root/"rebenchmark.py")
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod
def configure_runner(m,c,s):
    rid=s["run_id"]
    r.require(set(s["instances"])==set(r.CASES),"All four recovery IDs required")
    r.validate_state(s,c,rid)
    m.CASES={case:(s["instances"][case],typ,mode) for case,(_,typ,mode) in r.CASES.items()}
    m.IDS=[x[0] for x in m.CASES.values()]
    m.MIN_DATE=dt.datetime.fromisoformat(s["created_utc"].replace("Z","+00:00"))
    m.owned=lambda obj:r.owns(obj,{"RecoveryRun":rid})
    old_preflight=m.preflight
    def scoped_preflight():
        r.verify(c,s,"stopped")
        return old_preflight()
    m.preflight=scoped_preflight
    aws_orig=m.aws
    def scoped_aws(*args):
        cmd=tuple(args[:2])
        if cmd in {("ec2","start-instances"),("ec2","stop-instances"),("ssm","send-command"),("ssm","cancel-command")}:
            r.account()
            idx=args.index("--instance-ids")
            target=args[idx+1]
            # Old runner mutates exactly one instance per operation.
            r.require(target in m.IDS and target not in r.OLD_IDS,"Blocked non-recovery target")
            case=next(k for k,v in m.CASES.items() if v[0]==target)
            obj=r.one("instance",target)
            r.require(obj is not None and r.owns(obj,{"RecoveryRun":rid,"RecoveryCase":case}) and r.tags(obj).get("Name")==f"recovery-{rid}-{case}","Ownership mismatch before mutation")
            if cmd==("ssm","send-command"):
                args=list(args);j=args.index("--comment")+1
                args[j]=f"Recovery {rid} "+args[j].removeprefix("Week3 ")
        return aws_orig(*args)
    m.aws=scoped_aws
    return m

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["check","status","run","collect","register-manual"])
    p.add_argument("--config",type=pathlib.Path,default=r.BASE/"config.json")
    p.add_argument("--run-id",required=True)
    p.add_argument("--round",type=int,choices=[1,2])
    p.add_argument("--case",choices=r.CASES);p.add_argument("--command-id")
    p.add_argument("--execute",action="store_true");p.add_argument("--confirm")
    a=p.parse_args()
    try:
        c=r.validate_config(r.read(a.config));s=r.load_state(c,a.run_id)
        r.require(s["phase"]=="ready_stopped","Deployment has not been verified ready/stopped")
        r.require(a.action in ("check","status") or a.round,"Round required")
        if a.action=="run": r.require(a.execute and a.confirm==a.run_id,"Benchmark requires --execute --confirm RUN_ID")
        root=r.run_dir(a.run_id)/"benchmark"
        r.require(root.resolve().is_relative_to(r.BASE.resolve()),"Invalid evidence root")
        with (r.run_dir(a.run_id)/"benchmark.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            r.verify(c,s,"stopped")
            mod=configure_runner(load_runner(r.REPO/"week-03/rebenchmark"),c,s)
            argv=[str(__file__),a.action,"--root",str(root)]
            if a.round: argv+=["--round",str(a.round)]
            if a.case: argv+=["--case",a.case]
            if a.command_id: argv+=["--command-id",a.command_id]
            if a.execute and a.action=="run": argv+=["--execute"]
            old=sys.argv;sys.argv=argv
            try: return mod.main()
            finally: sys.argv=old
    except (Exception,KeyboardInterrupt) as e:
        print("BLOCKED:",e,file=sys.stderr)
        print("Inspect recovery EC2 Console. If running, stop only verified recovery IDs.",file=sys.stderr)
        return 2
if __name__=="__main__": sys.exit(main())
