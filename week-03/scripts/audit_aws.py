#!/usr/bin/env python3
"""Read-only audit of the four Week 2 benchmark instances. No resource changes."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

IDS = {
    "t3-standard": "i-0c8e45e0a399bd9d7",
    "t3-unlimited": "i-00a914733efd4537f",
    "m5-large": "i-00ec27e9ec66ca32b",
    "c5-large": "i-0d2152d74892424b9",
}

def cli(region, profile, *args):
    cmd = ["aws", *args, "--region", region, "--output", "json", "--no-cli-pager",
           "--cli-connect-timeout", "10", "--cli-read-timeout", "30"]
    if profile:
        cmd += ["--profile", profile]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if p.returncode != 0:
            # Do not publish raw errors/credentials. Preserve a recognizable category.
            error = next((code for code in ("AccessDenied", "UnauthorizedOperation", "ExpiredToken",
                    "InvalidClientTokenId", "InvalidInstanceID.NotFound", "InvalidGroup.NotFound",
                    "InvalidVolume.NotFound", "Unable to locate credentials", "Could not connect")
                    if code in p.stderr), "AWS CLI returned exit code " + str(p.returncode))
            return {"ok": False, "error": error}
        return {"ok": True, "data": json.loads(p.stdout)}
    except (OSError, subprocess.TimeoutExpired, ValueError) as e:
        return {"ok": False, "error": type(e).__name__}

def tags(item):
    return {t["Key"]: t["Value"] for t in item.get("Tags", []) if t["Key"] in ("Name", "Project", "Owner")}

def addresses(rule):
    # Deliberately redact non-public CIDRs and peer account IDs.
    ipv4 = [x["CidrIp"] for x in rule.get("IpRanges", [])]
    ipv6 = [x["CidrIpv6"] for x in rule.get("Ipv6Ranges", [])]
    return {"protocol": rule.get("IpProtocol"), "from": rule.get("FromPort"), "to": rule.get("ToPort"),
            "world_ipv4": "0.0.0.0/0" in ipv4, "world_ipv6": "::/0" in ipv6,
            "other_ipv4_ranges": sum(x != "0.0.0.0/0" for x in ipv4),
            "other_ipv6_ranges": sum(x != "::/0" for x in ipv6),
            "referenced_security_groups": len(rule.get("UserIdGroupPairs", [])),
            "prefix_lists": len(rule.get("PrefixListIds", []))}

def collect(region, profile):
    result = {"time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "region": region,
              "scope": "Four Week 2 instance IDs in us-east-1; not a full account audit"}
    query = lambda *args: cli(region, profile, *args)
    identity = query("sts", "get-caller-identity")
    result["account"] = identity["data"].get("Account") if identity["ok"] else identity
    response = query("ec2", "describe-instances", "--filters", "Name=instance-id,Values="+",".join(IDS.values()))
    if not response["ok"]:
        result["instances_query"] = response
        return result
    found = {i["InstanceId"]: i for r in response["data"].get("Reservations", []) for i in r["Instances"]}
    result["instances_query"] = {"ok": True}
    instances, group_ids, volume_ids = [], set(), set()
    for case, iid in IDS.items():
        i = found.get(iid)
        if not i:
            instances.append({"case": case, "instance_id": iid, "state": "not_returned",
                              "note": "Not proof of termination; verify account/region/console"})
            continue
        groups = sorted(x["GroupId"] for x in i.get("SecurityGroups", []))
        volumes = sorted(m["Ebs"]["VolumeId"] for m in i.get("BlockDeviceMappings", []) if "Ebs" in m)
        state = i["State"]["Name"]
        profile_name = i.get("IamInstanceProfile", {}).get("Arn", "").split("/")[-1] or None
        record = {"case": case, "instance_id": iid, "instance_type": i["InstanceType"], "state": state,
                  "tags": tags(i), "iam_instance_profile": profile_name,
                  "imdsv2_tokens": i.get("MetadataOptions", {}).get("HttpTokens"),
                  "has_public_ipv4": bool(i.get("PublicIpAddress")), "security_group_ids": groups,
                  "attached_volume_ids": volumes}
        if case.startswith("t3") and state not in ("terminated", "shutting-down"):
            credit = query("ec2", "describe-instance-credit-specifications", "--instance-ids", iid)
            record["credit_mode"] = (next((x.get("CpuCredits") for x in credit["data"].get("InstanceCreditSpecifications", [])
                                           if x.get("InstanceId") == iid), None) if credit["ok"] else credit)
        group_ids.update(groups); volume_ids.update(volumes)
        instances.append(record)
    result["instances"] = instances
    for key, ids, op, arg, field in (
            ("security_groups", group_ids, "describe-security-groups", "--group-ids", "SecurityGroups"),
            ("volumes", volume_ids, "describe-volumes", "--volume-ids", "Volumes")):
        if not ids:
            result[key] = {"ok": True, "items": [], "note": "No referenced IDs returned; not account-wide."}
            continue
        records = query("ec2", op, arg, *sorted(ids))
        if not records["ok"]:
            result[key] = records
            continue
        if field == "SecurityGroups":
            items = [{"id": x["GroupId"], "name": x["GroupName"], "tags": tags(x),
                      "inbound": [addresses(r) for r in x.get("IpPermissions", [])],
                      "outbound": [addresses(r) for r in x.get("IpPermissionsEgress", [])]}
                     for x in records["data"][field]]
        else:
            items = [{"id": x["VolumeId"], "type": x["VolumeType"], "size_gib": x["Size"],
                      "state": x["State"], "encrypted": x.get("Encrypted"), "tags": tags(x)}
                     for x in records["data"][field]]
        result[key] = {"ok": True, "items": items}
    # Historical follow-up, including the period after benchmark / stop.
    # Not a Billing API; empty results and zero-valued points are not proof of zero cost.
    metric = query("cloudwatch", "get-metric-statistics", "--namespace", "AWS/EC2",
                   "--metric-name", "CPUSurplusCreditsCharged", "--dimensions",
                   "Name=InstanceId,Value="+IDS["t3-unlimited"], "--start-time", "2026-12-17T19:35:00Z",
                   "--end-time", "2026-12-17T20:30:00Z", "--period", "300", "--statistics", "Sum")
    if metric["ok"]:
        datapoints = sorted(metric["data"].get("Datapoints", []), key=lambda p: p["Timestamp"])
        result["historical_surplus_charged"] = {"ok": True, "start_utc": "2026-12-17T19:35:00Z",
            "end_utc": "2026-12-17T20:30:00Z", "points": [{"timestamp_utc": p["Timestamp"], "sum_credits": p["Sum"]}
                                                        for p in datapoints],
            "note": "Only returned points; not an actual cost statement."}
    else:
        result["historical_surplus_charged"] = metric
    return result

def summarize(result):
    lines = ["Week 3 AWS audit (read-only)", "UTC: "+result["time_utc"], "Region: "+result["region"],
             "Account: "+str(result["account"]), result["scope"], ""]
    if not result["instances_query"]["ok"]:
        lines.append("Instances query FAILED: "+result["instances_query"]["error"])
        return "\n".join(lines)+"\n"
    for i in result["instances"]:
        t = i.get("tags", {})
        lines.append(f"{i['case']:14} {i['instance_id']}  {i['state']}  "
                     f"mode={i.get('credit_mode', 'n/a')}  profile={i.get('iam_instance_profile', 'unknown')}  "
                     f"IMDS={i.get('imdsv2_tokens', 'unknown')}")
        lines.append(f"  Project={t.get('Project', 'not observed')} Owner={t.get('Owner', 'not observed')}")
    for g in result.get("security_groups", {}).get("items", []):
        wide = any(r["world_ipv4"] or r["world_ipv6"] for r in g["inbound"])
        lines.append(f"SG {g['name']} ({g['id']}): inbound={len(g['inbound'])}, "
                     f"world_ingress={wide}, outbound={len(g['outbound'])}")
    volumes = result.get("volumes", {})
    if volumes.get("ok"):
        lines.append(f"Referenced EBS: {len(volumes['items'])} volumes, "
                     f"{sum(x['size_gib'] for x in volumes['items'])} GiB (not account-wide)")
    for key in ("security_groups", "volumes"):
        if not result[key]["ok"]:
            lines.append(key+" query FAILED: "+result[key]["error"])
    metric = result["historical_surplus_charged"]
    if metric["ok"]:
        p = metric["points"]
        lines.append(f"Historical charged credits: {len(p)} point(s); "+
                     (f"sum observed={sum(x['sum_credits'] for x in p):.6f}" if p else "NO DATA"))
    else:
        lines.append("Historical metric FAILED: "+metric["error"])
    lines += ["", "Check every state; not_returned is unknown, not 'stopped'.",
              "If an owned benchmark instance is running, stop it in the Console.",
              "Review billing, unassociated volumes, S3 and other project resources manually."]
    return "\n".join(lines)+"\n"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--region", choices=["us-east-1"], default="us-east-1")
    p.add_argument("--profile")
    p.add_argument("--out-dir", type=Path, default=Path("week3-audit"))
    a = p.parse_args()
    r = collect(a.region, a.profile)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    (a.out_dir/"audit.json").write_text(json.dumps(r, indent=2)+"\n")
    summary = summarize(r)
    (a.out_dir/"audit-summary.txt").write_text(summary)
    print(summary)

if __name__ == "__main__":
    main()
