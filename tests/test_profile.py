import unittest

from engine.codes import CONDITION_MAP
from engine.profile import Profile


class TestProfile(unittest.TestCase):
    def test_from_dict_minimal(self):
        p = Profile.from_dict({"age": 45})
        self.assertEqual(p.age, 45)
        self.assertIsNone(p.sido)
        self.assertIsNone(p.household)
        self.assertFalse(p.crisis)

    def test_from_dict_rejects_unknown_income(self):
        with self.assertRaises(ValueError):
            Profile.from_dict({"income_band": "50%"})

    def test_from_dict_rejects_unknown_key(self):
        with self.assertRaises(ValueError):
            Profile.from_dict({"ssn": "x"})

    def test_sido_long_name_normalized(self):
        self.assertEqual(Profile.from_dict({"sido": "서울특별시"}).sido, "서울")

    def test_condition_map_fields_exist(self):
        names = set(Profile.__dataclass_fields__)
        self.assertTrue(all(f in names for f, _ in CONDITION_MAP.values()))

    def test_summary_is_coarse(self):
        s = Profile.from_dict({"age": 45, "sido": "서울", "sigungu": "강남구"}).summary()
        self.assertEqual(s, "서울 거주 40대")
        self.assertNotIn("강남", s)