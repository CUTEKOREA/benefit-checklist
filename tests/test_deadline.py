import unittest
from datetime import date

from engine.deadline import parse_deadline

T = date(2026, 12, 9)


class TestDeadline(unittest.TestCase):
    def test_always_상시신청(self):
        self.assertEqual(parse_deadline("상시신청").kind, "always")

    def test_always_상시(self):
        self.assertEqual(parse_deadline("상시").kind, "always")

    def test_dates_2026_12_31_까지(self):
        d = parse_deadline("2026.12.31.까지")
        self.assertEqual(d.kind, "date")
        self.assertEqual(d.due, date(2026, 12, 31))

    def test_dates_2026_12_31(self):
        d = parse_deadline("2026-12-31")
        self.assertEqual(d.kind, "date")
        self.assertEqual(d.due, date(2026, 12, 31))

    def test_dates_2026년_12월_31일(self):
        d = parse_deadline("2026년 12월 31일")
        self.assertEqual(d.kind, "date")
        self.assertEqual(d.due, date(2026, 12, 31))

    def test_dates_range_through_end(self):
        d = parse_deadline("2026. 1. 1. ~ 2026. 12. 31.")
        self.assertEqual(d.kind, "date")
        self.assertEqual(d.due, date(2026, 12, 31))

    def test_unknown_예산_소진(self):
        d = parse_deadline("예산 소진 시까지")
        self.assertEqual(d.kind, "unknown")
        self.assertEqual(d.status(T), "unknown")

    def test_unknown_매년_3월(self):
        d = parse_deadline("매년 3월")
        self.assertEqual(d.kind, "unknown")
        self.assertEqual(d.status(T), "unknown")

    def test_unknown_none(self):
        d = parse_deadline(None)
        self.assertEqual(d.kind, "unknown")
        self.assertEqual(d.status(T), "unknown")

    def test_unknown_invalid_date(self):
        d = parse_deadline("2026.13.40")
        self.assertEqual(d.kind, "unknown")
        self.assertEqual(d.status(T), "unknown")

    def test_status(self):
        self.assertEqual(parse_deadline("2026-12-20").status(T), "soon")
        self.assertEqual(parse_deadline("2026-12-01").status(T), "closed")
        self.assertEqual(parse_deadline("2027-03-31").status(T), "open")

    def test_rollover(self):
        self.assertTrue(parse_deadline("매년 3월").rollover_risk(T))
        self.assertTrue(parse_deadline("2025-12-31").rollover_risk(T))
        self.assertFalse(parse_deadline("매년 3월").rollover_risk(date(2026, 6, 1)))

    def test_side_dates_are_not_the_deadline(self):
        d = parse_deadline("2026.11.01 ~ 2026.12.01 (결과발표: 2026.12.31)")
        self.assertEqual(d.due, date(2026, 12, 1))
        self.assertEqual(d.status(T), "closed")

    def test_ambiguous_dates_are_unknown(self):
        self.assertEqual(parse_deadline("2026.11.01 ~ 12.15").kind, "unknown")
        self.assertEqual(parse_deadline("1차 2026.03.01~2026.03.31, 2차 2026.09.01~2026.09.30").kind, "unknown")
        self.assertEqual(parse_deadline("결과 발표 2026.12.31").kind, "unknown")
        self.assertEqual(parse_deadline("2026.02.30").kind, "unknown")

    def test_real_multi_period_texts_are_unknown(self):
        for raw in ("(3분기) 2026.6.30.(화)~7.15.(수) / (4분기) 2026.8.31.(월)~9.15.(화)  ※ 예산 소진 ",
                    "(2026년 2학기) (1차) 2026년 5월 22일~6월 22일 (2차) 2026년 8월 12일~ 9월 9일"):
            self.assertEqual(parse_deadline(raw).kind, "unknown")
        for raw, due in (("2026.1.1.~2026.12.10.", date(2026, 12, 10)), ("2024-2-5 ~2024-3-6", date(2024, 3, 6)),
                         ("2026.2.2.~2026.11.30. (예산 소진 시 발급 마감)", date(2026, 11, 30))):
            self.assertEqual(parse_deadline(raw).due, due)