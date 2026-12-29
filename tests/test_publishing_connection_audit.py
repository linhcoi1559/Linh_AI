import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class PublishingEvidenceTests(unittest.TestCase):
    def test_missing_accounts_are_unknown_not_disconnected(self):
        audit = load("audit", ROOT / "tools/publishing_connection_audit.py")
        with tempfile.TemporaryDirectory() as folder:
            result = audit.audit(Path(folder))
            self.assertEqual(result["accounts"]["youtube"]["status"], "unknown")

    def test_account_configuration_does_not_claim_live_auth_or_leak_credentials(self):
        audit = load("audit", ROOT / "tools/publishing_connection_audit.py")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "data").mkdir()
            (root / "data/youtube_pw_accounts.json").write_text(json.dumps({"accounts": {
                "main": {"status": "logged_in", "access_token": "secret-fixture"}}}))
            result = audit.audit(root)
            self.assertEqual(result["accounts"]["youtube"][0]["login_status"], "not_verified_live")
            self.assertNotIn("secret-fixture", json.dumps(result))

    def test_report_rejects_pending_and_lists_missing_channels(self):
        report = load("report", ROOT / "brains/Brain Default/Javis/scripts/daily_publish_summary_22h.py")
        with tempfile.TemporaryDirectory() as folder:
            report.DATA_DIR = Path(folder)
            (report.DATA_DIR / "frost_chronicles_posted.json").write_text(json.dumps({"posted": {
                "pending.mp4": {"posted_at": "2026-12-15T12:00:00", "pending": True},
                "ok.mp4": {"posted_at": "2026-12-15T13:00:00", "success": True,
                           "video_url": "https://youtube.com/shorts/fixture"}}}))
            rows = report._collect_yt_channel(report.DATA_DIR / "frost_chronicles_posted.json", "2026-12-15")
            self.assertEqual(len(rows), 1)
            text = report.build_summary("2026-12-15")
            for name in ["Frost", "Lò Content", "Nhịp Công Nghệ", "Camera", "Giải Mã"]:
                self.assertIn(name, text)


if __name__ == "__main__":
    unittest.main()
