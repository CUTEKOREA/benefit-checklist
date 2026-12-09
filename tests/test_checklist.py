import re
import hashlib
import unittest
from datetime import date

from engine.checklist import (
    BRIEF_MAX,
    CRISIS_NOTICE,
    DETAIL_MAX,
    FINAL_CHECK,
    SCAM_WARNING,
    ChecklistItem,
    build_items,
    render_html,
    render_ics,
)
from engine.deadline import parse_deadline
from engine.match import Judgement, judge
from engine.profile import Profile
from tests._util import load_snap

T = date(2026, 12, 9)


def _items(snap, prof):
    p = Profile.from_dict(prof)
    return build_items(snap["services"], [judge(r, p) for r in snap["services"].values()], T)


def _meta(**kw):
    return {"snapshot_date": "2026-12-01", "stale": False, "crisis": False, "summary": "서울 거주 40대"} | kw


def _item(**kw):
    base = dict(service_id="X1", name="n", agency="a", verdict="eligible",
                deadline=parse_deadline("2026-12-20"), apply_url="", phone="")
    base.update(kw)
    return ChecklistItem(**base)


class TestChecklist(unittest.TestCase):
    def setUp(self):
        self.snap = load_snap()

    def test_html_escapes_service_text(self):
        html = render_html(_items(self.snap, {"age": 45}), _meta(), T)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<b>원문</b>", html)

    def test_html_has_fixed_notices(self):
        html = render_html(_items(self.snap, {"age": 45}), _meta(), T)
        self.assertIn(FINAL_CHECK, html)
        self.assertIn(SCAM_WARNING, html)
        self.assertIn("자료 기준일: 2026-12-01", html)

    def test_crisis_notice_first(self):
        html = render_html(_items(self.snap, {"age": 45}), _meta(crisis=True), T)
        self.assertLess(html.index(CRISIS_NOTICE), html.index('class="item'))

    def test_stale_warning(self):
        self.assertIn("제도 자료가 20일 지났습니다", render_html([], _meta(stale=True, age_days=20), T))

    def test_ics_only_dated_open_items(self):
        items = _items(self.snap, {"age": 29, "work": ["jobseeker"], "income_band": "0-50", "household": ["multi_child"]})
        ics = render_ics(items, T)
        self.assertEqual(
            ics.count("BEGIN:VEVENT"),
            sum(1 for i in items if i.deadline.kind == "date" and i.deadline.status(T) != "closed"),
        )
        uid = hashlib.sha1(b"T001").hexdigest()[:20]
        self.assertIn(f"UID:{uid}@benefit-checklist", ics)
        self.assertNotIn("T006", ics)

    def test_ics_valid_lines(self):
        items = _items(self.snap, {"age": 45, "household": ["multi_child"], "income_band": "0-50"})
        ics = render_ics(items, T)
        self.assertTrue(ics.startswith("BEGIN:VCALENDAR\r\n"))
        self.assertIn("DTSTART;VALUE=DATE:20261231", ics)
        self.assertNotIn("\n", ics.replace("\r\n", ""))

    def test_order_soon_before_always(self):
        items = _items(self.snap, {"age": 29, "work": ["jobseeker"], "income_band": "0-50"})
        st = [i.deadline.status(T) for i in items]
        self.assertLess(st.index("soon"), st.index("always"))
        self.assertTrue(all(i.verdict != "ineligible" for i in items))

    def test_link_only_http_schemes(self):
        html = render_html([_item(apply_url="javascript:alert(1)")], _meta(), T)
        self.assertEqual([h for h in re.findall(r'href="([^"]*)"', html) if not h.startswith("#s-")], [])  # only in-page anchors
        self.assertIn("javascript:alert(1)", html)
        self.assertIn(
            'href="https://www.gov.kr/x"',
            render_html([_item(apply_url="https://www.gov.kr/x")], _meta(), T),
        )

    def test_ics_no_injection_and_folded(self):
        ics = render_ics([_item(service_id="X\r\nATTACH:evil", name="가" * 60 + "\r중간")], T)
        lines = ics.split("\r\n")
        self.assertFalse(any(l.startswith("ATTACH") for l in lines))
        self.assertNotIn("\r", ics.replace("\r\n", ""))
        self.assertTrue(all(len(l.encode("utf-8")) <= 75 for l in lines))
        unfolded = ics.replace("\r\n ", "")
        self.assertIn("가" * 60 + "\\n중간", unfolded)

    def test_sort_by_due_before_verdict(self):
        recs = {"A": {"list": {"서비스명": "A", "신청기한": "2026-12-20"}},
                "B": {"list": {"서비스명": "B", "신청기한": "2026-12-10"}}}
        items = build_items(recs, [Judgement("A", "eligible"), Judgement("B", "unknown")], T)
        self.assertEqual([i.service_id for i in items], ["B", "A"])

    def test_long_lists_are_capped(self):
        items = [_item(service_id=f"E{n}", name=f"해당{n}") for n in range(DETAIL_MAX + 5)]
        items += [_item(service_id=f"U{n}", name=f"모름{n}", verdict="unknown") for n in range(BRIEF_MAX + 10)]
        html = render_html(items, _meta(), T)
        self.assertEqual(html.count('<section class="item'), DETAIL_MAX)
        self.assertIn(f"더 볼 만한 제도 {5 + BRIEF_MAX + 10}건", html)
        self.assertIn("외 15건은 보조금24", html)
        self.assertIn("모름0", html)
        self.assertNotIn("모름59", html)