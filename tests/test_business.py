import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from engine.cli import main
from engine.match import judge, judge_business
from engine.profile import Profile


def rec(sid, users, codes=(), agency="해양수산부", kind="중앙행정기관", target="", deadline="수시", name=None):
    lst = {"서비스ID": sid, "서비스명": name or f"서비스 {sid}", "소관기관명": agency, "소관기관유형": kind,
           "사용자구분": users, "신청기한": deadline, "상세조회URL": f"https://www.gov.kr/x/{sid}", "조회수": 10}
    return {"list": lst, "detail": {"서비스ID": sid, "지원대상": target, "신청기한": deadline},
            "conditions": {c: "Y" for c in codes}}


BIZ = {"applicant": "business", "org_type": "large", "industry": "agri_fish", "business_sido": "서울"}


def biz(**kw):
    return Profile.from_dict(BIZ | kw)


class JudgeBusinessTest(unittest.TestCase):
    def test_person_only_service_is_out(self):
        j = judge_business(rec("A", "개인", ("JA2101",)), biz())
        self.assertEqual((j.verdict, j.failed), ("ineligible", ["개인·가구 대상"]))

    def test_sme_tag_without_sme_text_is_open_to_a_large_company(self):
        # 원양어업 경영자금: tagged 중소기업, text only asks for an 원양어업 licence.
        j = judge_business(rec("A", "개인||법인/시설/단체", ("JA2101", "JA2202"), target="원양어업허가를 받은 자"), biz())
        self.assertEqual(j.verdict, "eligible_with_checks")
        self.assertTrue(any(t.startswith("규모 확인") for t in j.text_checks))

    def test_sme_text_keeps_a_large_company_unknown(self):
        j = judge_business(rec("A", "법인/시설/단체", ("JA2101",), target="중소기업기본법에 따른 중소기업"), biz())
        self.assertEqual(j.verdict, "unknown")

    def test_code_mismatch_is_a_check_not_a_rejection(self):
        j = judge_business(rec("A", "개인||법인/시설/단체", ("JA2103", "JA2299"), target="수산물 수출 관련 단체"), biz())
        self.assertEqual(j.verdict, "unknown")
        self.assertTrue(any(t.startswith("규모·형태 확인") for t in j.text_checks))
        self.assertTrue(any(t.startswith("업종 확인") for t in j.text_checks))

    def test_small_business_only(self):
        r = rec("A", "소상공인", ())
        self.assertEqual(judge_business(r, biz()).failed, ["소상공인 대상"])
        self.assertEqual(judge_business(r, biz(org_type="sme")).verdict, "unknown")

    def test_business_region_and_fallback(self):
        r = rec("A", "법인/시설/단체", ("JA2101",), agency="부산광역시", kind="지방자치단체")
        self.assertEqual(judge_business(r, biz()).failed, ["지역"])
        self.assertNotEqual(judge_business(r, biz(business_sido="부산")).verdict, "ineligible")
        no_site = Profile.from_dict({"applicant": "business", "org_type": "sme", "sido": "부산"})
        self.assertNotEqual(judge_business(r, no_site).verdict, "ineligible")  # falls back to sido

    def test_business_sigungu_without_business_sido(self):
        # Codex review: only the sido falls back to residence; the stated business district must win.
        r = rec("A", "법인/시설/단체", ("JA2101",), agency="서울특별시 종로구", kind="지방자치단체")
        p = Profile.from_dict({"applicant": "business", "org_type": "sme", "sido": "서울", "sigungu": "강동구",
                               "business_sigungu": "종로구"})
        self.assertNotEqual(judge_business(r, p).verdict, "ineligible")

    def test_size_check_without_prose_is_not_plain_eligible(self):
        # Codex review: a 규모 확인 line must keep the verdict at eligible_with_checks.
        j = judge_business(rec("A", "법인/시설/단체", ("JA2101",)), Profile.from_dict({"applicant": "business",
                                                                                 "org_type": "large"}))
        self.assertEqual(j.verdict, "eligible_with_checks")

    def test_missing_org_type_is_asked(self):
        p = Profile.from_dict({"applicant": "business", "business_sido": "서울"})
        j = judge_business(rec("A", "법인/시설/단체", ("JA2101", "JA2202")), p)
        self.assertEqual(j.verdict, "unknown")
        self.assertEqual(j.missing_fields, ["industry", "org_type"])

    def test_person_judge_unchanged_for_corporate_only(self):
        self.assertEqual(judge(rec("A", "법인/시설/단체"), Profile()).verdict, "ineligible")


class ProfileBusinessTest(unittest.TestCase):
    def test_defaults_to_person(self):
        self.assertEqual(Profile.from_dict({}).tracks, ("person",))
        self.assertEqual(biz(applicant="both").tracks, ("person", "business"))

    def test_rejects_bad_values(self):
        for bad in ({"applicant": "company"}, {"org_type": "huge"}, {"industry": "fishing"},
                    {"business_sido": "나라"}, {"keywords": "수산"}):
            with self.assertRaises(ValueError):
                Profile.from_dict(bad)


class CliBothTracksTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        d = Path(self.td.name)
        services = {
            "P1": rec("P1", "개인", name="어업인 개인 수당", deadline="2026.12.30.까지"),
            "B1": rec("B1", "법인/시설/단체", ("JA2101", "JA2202"), name="원양 법인 자금", deadline="2026.12.30.까지"),
            "X1": rec("X1", "개인||법인/시설/단체", name="수산 공통 지원", deadline="2026.12.30.까지"),
            "N1": rec("N1", "법인/시설/단체", name="정보통신 바우처"),
        }
        self.snap = d / "s.json"
        self.snap.write_text(json.dumps({"fetched_at": "2026-12-09", "services": services}, ensure_ascii=False),
                             encoding="utf-8")
        self.prof = d / "p.json"
        self.prof.write_text(json.dumps(BIZ | {"applicant": "both", "keywords": ["수산", "원양", "어업"]},
                                        ensure_ascii=False), encoding="utf-8")
        self.out = d / "out"

    def tearDown(self):
        self.td.cleanup()

    def _main(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main([*args, "--profile", str(self.prof), "--snapshot", str(self.snap), "--today", "2026-12-10"])
        return rc, buf.getvalue()

    def test_candidates_split_by_track_and_keyword(self):
        rc, out = self._main("candidates")
        self.assertEqual(rc, 0)
        data = json.loads(out)
        names = {t: {c["name"] for c in v["candidates"]} for t, v in data["tracks"].items()}
        self.assertEqual(names["person"], {"어업인 개인 수당", "수산 공통 지원"})
        self.assertEqual(names["business"], {"원양 법인 자금", "수산 공통 지원"})  # 정보통신 바우처 has no keyword

    def test_checklist_has_two_sections_and_one_calendar_entry_per_service(self):
        rc, _ = self._main("checklist", "--out", str(self.out))
        self.assertEqual(rc, 0)
        html = (self.out / "checklist.html").read_text(encoding="utf-8")
        self.assertIn("개인·가구용", html)
        self.assertIn("법인·사업자용", html)
        ics = (self.out / "deadlines.ics").read_text(encoding="utf-8")
        self.assertEqual(ics.count("BEGIN:VEVENT"), 3)  # P1, B1, X1 once each


if __name__ == "__main__":
    unittest.main()
