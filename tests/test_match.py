import json
import unittest

from engine.match import _region_of, judge, rank_questions
from engine.profile import Profile
from tests._util import ROOT, load_snap, make_rec

P = Profile.from_dict


def _rec(conds, agency="보건복지부", kind="중앙행정기관", target=""):
    lst = {"서비스ID": "S", "서비스명": "s", "소관기관명": agency, "소관기관유형": kind, "지원대상": target, "선정기준": ""}
    return {"list": lst, "detail": None, "conditions": {"서비스ID": "S", **conds}}


class TestMatch(unittest.TestCase):
    def setUp(self):
        snap = load_snap()
        self.snap = snap
        self.rec = make_rec(snap)

    def test_age_out_of_range_is_ineligible(self):
        self.assertEqual(judge(self.rec("T007"), P({"age": 40})).verdict, "ineligible")

    def test_age_open_upper_bound(self):
        self.assertEqual(judge(self.rec("T007"), P({"age": 70})).verdict, "eligible")

    def test_missing_income_gives_unknown_and_field(self):
        j = judge(self.rec("T001"), P({"age": 29, "work": ["jobseeker"]}))
        self.assertEqual(j.verdict, "unknown")
        self.assertEqual(j.missing_fields, ["income_band"])

    def test_all_codes_match_with_text_criteria_is_eligible_with_checks(self):
        j = judge(self.rec("T001"), P({"age": 29, "work": ["jobseeker"], "income_band": "0-50"}))
        self.assertEqual(j.verdict, "eligible_with_checks")
        self.assertGreaterEqual(len(j.text_checks), 1)

    def test_or_within_group(self):
        self.assertEqual(judge(self.rec("T006"), P({"special": ["birth_adoption"]})).verdict, "eligible")

    def test_explicit_none_fails(self):
        self.assertEqual(judge(self.rec("T006"), P({"special": []})).verdict, "ineligible")

    def test_no_condition_record_is_unknown(self):
        j = judge(self.rec("T002"), P({"age": 40, "income_band": "0-50"}))
        self.assertEqual(j.verdict, "unknown")
        self.assertTrue(j.text_checks)

    def test_only_ignored_codes_is_unknown(self):
        self.assertEqual(judge(self.rec("T009"), P({"age": 40})).verdict, "unknown")

    def test_corporate_only_is_not_eligible(self):
        j = judge(self.rec("T008"), P({"age": 40, "work": ["self_employed"]}))
        self.assertEqual(j.verdict, "unknown")
        self.assertTrue(any("법인" in t for t in j.text_checks))

    def test_seoul_user_excludes_busan_service(self):
        self.assertEqual(judge(self.rec("T004"), P({"sido": "서울", "work": ["self_employed"]})).verdict, "ineligible")

    def test_seoul_user_gets_seoul_service(self):
        self.assertEqual(judge(self.rec("T003"), P({"sido": "서울", "work": ["self_employed"]})).verdict, "eligible")

    def test_sido_only_user_excludes_other_gu_service(self):
        self.assertEqual(judge(self.rec("T005"), P({"sido": "서울", "household": ["multi_child"]})).verdict, "ineligible")

    def test_same_gu_user_gets_gu_service(self):
        j = judge(self.rec("T005"), P({"sido": "서울특별시", "sigungu": "강남구", "household": ["multi_child"]}))
        self.assertEqual(j.verdict, "eligible")

    def test_no_sido_local_service_asks_region(self):
        j = judge(self.rec("T003"), P({"work": ["self_employed"]}))
        self.assertEqual(j.verdict, "unknown")
        self.assertIn("sido", j.missing_fields)

    def test_rank_questions_top3_by_frequency(self):
        js = [judge(r, P({"age": 29})) for r in self.snap["services"].values()]
        qs = rank_questions(js)
        self.assertEqual(qs, ["work", "sido", "household"])

    def test_age_only_profile_still_yields_candidates(self):
        js = [judge(r, P({"age": 45})) for r in self.snap["services"].values()]
        self.assertGreaterEqual(sum(j.verdict != "ineligible" for j in js), 1)
        self.assertTrue(rank_questions(js))

    def test_unmapped_flagged_code_blocks_eligible(self):
        j = judge(_rec({"JA0110": 20, "JA0111": 40, "JA9999": "Y"}), P({"age": 30}))
        self.assertEqual(j.verdict, "unknown")
        self.assertTrue(any("JA9999" in t for t in j.text_checks))

    def test_prose_target_kept_even_with_codes(self):
        j = judge(_rec({"JA0110": 20, "JA0111": 40}, target="해당 시 1년 이상 거주"), P({"age": 30}))
        self.assertEqual(j.verdict, "eligible_with_checks")
        self.assertIn("해당 시 1년 이상 거주", j.text_checks)

    def test_age_range_straddling_limit_is_unknown(self):
        r = _rec({"JA0110": 45, "JA0111": 0})
        self.assertEqual(judge(r, P({"age_range": [40, 49]})).missing_fields, ["age"])
        self.assertEqual(judge(r, P({"age_range": [50, 59]})).verdict, "eligible")
        self.assertEqual(judge(r, P({"age_range": [30, 39]})).verdict, "ineligible")

    def test_unrecognised_agency_is_not_nationwide(self):
        for agency, kind in (("부산시", "광역시도"), ("어딘가 재단", "기타")):
            self.assertNotEqual(
                judge(_rec({"JA0110": 20, "JA0111": 40}, agency, kind), P({"age": 30, "sido": "서울"})).verdict,
                "eligible",
            )

    def test_or_across_fields_in_group(self):
        self.assertEqual(
            judge(_rec({"JA0302": "Y", "JA0326": "Y"}), P({"special": [], "work": ["employee"]})).verdict,
            "eligible",
        )

    def test_every_code_flagged_means_no_constraint(self):
        j = judge(
            _rec({"JA0101": "Y", "JA0102": "Y", **{f"JA020{i}": "Y" for i in range(1, 6)}, "JA0110": 0, "JA0111": 120}),
            P({}),
        )
        self.assertEqual(j.verdict, "unknown")
        self.assertEqual(j.missing_fields, [])
        self.assertNotIn("age", j.missing_fields)

    def test_none_applies_code(self):
        r = _rec({"JA0322": "Y", "JA0328": "Y", "JA0110": 19, "JA0111": 120})
        plain = {"age": 30, "special": [], "children_stages": [], "work": []}
        self.assertEqual(judge(r, P(plain)).verdict, "eligible")
        self.assertEqual(judge(r, P({**plain, "special": ["disabled"]})).verdict, "eligible")
        j = judge(r, P({**plain, "special": ["pregnant"]}))
        self.assertEqual(j.verdict, "unknown")
        self.assertTrue(any(t.startswith("대상 확인") for t in j.text_checks))
        self.assertEqual(judge(r, P({"age": 30})).missing_fields, ["children_stages", "special", "work"])
        self.assertEqual(judge(_rec({"JA0328": "Y"}), P(plain)).verdict, "ineligible")

    def test_real_sample_2026_12_10(self):
        S = json.loads((ROOT / "fixtures" / "real_sample.json").read_text(encoding="utf-8"))["services"]
        p = P({"age": 29, "sido": "서울", "sigungu": "강남구", "gender": "male", "income_band": "0-50",
               "household": ["single", "no_home"], "children_stages": [], "work": ["jobseeker"], "special": []})
        v = {sid: judge(r, p).verdict for sid, r in S.items()}
        self.assertEqual(v["149200000026"], "eligible_with_checks")
        self.assertEqual(v["611000000170"], "eligible_with_checks")
        self.assertEqual(v["119200000008"], "ineligible")
        self.assertEqual(v["325000000101"], "ineligible")
        self.assertNotEqual(v["135200005031"], "eligible")
        p2 = P({"age": 29, "sido": "서울", "income_band": "0-50", "household": ["single"], "children_stages": [],
                "work": ["jobseeker"], "special": []})
        self.assertEqual(judge(S["611000000170"], p2).verdict, "ineligible")

    def test_agency_placement_real_names(self):
        lst = lambda name, kind: {"list": {"소관기관명": name, "소관기관유형": kind}}
        self.assertEqual(_region_of(lst("부산교통공사", "지방공기업")), ("부산", None))
        self.assertEqual(_region_of(lst("서울특별시서대문구도시관리공단", "지방공기업")), ("서울", "서대문구"))
        self.assertEqual(_region_of(lst("용산구시설관리공단", "지방공기업")), ("서울", "용산구"))
        self.assertEqual(_region_of(lst("(재)오산문화재단", "지방출자_출연기관")), ("경기", "오산시"))
        self.assertEqual(_region_of(lst("중구시설관리공단", "지방공기업")), (None, None))
        self.assertEqual(_region_of(lst("전남광주통합특별시 목포시", "시군구")), ("전남광주", "목포시"))

    def test_sido_wide_agency_reaches_district_user(self):
        r = _rec({"JA0110": 20, "JA0111": 40}, agency="부산교통공사", kind="지방공기업")
        self.assertEqual(
            judge(r, P({"age": 30, "sido": "부산", "sigungu": "해운대구"})).verdict,
            "eligible",
        )

    def test_gwangju_and_jeonnam_are_one_region(self):
        self.assertEqual(P({"sido": "광주"}).sido, P({"sido": "전라남도"}).sido)
        self.assertEqual(P({"sido": "광주"}).sido, "전남광주")

    def test_codex_region_regressions(self):
        lst = lambda name, kind: {"list": {"소관기관명": name, "소관기관유형": kind}}
        self.assertEqual(_region_of(lst("부산진구장학회", "지방출자_출연기관")), ("부산", "부산진구"))
        self.assertEqual(_region_of(lst("세종문화회관", "지방출자_출연기관")), (None, None))
        self.assertEqual(_region_of(lst("세종특별자치시인재육성평생교육진흥원", "지방출자_출연기관"))[0], "세종")
        self.assertIsNone(_region_of(lst("인천국제공항공사", "공공기관")))

    def test_phone_area_code_places_unnamed_agency(self):
        from engine.match import PHONE_ONLY  # district scope unknown; judge adds a region check
        rec = lambda name, phone: {"list": {"소관기관명": name, "소관기관유형": "지방출자_출연기관", "전화문의": phone}}
        self.assertEqual(_region_of(rec("재단법인세종문화회관", "안전관리팀/02-399-1086")), ("서울", PHONE_ONLY))
        self.assertEqual(_region_of(rec("남도장학회", "사무국/061-286-3427")), ("전남광주", PHONE_ONLY))
        self.assertEqual(_region_of(rec("재단법인고성교육재단", "(재)고성교육재단/0556702615")), ("경남", PHONE_ONLY))
        self.assertEqual(_region_of(rec("(재)녹색에너지연구원", "센터/061-331-9325||센터/070-4169-1654")), ("전남광주", PHONE_ONLY))
        self.assertEqual(_region_of(rec("어느재단", "02-111-2222||051-111-2222")), (None, None))
        self.assertEqual(_region_of(rec("광주도시관리공사", "070-8830-3489")), ("경기", "광주시"))