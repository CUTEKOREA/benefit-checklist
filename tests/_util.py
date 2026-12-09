import json
from pathlib import Path

ROOT = Path(__file__).parent
FIXTURE = ROOT / "fixtures" / "sample_services.json"


def load_snap():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def make_rec(snap):
    return lambda sid: snap["services"][sid]