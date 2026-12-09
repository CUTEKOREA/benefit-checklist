import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from engine.cli import main
from tests._util import FIXTURE, ROOT

PROFILE = ROOT / "profiles" / "seoul_40s_self_employed_family4.json"


class TestCli(unittest.TestCase):
    def _run_main(self, args):
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            rc = main(args)
        return rc, out_buf.getvalue(), err_buf.getvalue()

    def test_candidates_json_shape(self):
        rc, out, _ = self._run_main(
            ["candidates", "--profile", str(PROFILE), "--snapshot", str(FIXTURE), "--today", "2026-12-09"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertLessEqual({"candidates", "questions", "snapshot_date", "stale", "counts"}, set(data))
        self.assertTrue(data["candidates"])
        self.assertTrue(all(c["verdict"] != "ineligible" for c in data["candidates"]))
        names = [c["name"] for c in data["candidates"]]
        self.assertIn("서울 소상공인 경영안정자금", names)
        self.assertNotIn("부산 소상공인 지원", names)

    def test_checklist_writes_two_files(self):
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            rc, _, _ = self._run_main(
                ["checklist", "--profile", str(PROFILE), "--snapshot", str(FIXTURE),
                 "--out", str(tmp_path), "--today", "2026-12-09"])
            self.assertEqual(rc, 0)
            self.assertTrue((tmp_path / "checklist.html").exists())
            self.assertTrue((tmp_path / "deadlines.ics").exists())

    def test_outputs_do_not_contain_profile_values(self):
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            self._run_main(["checklist", "--profile", str(PROFILE), "--snapshot", str(FIXTURE), "--out", str(tmp_path),
                            "--today", "2026-12-09"])
            for f in ("checklist.html", "deadlines.ics"):
                text = (tmp_path / f).read_text(encoding="utf-8").replace("강남구 가족 지원", "")
                self.assertNotIn("강남구", text)
            self.assertIn("서울 거주 40대", (tmp_path / "checklist.html").read_text(encoding="utf-8"))

    def test_bad_profile_returns_2(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "p.json"
            bad.write_text('{"income_band": "50%"}', encoding="utf-8")
            rc, _, _ = self._run_main(["candidates", "--profile", str(bad), "--snapshot", str(FIXTURE)])
            self.assertEqual(rc, 2)

    def test_candidates_carry_deadline_and_drop_closed(self):
        _, out, _ = self._run_main(
            ["candidates", "--profile", str(PROFILE), "--snapshot", str(FIXTURE), "--today", "2027-04-01"])
        data = json.loads(out)
        self.assertGreaterEqual(data["closed_count"], 1)
        self.assertTrue(all(c["deadline_status"] != "closed" and "due" in c for c in data["candidates"]))

    def test_bad_profile_error_has_no_input_value(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "p.json"
            bad.write_text('{"sido": "MARKER-xyz"}', encoding="utf-8")
            rc, out, _ = self._run_main(["candidates", "--profile", str(bad), "--snapshot", str(FIXTURE)])
            self.assertEqual(rc, 2)
            self.assertNotIn("MARKER-xyz", out)