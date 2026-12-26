"""Synthetic unit fixtures only: temporary directory, never AWS or evidence."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import rebenchmark as R
import analyze_repeats as A
E=R.exporter

BASE=dt.datetime(2026,12,25,4,0,tzinfo=dt.timezone.utc)

def sample_log(case,round_name,start,eps=600):
    iid,typ,_=R.CASES[case]
    def stamp(s):return E.utc(start+dt.timedelta(seconds=s))
    return f"""REBENCHMARK_ROUND={round_name}
CASE={case}
INSTANCE_ID={iid}
INSTANCE_TYPE={typ}
REGION={R.REGION}
OS=Ubuntu 24.04.5 LTS
ARCH=x86_64
VCPU=2
CPU_MODEL=Synthetic unit test CPU (NOT AWS)
sysbench 1.0.20
stress-ng, version 0.17.06 (test only)
BENCHMARK_START_UTC={stamp(0)}
STRESS_LOW_START_UTC={stamp(0)}
stress-ng: metrc: [10] cpu 30000 300.00 60.00 0.05 100.00 500.00
STRESS_LOW_END_UTC={stamp(300)}
SYSBENCH_START_UTC={stamp(300)}
Number of threads: 2
Prime numbers limit: 20000
    events per second: {eps:.2f}
    total number of events: {int(eps*60)}
         avg: 3.10
         95th percentile: 3.13
