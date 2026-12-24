"""Unit and integration checks; no AWS calls and no simulated results in evidence."""
import copy
import importlib.util
from pathlib import Path
import os
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
def load(name):
    spec = importlib.util.spec_from_file_location(name, BASE/"scripts"/(name+".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
analysis = load("analyze_week3")
audit = load("audit_aws")

class TestAnalysis(unittest.TestCase):
    def test_cost_formula(self):
        rows = analysis.cost_scenarios([.0416,.096,.085,.05])
        self.assertEqual(rows[0]["t3_unlimited_total_est_usd_per_hour"], .0416)
        self.assertEqual(rows[-1]["t3_unlimited_total_est_usd_per_hour"], .1216)
        self.assertEqual(rows[-1]["t3_standard_sustainable_at_load"], "no")
    def test_missing_not_zero(self):
        self.assertIsNone(analysis.number(""))
        self.assertEqual(analysis.number("0"), 0)
    def test_real_input(self):
        source = Path(os.environ.get("WEEK2_EVIDENCE", BASE.parent/"evidence/week-02"))
        rows = analysis.read_csv(source/"benchmark-summary.csv")
        for r in rows:
            points, s, _ = analysis.load_case(source, r)
            self.assertGreater(len(points), 0)
            if r["case"].startswith(("m5","c5")):
                self.assertIsNone(s["credit_last"])
        row = next(r for r in rows if r["case"] == "t3-standard")
        self.assertAlmostEqual(analysis.load_case(source,row)[1]["stress_high_bogo_ops_sec"],658.98)
    def test_reject_wrong_summary(self):
        source = Path(os.environ.get("WEEK2_EVIDENCE", BASE.parent/"evidence/week-02"))
        r = copy.deepcopy(analysis.read_csv(source/"benchmark-summary.csv")[0])
        r["events_per_second"] = "999999"
        with self.assertRaises(ValueError):
            analysis.load_case(source,r)

class TestAudit(unittest.TestCase):
    def test_public_rule(self):
        r = audit.addresses({"IpProtocol":"tcp","FromPort":22,"ToPort":22,
                              "IpRanges":[{"CidrIp":"0.0.0.0/0"}]})
        self.assertTrue(r["world_ipv4"])
    def test_missing_instances_not_stopped(self):
        def fake(region, profile, *args):
            if args[0] == "sts":
                return {"ok":True,"data":{"Account":"TEST"}}
            if args[1] == "describe-instances":
                return {"ok":True,"data":{"Reservations":[]}}
            return {"ok":True,"data":{"Datapoints":[]}}
        with patch.object(audit,"cli",side_effect=fake):
            r = audit.collect("us-east-1",None)
        self.assertTrue(all(i["state"] == "not_returned" for i in r["instances"]))
        self.assertIn("NO DATA",audit.summarize(r))
    def test_denied_not_clean(self):
        with patch.object(audit,"cli",return_value={"ok":False,"error":"AccessDenied"}):
            r = audit.collect("us-east-1",None)
        self.assertIn("FAILED",audit.summarize(r))
if __name__ == "__main__":
    unittest.main()
