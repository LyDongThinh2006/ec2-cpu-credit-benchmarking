import importlib.util, pathlib, unittest
from unittest.mock import patch
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/audit_cleanup.py"
spec=importlib.util.spec_from_file_location("audit_cleanup",p)
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class TestAudit(unittest.TestCase):
    def test_no_mutation(self):
        with self.assertRaises(ValueError): m.call("ec2","terminate-instances","--instance-ids","x")
    def test_wrong_account_blocks(self):
        with patch.object(m,"call",return_value={"ok":True,"data":{"Account":"000000000000"}}) as c:
            self.assertEqual(m.audit("before")["status"],"BLOCKED_IDENTITY")
            c.assert_called_once_with("sts","get-caller-identity")
    def test_access_denied_not_deleted(self):
        with patch.object(m,"call",return_value={"ok":False,"code":"UnauthorizedOperation"}):
            self.assertEqual(m.one("instances","x")["state"],"unknown")
    def test_explicit_not_found(self):
        with patch.object(m,"call",return_value={"ok":False,"code":"InvalidVolume.NotFound"}):
            self.assertEqual(m.one("volumes","x")["state"],"not-found")
    def test_empty_not_deleted(self):
        with patch.object(m,"call",return_value={"ok":True,"data":{"Volumes":[]}}):
            self.assertEqual(m.one("volumes","x")["state"],"unknown")
    def test_two_tags(self):
        self.assertEqual(m.ownership({"Tags":[{"Key":"Project","Value":m.PROJECT}]}),"unconfirmed")
    def run_mock(self, known_state="not-found", deny=False, extra=False):
        known=lambda k,r:{"id":r,"state":known_state,"ownership":"owned"}
        tagged=lambda k:({"ok":False,"code":"AccessDenied"} if deny and k=="volumes" else {"ok":True,"items":[{"id":"extra","state":"available"}] if extra and k=="volumes" else []})
        with patch.object(m,"call",return_value={"ok":True,"data":{"Account":m.ACCOUNT}}),patch.object(m,"one",side_effect=known),patch.object(m,"tagged",side_effect=tagged),patch.object(m,"overview",return_value={"ok":True,"names":[]}):
            return m.audit("after")["status"]
    def test_clear_scoped_only(self):
        self.assertEqual(self.run_mock(),"KNOWN_EC2_SCOPE_CLEAR_MANUAL_REVIEW_PENDING")
    def test_remaining(self):
        self.assertEqual(self.run_mock("available"),"PENDING_RESOURCES")
    def test_denied_scope(self):
        self.assertEqual(self.run_mock(deny=True),"BLOCKED_REVIEW")
    def test_extra_tagged(self):
        self.assertEqual(self.run_mock(extra=True),"PENDING_RESOURCES")
if __name__=="__main__": unittest.main()
