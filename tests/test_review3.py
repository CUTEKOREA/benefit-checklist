"""Regressions from the third Codex review (2026-12-10)."""
import unittest

from engine.checklist import _split_docs
from engine.match import _region_of, _sido_by_phone, judge, in_region
from engine.profile import Profile


class ReviewThreeTest(unittest.TestCase):
    def test_phone_placed_service_is_not_sold_as_province_wide(self):
        r = {"list": {"소관기관명": "재단법인고성교육재단", "소관기관유형": "지방출자_출연기관",
                      "전화문의": "(재)고성교육재단/0556702615"},
             "detail": {"지원대상": "관내 초중고학생"}, "conditions": {"JA0110": 7, "JA0111": 19}}
        p = Profile(age=17, sido="경남", sigungu="창원시")
        self.assertEqual(_region_of(r)[0], "경남")
        self.assertTrue(in_region(r, p))
        j = judge(r, p)
        self.assertEqual(j.verdict, "unknown")
        self.assertTrue(any(t.startswith("지역 확인") for t in j.text_checks))

    def test_dedupe_keeps_the_text_with_more_content(self):
        r = {"list": {"소관기관유형": "중앙행정기관"},
             "detail": {"지원대상": "청년         구직자", "선정기준": "청년구직자 또는 저소득층"}}
        self.assertTrue(any("저소득층" in t for t in judge(r, Profile()).text_checks))

    def test_middle_dot_between_documents_splits(self):
        self.assertEqual(_split_docs("학원비 납입 영수증·수강확인증·사업자등록증"),
                         ["학원비 납입 영수증", "수강확인증", "사업자등록증"])
        self.assertEqual(_split_docs("개인정보 수집·이용 동의서"), ["개인정보 수집·이용 동의서"])

    def test_seoul_number_without_hyphens(self):
        self.assertEqual(_sido_by_phone("02" + "12345678"), "서울")
        self.assertEqual(_sido_by_phone("0556702615"), "경남")


if __name__ == "__main__":
    unittest.main()


class ReviewFourTest(unittest.TestCase):
    def test_dot_inside_one_form_name_is_kept(self):
        for name in ("귀어업인·재촌비어업인 창업자금 및 주택마련지원 신청서", "예술인·노무제공자 출산전후급여등 신청서",
                     "시설입소·이용요청서", "요양비 지급청구서(인공호흡기·기침유발기)", "성희롱·성폭력 방지 등에 관한 서약서",
                     "「신혼부부·다자녀가정 전세자금 대출이자 지원사업」신청서", "학원설립·운영등록증"):
            self.assertEqual(_split_docs(name), [name])

    def test_dot_between_document_names_splits(self):
        self.assertEqual(_split_docs("성적증명서·입학증명서·재학증명서"), ["성적증명서", "입학증명서", "재학증명서"])
