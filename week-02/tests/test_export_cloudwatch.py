"""Kiểm thử parser bằng fixture giả lập. KHÔNG phải dữ liệu benchmark AWS."""
import argparse
import csv
import importlib.util
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export-cloudwatch.py"
SPEC = importlib.util.spec_from_file_location("export_cloudwatch", SCRIPT)
exporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)

# Fixture được tạo chỉ để kiểm thử parser. Không dùng trong evidence.
IID = "i-0123456789abcdef0"
CID = "00000000-0000-0000-0000-000000000001"
LOG = f"""CASE=t3-standard
INSTANCE_ID={IID}
INSTANCE_TYPE=t3.medium
REGION=us-east-1
CPU_MODEL=FIXTURE CPU
BENCHMARK_START_UTC=2026-01-01T12:01:00Z
STRESS_LOW_START_UTC=2026-01-01T12:01:00Z
STRESS_LOW_END_UTC=2026-01-01T12:06:00Z
SYSBENCH_START_UTC=2026-01-01T12:06:00Z
    events per second: 123.45
    total number of events: 7407
         avg: 16.20
         95th percentile: 21.55
SYSBENCH_END_UTC=2026-01-01T12:07:00Z
STRESS_HIGH_START_UTC=2026-01-01T12:07:00Z
STRESS_HIGH_END_UTC=2026-01-01T12:17:00Z
BENCHMARK_END_UTC=2026-01-01T12:17:00Z
BENCHMARK_STATUS=success
"""


def fake_response(missing=False):
    times = ["2026-01-01T12:00:00Z", "2026-01-01T12:05:00Z",
             "2026-01-01T12:10:00Z", "2026-01-01T12:15:00Z"]
    results = [
        {"Id": "m0", "Timestamps": times, "Values": [12, 65, 99, 42], "StatusCode": "Complete"},
        {"Id": "m1", "Timestamps": times, "Values": [20, 22, 14, 6], "StatusCode": "Complete"},
        {"Id": "m2", "Timestamps": times[1:], "Values": [0, 10, 8], "StatusCode": "Complete"},
    ]
    if missing:
        results.pop()
    return {"MetricDataResults": results, "Messages": []}


class ExportTests(unittest.TestCase):
    def test_metric_selection(self):
        self.assertEqual(len(exporter.metric_list("m5-large")), 1)
        self.assertEqual(len(exporter.metric_list("c5-large")), 1)
        self.assertEqual(len(exporter.metric_list("t3-standard")), 3)
        self.assertEqual(len(exporter.metric_list("t3-unlimited")), 5)

    def test_align_window(self):
        start = exporter.parse_time("2026-01-01T12:01:00Z")
        end = exporter.parse_time("2026-01-01T12:17:00Z")
        a, b = exporter.query_window(start, end)
        self.assertEqual(exporter.utc(a), "2026-01-01T11:55:00Z")
        self.assertEqual(exporter.utc(b), "2026-01-01T12:25:00Z")
        self.assertFalse(exporter.overlaps(a, start, end))
        self.assertTrue(exporter.overlaps(a + timedelta(minutes=5), start, end))

    def test_parse_sysbench(self):
        self.assertEqual(exporter.read_sysbench(LOG), {
            "events_per_second": 123.45, "total_events": 7407,
            "avg_latency_ms": 16.20, "p95_latency_ms": 21.55,
        })

    def run_fixture(self, temp, missing=False):
        args = argparse.Namespace(case="t3-standard", instance_id=IID, command_id=CID,
                                  region="us-east-1", profile="learnerlab",
                                  evidence_dir=Path(temp), manual_log=None)
        invocation = {"CommandId": CID, "InstanceId": IID, "Status": "Success",
                      "StandardOutputContent": LOG, "StandardErrorContent": ""}
        with patch.object(exporter, "aws_json", side_effect=[invocation, fake_response(missing)]):
            return exporter.main(args)

    def test_pipeline_and_no_duplicate(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(self.run_fixture(temp), 0)
            self.assertEqual(self.run_fixture(temp), 0)
            base = Path(temp)
            with (base / "benchmark-summary.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["events_per_second"], "123.45")
            with (base / "cloudwatch" / "t3-standard" / f"{CID}.csv").open() as stream:
                metrics = list(csv.DictReader(stream))
            # A missing point is blank; a real zero is retained.
            self.assertEqual(metrics[0]["CPUCreditUsage_Sum"], "")
            self.assertEqual(metrics[1]["CPUCreditUsage_Sum"], "0")

    def test_missing_metric_does_not_claim_success(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(self.run_fixture(temp, True), 2)
            self.assertFalse((Path(temp) / "benchmark-summary.csv").exists())

    def test_reject_wrong_instance(self):
        with tempfile.TemporaryDirectory() as temp:
            args = argparse.Namespace(case="t3-standard", instance_id=IID, command_id=CID,
                                      region="us-east-1", profile="learnerlab",
                                      evidence_dir=Path(temp), manual_log=None)
            invocation = {"CommandId": CID, "InstanceId": IID, "Status": "Success",
                          "StandardOutputContent": LOG.replace(IID, "i-11111111111111111")}
            with patch.object(exporter, "aws_json", return_value=invocation):
                with self.assertRaisesRegex(ValueError, "INSTANCE_ID"):
                    exporter.main(args)


if __name__ == "__main__":
    unittest.main()
