"""python -m engine.cli candidates|checklist --profile P.json [--snapshot S] ..."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .checklist import _get, build_items, render_html, render_ics
from .deadline import parse_deadline
from .codes import FIELD_LABELS
from .match import VERDICT_ORDER, judge, judge_business, rank_questions
from .profile import Profile
from .snapshot import DEFAULT_PATH, load_snapshot, snapshot_age_days

STALE_DAYS = 14


def _run(profile_path: str, snapshot_path: str, today: date):
    profile = Profile.from_dict(json.loads(Path(profile_path).read_text(encoding="utf-8")))
    snap = load_snapshot(Path(snapshot_path))
    records = snap["services"]
    if profile.keywords:
        records = {k: r for k, r in records.items() if _mentions(r, profile.keywords)}
    judges = {"person": judge, "business": judge_business}
    judgements = {t: [judges[t](r, profile) for r in records.values()] for t in profile.tracks}
    age = snapshot_age_days(snap, today)
    meta = {"snapshot_date": snap["fetched_at"], "age_days": age, "stale": age > STALE_DAYS,
            "crisis": profile.crisis, "summary": profile.summary()}
    return profile, records, judgements, meta


TRACK_TITLE = {"person": "개인·가구용", "business": "법인·사업자용"}


def _mentions(record: dict, words: tuple[str, ...]) -> bool:
    text = " ".join(str((record.get(s) or {}).get(k) or "") for s in ("list", "detail")
                    for k in ("서비스명", "지원대상", "선정기준", "서비스목적요약", "지원내용"))
    return any(w in text for w in words)


def _candidates(records: dict, judgements: list, today: date, limit: int) -> dict:
    dl = {j.service_id: parse_deadline(_get(records[j.service_id], "신청기한")) for j in judgements}
    live = [j for j in judgements if j.verdict != "ineligible"]
    closed = [j for j in live if dl[j.service_id].status(today) == "closed"]
    live = [j for j in live if dl[j.service_id].status(today) != "closed"]
    live.sort(key=lambda j: (VERDICT_ORDER[j.verdict], -_views(records, j.service_id)))
    qs = rank_questions(live)
    return {
        "candidates": [{"service_id": j.service_id,
                        "name": (records[j.service_id].get("list") or {}).get("서비스명", ""),
                        "verdict": j.verdict, "missing": j.missing_fields,
                        "deadline_status": dl[j.service_id].status(today),
                        "due": dl[j.service_id].due.isoformat() if dl[j.service_id].due else None}
                       for j in live[:limit]],
        "closed_count": len(closed),  # deadline passed: left out of candidates
        "counts": {v: sum(1 for j in judgements if j.verdict == v) for v in VERDICT_ORDER},
        "questions": [{"field": f, "label": FIELD_LABELS.get(f, f)} for f in qs],
    }


def _views(records: dict, sid: str) -> int:
    try:
        return int((records[sid].get("list") or {}).get("조회수") or 0)
    except (TypeError, ValueError):
        return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="engine.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("candidates", "checklist"):
        p = sub.add_parser(name)
        p.add_argument("--profile", required=True)
        p.add_argument("--snapshot", default=str(DEFAULT_PATH))
        p.add_argument("--today", help="YYYY-MM-DD (tests)")
        if name == "candidates":
            p.add_argument("--limit", type=int, default=10)
        else:
            p.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    today = date.fromisoformat(a.today) if a.today else date.today()
    try:
        profile, records, judgements, meta = _run(a.profile, a.snapshot, today)
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        return 2

    if a.cmd == "candidates":
        per = {t: _candidates(records, js, today, a.limit) for t, js in judgements.items()}
        out = per[profile.tracks[0]] if len(per) == 1 else {"tracks": per}
        out |= {"applicant": profile.applicant, "snapshot_date": meta["snapshot_date"], "stale": meta["stale"],
                "crisis": meta["crisis"]}
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0

    sections = [(TRACK_TITLE[t] if len(judgements) > 1 else "", build_items(records, js, today))
                for t, js in judgements.items()]
    items = [i for _, its in sections for i in its]
    unique = list({i.service_id: i for i in items}.values())  # a service open to both shows once in the calendar
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "checklist.html").write_text(render_html(sections, meta, today), encoding="utf-8")
    (out_dir / "deadlines.ics").write_text(render_ics(unique, today), encoding="utf-8", newline="")
    print(json.dumps({"html": str(out_dir / "checklist.html"), "ics": str(out_dir / "deadlines.ics"),
                      "items": len(items),
                      "by_verdict": {v: sum(1 for i in items if i.verdict == v) for v in VERDICT_ORDER},
                      "snapshot_date": meta["snapshot_date"], "stale": meta["stale"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