SYSBENCH_END_UTC={stamp(360)}
STRESS_HIGH_START_UTC={stamp(360)}
stress-ng: metrc: [11] cpu 600000 600.00 1200.00 0.05 1000.00 500.00
STRESS_HIGH_END_UTC={stamp(960)}
BENCHMARK_END_UTC={stamp(960)}
BENCHMARK_STATUS=success
"""

def fixture(root):
    for n,name in enumerate(A.ROUNDS):
        for i,case in enumerate(R.CASES):
            iid,typ,mode=R.CASES[case]
            start=BASE+dt.timedelta(hours=n,seconds=i*10)
            end=start+dt.timedelta(seconds=960)
            log=sample_log(case,name,start,600+n*10+i)
            cid=str(uuid.uuid5(uuid.NAMESPACE_DNS,f"synthetic-test-{name}-{case}"))
            folder=root/name/"attempts"/case/"TEST-FIXTURE"
            folder.mkdir(parents=True)
            payload=R.build_payload(case,name)
            (folder/"ssm-payload.txt").write_text(payload)
            record={"round":name,"case":case,"instance_id":iid,"type":typ,"credit_mode":mode,
                    "account":R.ACCOUNT,"region":R.REGION,"status":"success","final_state":"stopped",
                    "source_sha256":R.hash_file(R.ORIGINAL),"payload_sha256":hashlib.sha256(payload.encode()).hexdigest(),
                    "command_id":cid,"benchmark_start_utc":E.utc(start),"benchmark_end_utc":E.utc(end),
                    "start_requested_utc":E.utc(start-dt.timedelta(minutes=2)),
                    "ssm_sent_utc":E.utc(start-dt.timedelta(seconds=2)),
                    "ssm_success_observed_utc":E.utc(end+dt.timedelta(seconds=3)),
                    "stop_requested_utc":E.utc(end+dt.timedelta(seconds=4)),
                    "stopped_observed_utc":E.utc(end+dt.timedelta(seconds=25))}
            R.write(folder/"run.json",record)
            inv={"CommandId":cid,"InstanceId":iid,"ResponseCode":0,"Status":"Success",
                 "DocumentName":"AWS-RunShellScript","StandardOutputContent":log,"StandardErrorContent":""}
            R.save_invocation(folder,inv)
            lp=root/name/"logs"/case
            lp.mkdir(parents=True)
            (lp/(cid+".log")).write_text(log)
            R.write(lp/(cid+".ssm.json"),{k:v for k,v in inv.items() if not k.startswith("Standard")})
            out=root/name/"cloudwatch"/case
            out.mkdir(parents=True)
            qs,qe=E.query_window(start,end)
            times=[qs+dt.timedelta(minutes=5*j) for j in range(int((qe-qs).total_seconds()/300))]
            specs=E.metric_list(case)
            raw={"MetricDataResults":[{"Id":f"m{j}","Label":label,"StatusCode":"Complete",
                  "Timestamps":[E.utc(t) for t in times] if required else [],
                  "Values":[20.0 if j==0 else 1.5 for t in times] if required else []}
                  for j,(label,stat,required) in enumerate(specs)]}
            R.write(out/(cid+".raw.json"),raw)
            values,_=E.parse_metrics(specs,raw)
            E.write_metrics_csv(out/(cid+".csv"),argparse.Namespace(case=case,instance_id=iid,region=R.REGION),specs,values,start,end)
            perf=E.read_sysbench(log)
            meta={"case":case,"instance_id":iid,"instance_type":typ,"region":R.REGION,"command_id":cid,
                  "benchmark_start_utc":E.utc(start),"benchmark_end_utc":E.utc(end),
                  "query_start_utc":E.utc(qs),"query_end_utc_exclusive":E.utc(qe),"period_seconds":300,
                  "ssm_status":"Success","required_missing_or_incomplete":[],"sysbench":perf}
            R.write(out/(cid+".metadata.json"),meta)
            row={k:meta[k] for k in ("case","instance_id","instance_type","region","command_id","benchmark_start_utc","benchmark_end_utc")}
            row.update(perf);row["mean_cpu_overlapping_5min_buckets_pct"]=20
            E.update_summary(root/name/"benchmark-summary.csv",row)

class TestSafety(unittest.TestCase):
    def test_account_mismatch(self):
        with patch.object(R,"aws",return_value={"Account":"wrong"}):
            with self.assertRaises(RuntimeError): R.account()

    def test_payload_unchanged(self):
        for case in R.CASES:
            source=R.build_payload(case,"round-01")
            self.assertEqual(source.split("\n",1)[1].replace(f"CASE={case}\n","CASE=t3-standard\n",1),R.ORIGINAL.read_text())
            self.assertIn("--cpu-load",source)
            self.assertIn("--cpu-max-prime=20000",source)

    def test_old_log_rejected(self):
        log=sample_log("t3-standard","round-01",BASE-dt.timedelta(days=10))
        with self.assertRaises(RuntimeError): R.validate_log(log,"t3-standard","round-01")

    def test_invalid_phase_rejected(self):
        log=sample_log("t3-standard","round-01",BASE).replace(E.utc(BASE+dt.timedelta(seconds=300)),E.utc(BASE+dt.timedelta(seconds=280)))
        with self.assertRaises(RuntimeError): R.validate_log(log,"t3-standard","round-01")

    def test_failed_send_still_stops(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            def aws(*a):
                if a[:2]==("ec2","start-instances"):return {}
                if a[:2]==("ssm","send-command"):raise RuntimeError("synthetic denied")
                raise AssertionError(a)
            def stop(iid,rec,path):
                rec["final_state"]="stopped";return True
            R.CANCEL.clear()
            with patch.object(R,"aws",side_effect=aws), patch.object(R,"instance_state",return_value="stopped"), \
                 patch.object(R,"ready",return_value=True),patch.object(R,"instance_map",return_value={R.CASES["t3-standard"][0]:{"InstanceType":"t3.medium","Tags":[{"Key":k,"Value":v} for k,v in R.TAGS.items()]}}), \
                 patch.object(R,"stop_and_confirm",side_effect=stop) as s:
                self.assertFalse(R.run_case(root,"round-01","t3-standard"))
                s.assert_called_once()
            self.assertEqual(R.successes(root,"round-01"),{})

    def test_stop_no_other_instance(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"run.json"; iid=R.CASES["t3-standard"][0]
            with patch.object(R,"instance_state",side_effect=["running","stopped"]),patch.object(R,"aws",return_value={}) as aws:
                self.assertTrue(R.stop_and_confirm(iid,{},p))
                aws.assert_called_once_with("ec2","stop-instances","--instance-ids",iid)

class TestAnalysis(unittest.TestCase):
    def test_missing_round_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError): A.validate(Path(t))

    def test_range_formula(self):
        self.assertAlmostEqual(A.spread(100,120)["range_pct_of_mean"],20/110*100)
        self.assertEqual(A.spread(100,100)["range_pct_of_mean"],0)

    def test_full_eight_fixture_and_optional_missing(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);fixture(root)
            s,p,v,f=A.validate(root)
            self.assertEqual(len(s),8);self.assertEqual(len(v),12)
            self.assertTrue(all(x["charged_credits_observed_sum"] is None for x in s))
            self.assertTrue(all(x["first_observed_credit"] is None for x in s if x["case"] in ("m5-large","c5-large")))
            self.assertEqual(len(set(x["command_id"] for x in s)),8)
            # Fixtures only, all charts generated inside this temporary directory.
            out=root/"test-output";out.mkdir()
            A.figures(out,p,s)
            self.assertEqual(len(list(out.glob("*.png"))),4)
            self.assertTrue(all(x.stat().st_size>1000 for x in out.glob("*.png")))

    def test_duplicate_command_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);fixture(root)
            p1,r1=R.successes(root,"round-01")["t3-standard"]
            p2,r2=R.successes(root,"round-02")["t3-standard"]
            r2["command_id"]=r1["command_id"];R.write(p2,r2)
            with self.assertRaisesRegex(ValueError,"duplicated"): A.validate(root)

    def test_csv_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);fixture(root)
            _,r=R.successes(root,"round-01")["t3-standard"]
            p=root/"round-01/cloudwatch/t3-standard"/(r["command_id"]+".csv")
            p.write_text(p.read_text().replace(",20.0,",",99.0,",1))
            with self.assertRaisesRegex(ValueError,"CSV/JSON mismatch"): A.validate(root)

if __name__=="__main__": unittest.main()
