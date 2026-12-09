import unittest

from engine.checklist import _split_docs
from engine.match import _same_text


class RenderQualityTest(unittest.TestCase):
    def test_middle_dot_inside_a_name_does_not_split(self):
        self.assertEqual(_split_docs("개인정보의 수집·이용에 관한 동의서"), ["개인정보의 수집·이용에 관한 동의서"])

    def test_bullets_still_split(self):
        self.assertEqual(_split_docs("○ 신분증 ○ 신청서\n· 통장 사본"), ["신분증", "신청서", "통장 사본"])

    def test_repeated_prose_is_one_check(self):
        self.assertTrue(_same_text("15세~69세 구직자", "15세 ~69세 구직자"))
        self.assertFalse(_same_text("청년", "노인"))


if __name__ == "__main__":
    unittest.main()
