"""Fetch and load gov24 (보조금24) snapshots.

Snapshot shape: {"fetched_at": "YYYY-MM-DD",
                 "services": {서비스ID: {"list": {...}, "detail": {...}|None, "conditions": {...}|None}}}
"""
from __future__ import annotations

import gzip
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

BASE = "https://api.odcloud.kr/api/gov24/v3/"
ENDPOINTS = {"list": "serviceList", "detail": "serviceDetail", "conditions": "supportConditions"}
DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "snapshot.json.gz"


def _fetch_endpoint(name: str, service_key: str, per_page: int) -> list[dict]:
    rows: list[dict] = []
    page = 1
    while True:
        q = urllib.parse.urlencode({"serviceKey": service_key, "page": page, "perPage": per_page})
        with urllib.request.urlopen(BASE + name + "?" + q, timeout=60) as r:  # HTTPError propagates
            d = json.load(r)
        if "totalCount" not in d:
            raise RuntimeError(f"{name}: response without totalCount")
        batch = d.get("data") or []
        rows.extend(batch)
        total = int(d["totalCount"])
        if len(rows) >= total:
            break
        if not batch:
            raise RuntimeError(f"{name}: empty page {page} at {len(rows)}/{total} rows")
        page += 1
    ids = {r.get("서비스ID") for r in rows}
    if len(rows) != total or len(ids) != total:
        raise RuntimeError(f"{name}: {len(rows)} rows, {len(ids)} unique ids, totalCount {total}")
    return rows


# Only what the engine and checklist read.
KEEP = {
    "list": {"서비스ID", "서비스명", "소관기관명", "소관기관유형", "사용자구분", "신청기한", "신청방법", "전화문의",
             "접수기관", "조회수", "지원대상", "선정기준", "상세조회URL"},
    "detail": {"서비스ID", "구비서류", "문의처", "온라인신청사이트URL", "신청기한", "선정기준", "지원대상",
               "신청방법", "접수기관명"},
}


def slim(services: dict[str, dict]) -> dict[str, dict]:
    """Drop unused fields and empty condition cells (~300k nulls): 47MB -> a size fit for a git repo."""
    out = {}
    for sid, v in services.items():
        row = {slot: ({k: x for k, x in v[slot].items() if k in KEEP[slot]} if v.get(slot) else None)
               for slot in ("list", "detail")}
        if row["list"] and row["detail"]:  # readers try detail first; drop list copies of the same text
            row["list"] = {k: x for k, x in row["list"].items()
                           if k == "서비스ID" or k not in row["detail"] or row["detail"][k] != x}
        cond = v.get("conditions")
        row["conditions"] = ({k: x for k, x in cond.items() if k.startswith("JA") and x not in (None, "")}
                             if cond else None)
        out[sid] = row
    return out


def fetch_all(service_key: str, out_path: Path = DEFAULT_PATH, per_page: int = 1000) -> dict:
    services: dict[str, dict] = {}
    for slot, ep in ENDPOINTS.items():
        for row in _fetch_endpoint(ep, service_key, per_page):
            sid = row.get("서비스ID")
            if not sid:
                continue
            services.setdefault(sid, {"list": None, "detail": None, "conditions": None})[slot] = row
    # A service without a list row has no name/agency; drop it rather than half-render it.
    services = slim({k: v for k, v in services.items() if v["list"]})
    snap = {"fetched_at": date.today().isoformat(), "services": services}
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + ".tmp")
    tmp.write_bytes(_encode(snap, out_path))
    tmp.replace(out_path)  # no partial snapshot on failure
    return snap


def _encode(snap: dict, path: Path) -> bytes:
    raw = json.dumps(snap, ensure_ascii=False, sort_keys=True).encode("utf-8")
    # mtime=0 keeps the bytes identical when the data is, so an unchanged weekly refresh makes no commit.
    return gzip.compress(raw, compresslevel=9, mtime=0) if path.suffix == ".gz" else raw


def load_snapshot(path: Path = DEFAULT_PATH) -> dict:
    data = Path(path).read_bytes()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return json.loads(data.decode("utf-8"))


def snapshot_age_days(snap: dict, today: date) -> int:
    return (today - date.fromisoformat(snap["fetched_at"])).days


if __name__ == "__main__":
    # Key comes from the environment (see scripts/refresh_snapshot.sh), never argv.
    key = os.environ.get("GOV24_SERVICE_KEY")
    if not key:
        sys.exit("GOV24_SERVICE_KEY not set")
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    snap = fetch_all(key, out)
    print(json.dumps({"fetched_at": snap["fetched_at"], "services": len(snap["services"]),
                      "with_conditions": sum(1 for v in snap["services"].values() if v["conditions"])}))
