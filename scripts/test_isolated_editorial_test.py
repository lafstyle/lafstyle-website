import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import run_isolated_editorial_test as h

class IsolatedEditorialTest(unittest.TestCase):
    def setUp(self):
        h.calls=0
    def test_request_ceiling(self):
        with patch.object(h,"original_open",return_value=object()) as request:
            for _ in range(h.LIMIT):
                h.bounded_open("https://generativelanguage.googleapis.com/v1beta/models/test")
            with self.assertRaisesRegex(RuntimeError,"ceiling"):
                h.bounded_open("https://generativelanguage.googleapis.com/v1beta/models/test")
            self.assertEqual(request.call_count,h.LIMIT)
    def test_single_attempt(self):
        with patch.object(h,"original_open",side_effect=TimeoutError) as request:
            with self.assertRaises(TimeoutError):
                h.one_attempt("https://generativelanguage.googleapis.com/test")
            request.assert_called_once()
    def test_non_model_request_not_counted(self):
        with patch.object(h,"original_open",return_value=object()):
            h.bounded_open("https://lafstyle.jp/")
        self.assertEqual(h.calls,0)
    def test_wrong_runtime_blocks_generation(self):
        with patch.dict(os.environ,{},clear=True), patch.object(h.runpy,"run_path") as run:
            with self.assertRaisesRegex(SystemExit,"isolated_runtime_required"):
                h.main()
            run.assert_not_called()
    def test_history_unchanged_and_budget_saved(self):
        old=os.getcwd()
        env={"GITHUB_ACTIONS":"true","GITHUB_REPOSITORY":"lafstyle/lafstyle-website",
             "GITHUB_REF":"refs/heads/editorial-jtbd-review","LAFS_ISOLATED_EDITORIAL_TEST":"1",
             "GEMINI_API_KEY":"fake-test-only"}
        with tempfile.TemporaryDirectory() as tmp:
            try:
                os.chdir(tmp)
                Path("journal-history.json").write_text('{"generated":[],"published":[]}')
                before=Path("journal-history.json").read_bytes()
                with patch.dict(os.environ,env,clear=True), patch.object(h.runpy,"run_path") as run, patch.object(h.journal_http,"fetch_json"):
                    h.main()
                    run.assert_called_once()
                self.assertEqual(Path("journal-history.json").read_bytes(),before)
                report=json.loads(Path("editorial-test-budget.json").read_text())
                self.assertTrue(report["local_history_unchanged"])
                self.assertFalse(report["publication_requested"])
                self.assertFalse(report["line_delivery_requested"])
            finally:
                os.chdir(old)

if __name__=="__main__":
    unittest.main()
