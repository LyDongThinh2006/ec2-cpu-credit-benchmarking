"""All fixtures synthetic; AWS CLI is mocked, no network or actual resources."""
import copy, importlib, json, pathlib, sys, tempfile, unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import recovery as r
import benchmark as b

RID="r-20270101T000000Z-1234abcd"
VPC="vpc-00000000000000001";SUB="subnet-00000000000000001"
NEW_SG="sg-00000000000000100"
NEW_IDS={case:f"i-{n:017x}" for n,case in enumerate(r.CASES,101)}
NEW_VOLS={case:f"vol-{n:017x}" for n,case in enumerate(r.CASES,201)}
OLD_VOL_CASE=dict(zip(r.CASES,["vol-051d48260f81f0b6d","vol-02d43e2dbc9e976ae","vol-0d94fc98d1dfa0fba","vol-0d89b4a1fc130fab9"]))
def cfg():
    return {"schema":1,"source":"AWS_DESCRIBE_ORIGINAL_STOPPED","exported_utc":"2026-12-31T16:45:00Z","account":r.ACCOUNT,"region":r.REGION,"az":r.AZ,
      "source_ami":r.OLD_AMI,"profile":r.PROFILE,"subnet_id":SUB,"vpc_id":VPC,"original_sg":r.OLD_SG,"sg_ingress_count":0,"sg_egress":"all-ipv4",
      "tags":r.BASE_TAGS,"subnet_auto_public_ipv4":True,"associate_public_ipv4":True,
      "cases":{c:{"old_instance_id":iid,"type":typ,"credit_mode":mode,"vcpu":2,"source_volume_id":OLD_VOL_CASE[c],"volume_gib":12,"volume_type":"gp3",
       "encrypted":False,"iops":3000,"throughput":125,"root_device":"/dev/sda1","hop_limit":2} for c,(iid,typ,mode) in r.CASES.items()}}
def make_sg(gid,run=False):
    return {"GroupId":gid,"VpcId":VPC,"GroupName":f"recovery-{RID}" if run else "ec2-benchmark-sg",
       "Tags":r.tag_specs("security-group",RID)["Tags"] if run else [{"Key":k,"Value":v} for k,v in r.BASE_TAGS.items()],
       "IpPermissions":[],"IpPermissionsEgress":[{"IpProtocol":"-1","IpRanges":[{"CidrIp":"0.0.0.0/0"}]}]}
def make_instance(case,run=False,state="stopped"):
    iid,typ,mode=r.CASES[case]
    if run: iid=NEW_IDS[case]
    vid=NEW_VOLS[case] if run else OLD_VOL_CASE[case]
    return {"InstanceId":iid,"InstanceType":typ,"Architecture":"x86_64","State":{"Name":state},**({"PublicIpAddress":"192.0.2.1"} if state=="running" else {}),"Placement":{"AvailabilityZone":r.AZ,"Tenancy":"default"},
     "CpuOptions":{"CoreCount":1,"ThreadsPerCore":2},"IamInstanceProfile":{"Arn":"arn:aws:iam::000000000000:instance-profile/"+r.PROFILE},
     "MetadataOptions":{"HttpTokens":"required","HttpEndpoint":"enabled","HttpPutResponseHopLimit":2},"Monitoring":{"State":"disabled"},
     "ImageId":r.OLD_AMI,"VpcId":VPC,"SubnetId":SUB,"SecurityGroups":[{"GroupId":NEW_SG if run else r.OLD_SG}],
     "RootDeviceName":"/dev/sda1","BlockDeviceMappings":[{"DeviceName":"/dev/sda1","Ebs":{"VolumeId":vid,"DeleteOnTermination":True}}],
     "Tags":r.tag_specs("instance",RID,case)["Tags"] if run else [{"Key":k,"Value":v} for k,v in r.BASE_TAGS.items()]}
def make_volume(case,run=False,state="in-use"):
    return {"VolumeId":NEW_VOLS[case] if run else OLD_VOL_CASE[case],"VolumeType":"gp3","Size":12,"Encrypted":False,"AvailabilityZone":r.AZ,
     "Iops":3000,"Throughput":125,"State":state,"Attachments":[{"InstanceId":NEW_IDS[case] if run else r.CASES[case][0]}] if state=="in-use" else [],
     "Tags":r.tag_specs("volume",RID,case)["Tags"] if run else [{"Key":k,"Value":v} for k,v in r.BASE_TAGS.items()]}
