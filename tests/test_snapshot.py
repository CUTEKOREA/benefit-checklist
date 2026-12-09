import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from engine import snapshot
from engine.snapshot import load_snapshot, snapshot_age_days
from tests._util import FIXTURE


class TestSnapshot(unittest.TestCase):
    def test_load_snapshot_merges_by_service_id(self):
        snap = load_snapshot(FIXTURE)
        self.assertTrue(snap["services"])
        self.assertTrue(all("list" in v for v in snap["services"].values()))

    def test_snapshot_age_days(self):
        self.assertEqual(snapshot_age_days({"fetched_at": "2026-12-01"}, date(2026, 12, 16)), 15)

    def test_fetch_all_merges_pages_and_writes_atomically(self):
        pages = {
            "serviceList": [[{"서비스ID": "A"}, {"서비스ID": "B"}], [{"서비스ID": "C"}]],
            "serviceDetail": [[{"서비스ID": "A", "구비서류": "x"}]],
            "supportConditions": [[{"서비스ID": "B", "JA0102": "Y"}, {"서비스ID": "Z"}]],
        }
        totals = {"serviceList": 3, "serviceDetail": 1, "supportConditions": 2}

        class Resp:
            def __init__(self, body):
                self.body = body

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return self.body

        def fake_urlopen(url, timeout=0):
            ep = url.split("/v3/")[1].split("?")[0]
            page = int(url.split("page=")[1].split("&")[0])
            data = pages[ep][page - 1]
            return Resp(json.dumps({"data": data, "totalCount": totals[ep]}).encode())

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "s.json"
            with patch.object(snapshot.urllib.request, "urlopen", fake_urlopen):
                snap = snapshot.fetch_all("k", out, per_page=2)
            self.assertEqual(set(snap["services"]), {"A", "B", "C"})
            self.assertEqual(snap["services"]["A"]["detail"]["구비서류"], "x")
            self.assertEqual(snap["services"]["B"]["conditions"]["JA0102"], "Y")
            self.assertTrue(out.exists())
            self.assertFalse(out.with_suffix(".tmp").exists())

    def test_fetch_all_refuses_short_or_duplicate_pages(self):
        class Resp:
            def __init__(self, body):
                self.body = body

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return self.body

        for pages in ([[{"서비스ID": "A"}], []],
                      [[{"서비스ID": "A"}], [{"서비스ID": "A"}, {"서비스ID": "B"}]]):

            def fake_urlopen(url, timeout=0, pages=pages):
                page = int(url.split("page=")[1].split("&")[0])
                return Resp(json.dumps({"data": pages[page - 1], "totalCount": 3}).encode())

            with tempfile.TemporaryDirectory() as td:
                out = Path(td) / "s.json"
                with patch.object(snapshot.urllib.request, "urlopen", fake_urlopen):
                    with self.assertRaises(RuntimeError):
                        snapshot.fetch_all("k", out, per_page=1)
                self.assertFalse(out.exists())

    def test_slim_keeps_what_readers_use(self):
        from engine.snapshot import slim

        v = {"list": {"서비스ID": "A", "서비스명": "n", "지원대상": "t", "법령": "x"},
             "detail": {"서비스ID": "A", "지원대상": "t", "구비서류": "d", "법령": "x"},
             "conditions": {"서비스ID": "A", "JA0101": "Y", "JA0102": None, "JA0110": 0}}
        out = slim({"A": v})["A"]
        self.assertEqual(out["list"], {"서비스ID": "A", "서비스명": "n"})
        self.assertEqual(out["detail"], {"서비스ID": "A", "지원대상": "t", "구비서류": "d"})
        self.assertEqual(out["conditions"], {"JA0101": "Y", "JA0110": 0})
        self.assertEqual(slim(slim({"A": v})), slim({"A": v}))