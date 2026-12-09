import tempfile
import unittest
from pathlib import Path

from engine.snapshot import DEFAULT_PATH, _encode, load_snapshot


class SnapshotGzipTest(unittest.TestCase):
    def test_gzip_roundtrip_is_byte_stable(self):
        snap = {"fetched_at": "2026-12-10", "services": {"1": {"list": {"서비스명": "가"}}}}
        with tempfile.TemporaryDirectory() as d:
            gz, plain = Path(d) / "s.json.gz", Path(d) / "s.json"
            gz.write_bytes(_encode(snap, gz))
            plain.write_bytes(_encode(snap, plain))
            self.assertEqual(load_snapshot(gz), snap)
            self.assertEqual(load_snapshot(plain), snap)
            self.assertEqual(_encode(snap, gz), _encode(snap, gz))  # mtime=0: no spurious weekly diff

    def test_bundled_snapshot_loads(self):
        snap = load_snapshot(DEFAULT_PATH)
        self.assertGreater(len(snap["services"]), 5000)


if __name__ == "__main__":
    unittest.main()