class Fake:
    def __init__(self,original=False):
        self.account=r.ACCOUNT;self.i={};self.v={};self.g={};self.calls=[];self.fail_case=None;self.fail_code="UnauthorizedOperation";self.devices_detach=False
        if original:
            self.i={r.CASES[k][0]:make_instance(k) for k in r.CASES}
            self.v={OLD_VOL_CASE[k]:make_volume(k) for k in r.CASES};self.g={r.OLD_SG:make_sg(r.OLD_SG)}
    def filter(self,items,args,flag):
        if flag in args:
            ix=args.index(flag);vals=[]
            for x in args[ix+1:]:
                if x.startswith("--"):break
                vals.append(x)
            ids=[x for x in vals if not x.startswith("Name=tag:")]
            if ids: items=[i for i in items if any(i.get(k) in ids for k in ("InstanceId","VolumeId","GroupId"))]
            for x in vals:
                if x.startswith("Name=tag:"):
                    k,v=x[len("Name=tag:"):].split(",Values=",1);items=[i for i in items if r.tags(i).get(k)==v]
        return items
    def __call__(self,*args,mutate=False):
        self.calls.append((args,mutate));cmd=args[1]
        if "--dry-run" in args: raise r.AwsError("DryRunOperation")
        if cmd=="get-caller-identity": return {"Account":self.account}
        if cmd=="describe-instances":
            if "--instance-ids" in args and any(x not in self.i for x in args[args.index("--instance-ids")+1:]):raise r.AwsError("InvalidInstanceID.NotFound")
            items=self.filter(list(self.i.values()),args,"--instance-ids");items=self.filter(items,args,"--filters")
            return {"Reservations":[{"Instances":copy.deepcopy(items)}]}
        if cmd=="describe-volumes":
            if "--volume-ids" in args and any(x not in self.v for x in args[args.index("--volume-ids")+1:]):raise r.AwsError("InvalidVolume.NotFound")
            items=self.filter(list(self.v.values()),args,"--volume-ids");return {"Volumes":copy.deepcopy(self.filter(items,args,"--filters"))}
        if cmd=="describe-security-groups":
            if "--group-ids" in args and any(x not in self.g for x in args[args.index("--group-ids")+1:]):raise r.AwsError("InvalidGroup.NotFound")
            items=self.filter(list(self.g.values()),args,"--group-ids");return {"SecurityGroups":copy.deepcopy(self.filter(items,args,"--filters"))}
        if cmd=="describe-instance-credit-specifications":
            return {"InstanceCreditSpecifications":[{"InstanceId":i,"CpuCredits":r.CASES[k][2]} for k in ("t3-standard","t3-unlimited") for i in (r.CASES[k][0],NEW_IDS[k]) if i in self.i]}
        if cmd=="describe-subnets":return {"Subnets":[{"SubnetId":SUB,"VpcId":VPC,"AvailabilityZone":r.AZ,"State":"available","AvailableIpAddressCount":100,"MapPublicIpOnLaunch":True}]}
        if cmd=="describe-images":return {"Images":[{"ImageId":r.OLD_AMI,"State":"available","Architecture":"x86_64","RootDeviceType":"ebs","RootDeviceName":"/dev/sda1"}]}
        if cmd=="describe-instance-status":
            i=args[-1];return {"InstanceStatuses":[{"InstanceId":i,"InstanceState":{"Name":self.i[i]["State"]["Name"]},"InstanceStatus":{"Status":"ok"},"SystemStatus":{"Status":"ok"}}]}
        if cmd=="describe-instance-information":return {"InstanceInformationList":[{"InstanceId":i,"PingStatus":"Online"} for i in self.i]}
        if not mutate:raise AssertionError("Mutation not explicit")
        if cmd=="create-security-group":self.g[NEW_SG]=make_sg(NEW_SG,True);return {"GroupId":NEW_SG}
        if cmd=="run-instances":
            payload=json.loads(args[args.index("--cli-input-json")+1]);case=next(x["Value"] for x in payload["TagSpecifications"][0]["Tags"] if x["Key"]=="RecoveryCase")
            if case==self.fail_case:raise r.AwsError(self.fail_code)
            self.i[NEW_IDS[case]]=make_instance(case,True,"running");self.v[NEW_VOLS[case]]=make_volume(case,True)
            return {"Instances":[copy.deepcopy(self.i[NEW_IDS[case]])]}
        if cmd=="stop-instances":
            for iid in args[args.index("--instance-ids")+1:]:
                self.i[iid]["State"]["Name"]="stopped";self.i[iid].pop("PublicIpAddress",None)
            return {}
        if cmd=="terminate-instances":
            for iid in args[args.index("--instance-ids")+1:]:
                self.i[iid]["State"]["Name"]="terminated"
                vid=self.i[iid]["BlockDeviceMappings"][0]["Ebs"]["VolumeId"]
                if self.devices_detach:self.v[vid]["State"]="available";self.v[vid]["Attachments"]=[]
                else:self.v.pop(vid,None)
            return {}
        if cmd=="delete-volume":self.v.pop(args[-1]);return {}
        if cmd=="delete-security-group":self.g.pop(args[-1]);return {}
        raise AssertionError(args)

class Tests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.p=patch.object(r,"BASE",pathlib.Path(self.t.name));self.p.start();self.addCleanup(self.p.stop)
        self.sleep=patch.object(r.time,"sleep",return_value=None);self.sleep.start();self.addCleanup(self.sleep.stop)
        self.c=cfg()
    def fake(self,original=False):
        f=Fake(original);p=patch.object(r,"aws",side_effect=f);p.start();self.addCleanup(p.stop);return f
    def deployed(self):
        f=self.fake();r.deploy(self.c,RID,True,"DEPLOY");return f,r.load_state(self.c,RID)
    def test_export_exact(self):
        f=self.fake(True);c=r.export_config(True)
        self.assertEqual(c["subnet_id"],SUB);self.assertEqual(c["cases"]["t3-standard"]["credit_mode"],"standard")
        self.assertTrue(all(not x[1] for x in f.calls))
    def test_export_account_mismatch(self):
        f=self.fake(True);f.account="000000000000"
        with self.assertRaisesRegex(ValueError,"BLOCKED_IDENTITY"):r.export_config(True)
        self.assertEqual(len(f.calls),1)
    def test_export_running_rejected(self):
        f=self.fake(True);f.i[r.CASES["t3-standard"][0]]["State"]["Name"]="running"
        with self.assertRaisesRegex(ValueError,"stop original"):r.export_config(True)
    def test_export_wrong_root_tag(self):
        f=self.fake(True);f.v[OLD_VOL_CASE["t3-standard"]]["Tags"]=[]
        with self.assertRaisesRegex(ValueError,"ownership"):r.export_config(True)
    def test_example_invalid(self):
        with self.assertRaises(ValueError):r.validate_config(r.read(r.HERE/"config.example.json"))
    def test_wrong_config_type(self):
        self.c["cases"]["t3-standard"]["type"]="m5.large"
        with self.assertRaises(ValueError):r.validate_config(self.c)
    def test_duplicate_volume(self):
        self.c["cases"]["m5-large"]["source_volume_id"]=OLD_VOL_CASE["t3-standard"]
        with self.assertRaises(ValueError):r.validate_config(self.c)
    def test_plan_old_resources_no_mutation(self):
        f=self.fake(True);p=r.environment_plan(self.c)
        self.assertFalse(p["launchable_now"]);self.assertEqual(len(p["existing_project_instances"]),4)
        self.assertTrue(all(not x[1] for x in f.calls))
    def test_plan_after_clear(self):
        self.fake();self.assertTrue(r.environment_plan(self.c)["launchable_now"])
    def test_plan_other_active(self):
        f=self.fake();i=make_instance("t3-standard");i["InstanceId"]="i-00000000000000009";i["State"]["Name"]="running";i["Tags"]=[];f.i[i["InstanceId"]]=i
        self.assertFalse(r.environment_plan(self.c)["launchable_now"])
    def test_plan_ebs_limit(self):
        f=self.fake();v=make_volume("t3-standard");v["VolumeId"]="vol-00000000000000009";v["Size"]=53;v["Tags"]=[];f.v[v["VolumeId"]]=v
        self.assertFalse(r.environment_plan(self.c)["launchable_now"])
    def test_dry_run_permissions(self):
        f=self.fake(True);p=r.permission_check(self.c)
        self.assertEqual(len(p["results"]),5);self.assertTrue(all(not x[1] for x in f.calls))
    def test_dry_run_denied(self):
        with patch.object(r,"aws",side_effect=r.AwsError("UnauthorizedOperation")):
            with self.assertRaises(r.AwsError):r.dry_run(["ec2","run-instances"])
    def test_permission_partial_blocked_report(self):
        f=Fake(True)
        def call(*args,mutate=False):
            if "--dry-run" in args and args[1]=="run-instances" and '"t3.medium"' in args[args.index("--cli-input-json")+1]:raise r.AwsError("UnauthorizedOperation")
            return f(*args,mutate=mutate)
        with patch.object(r,"aws",side_effect=call):
            out=r.permission_check(self.c)
        self.assertEqual(out["status"],"PERMISSIONS_BLOCKED")
        self.assertEqual(len(out["results"]),5)
    def test_scope_confirm_run_id(self):
        f,s=self.deployed();before=len(f.calls)
        with self.assertRaises(ValueError):r.cleanup(self.c,s,True,"wrong",True)
        self.assertTrue(all(not x[1] for x in f.calls[before:]))
    def test_launch_payload(self):
        for case in r.CASES:
            p=r.launch_request(self.c,case,NEW_SG,RID)
            self.assertEqual((p["MinCount"],p["MaxCount"]),(1,1))
            self.assertEqual(p["MetadataOptions"]["HttpTokens"],"required")
            self.assertEqual(p["BlockDeviceMappings"][0]["Ebs"]["VolumeSize"],12)
            self.assertTrue(p["BlockDeviceMappings"][0]["Ebs"]["DeleteOnTermination"])
            self.assertNotIn("SnapshotId",p["BlockDeviceMappings"][0]["Ebs"])
            self.assertEqual(p["CreditSpecification"]["CpuCredits"],r.CASES[case][2]) if case.startswith("t3") else self.assertNotIn("CreditSpecification",p)
            self.assertEqual(p["TagSpecifications"][1]["ResourceType"],"volume")
    def test_no_mutation_without_confirmation(self):
        with patch.object(r,"aws") as api:
            with self.assertRaises(ValueError):r.deploy(self.c,RID,False,None)
            api.assert_not_called()
    def test_no_duplicate_deploy_old(self):
        f=self.fake(True)
        with self.assertRaises(ValueError):r.deploy(self.c,RID,True,"DEPLOY")
        self.assertTrue(all(not x[1] for x in f.calls))
    def test_full_deploy_stops(self):
        f,s=self.deployed()
        self.assertEqual(s["phase"],"ready_stopped");self.assertEqual(set(s["instances"].values()),set(NEW_IDS.values()))
        self.assertTrue(all(x["State"]["Name"]=="stopped" for x in f.i.values()))
        self.assertFalse(any(x[0][1]=="terminate-instances" for x in f.calls))
    def test_duplicate_manifest_blocks(self):
        f,s=self.deployed();before=len(f.calls)
        with self.assertRaises(ValueError):r.deploy(self.c,RID,True,"DEPLOY")
        self.assertFalse(any(x[1] for x in f.calls[before:]))
    def test_partial_launch_stops_then_cleanup(self):
        f=self.fake();f.fail_case="t3-unlimited"
        with self.assertRaises(r.AwsError):r.deploy(self.c,RID,True,"DEPLOY")
        s=r.load_state(self.c,RID)
        self.assertEqual(s["phase"],"partial_stopped");self.assertEqual(len(s["instances"]),1)
        self.assertTrue(all(x["State"]["Name"]=="stopped" for x in f.i.values()))
        self.assertTrue(r.cleanup(self.c,s,True,RID,True)["clear"])
    def test_uncertain_create_blocks_clear(self):
        f=self.fake();f.fail_case="t3-unlimited";f.fail_code="TimeoutExpired"
        with self.assertRaises(ValueError):r.deploy(self.c,RID,True,"DEPLOY")
        s=r.load_state(self.c,RID);self.assertEqual(s["pending_create"],"t3-unlimited")
        self.assertFalse(r.inventory(self.c,s)["clear"])
        with self.assertRaises(ValueError):r.cleanup(self.c,s,True,RID,True)
    def test_cleanup_preview_and_no_backup(self):
        f,s=self.deployed();before=len(f.calls);self.assertFalse(r.cleanup(self.c,s)["clear"])
        with self.assertRaises(ValueError):r.cleanup(self.c,s,True,RID,False)
        self.assertTrue(all(not x[1] for x in f.calls[before:]))
    def test_cleanup_full_auto_delete(self):
        f,s=self.deployed();self.assertTrue(r.cleanup(self.c,s,True,RID,True)["clear"])
        self.assertEqual({},f.v);self.assertEqual({},f.g)
    def test_cleanup_detached_volume(self):
        f,s=self.deployed();f.devices_detach=True
        self.assertTrue(r.cleanup(self.c,s,True,RID,True)["clear"])
        self.assertEqual(sum(x[0][1]=="delete-volume" for x in f.calls),4)
    def test_cleanup_running_blocks(self):
        f,s=self.deployed();f.i[NEW_IDS["t3-standard"]]["State"]["Name"]="running";before=len(f.calls)
        with self.assertRaises(ValueError):r.cleanup(self.c,s,True,RID,True)
        self.assertTrue(all(not x[1] for x in f.calls[before:]))
    def test_cleanup_missing_tag_blocks(self):
        f,s=self.deployed();f.i[NEW_IDS["t3-standard"]]["Tags"]=[];before=len(f.calls)
        with self.assertRaises(ValueError):r.cleanup(self.c,s,True,RID,True)
        self.assertTrue(all(not x[1] for x in f.calls[before:]))
    def test_cleanup_extra_volume_attachment_blocks(self):
        f,s=self.deployed()
        f.i[NEW_IDS["t3-standard"]]["BlockDeviceMappings"].append({"DeviceName":"/dev/sdb","Ebs":{"VolumeId":"vol-00000000000009999","DeleteOnTermination":True}})
        with self.assertRaises(ValueError):r.cleanup(self.c,s,True,RID,True)
    def test_cleanup_other_account_blocks(self):
        f,s=self.deployed();f.account="000000000000";before=len(f.calls)
        with self.assertRaises(ValueError):r.cleanup(self.c,s,True,RID,True)
        self.assertTrue(all(not x[1] for x in f.calls[before:]))
    def test_state_old_id_blocks(self):
        s=r.new_state(self.c,RID);s["instances"]["t3-standard"]=r.CASES["t3-standard"][0]
        with self.assertRaises(ValueError):r.validate_state(s,self.c,RID)
    def test_empty_response_not_notfound(self):
        with patch.object(r,"aws",return_value={"Volumes":[]}):
            with self.assertRaises(ValueError):r.one("volume",NEW_VOLS["m5-large"])
    def test_denied_not_notfound(self):
        with patch.object(r,"aws",side_effect=r.AwsError("UnauthorizedOperation")):
            with self.assertRaises(r.AwsError):r.one("volume",NEW_VOLS["m5-large"])
    def test_runner_bridge_map_and_root(self):
        f,s=self.deployed();root=pathlib.Path(__file__).resolve().parents[3]/"week-03/rebenchmark"
        if not root.exists(): self.skipTest("Historical source not present until merged into repo")
        m=b.configure_runner(b.load_runner(root),self.c,s)
        self.assertEqual(set(m.IDS),set(NEW_IDS.values()));self.assertFalse(set(m.IDS)&r.OLD_IDS)
        self.assertIn("CASE=t3-standard",m.build_payload("t3-standard","round-01"))
        with self.assertRaises(ValueError):m.aws("ec2","stop-instances","--instance-ids",next(iter(r.OLD_IDS)))
    def test_hash_tamper_rejected(self):
        root=pathlib.Path(self.t.name)/"fake-source";root.mkdir()
        (root/"rebenchmark.py").write_text("not original")
        with self.assertRaises(ValueError):b.check_sources(root)
if __name__=="__main__":unittest.main()
