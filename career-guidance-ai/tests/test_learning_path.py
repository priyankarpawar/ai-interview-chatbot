import unittest

from ml.learning_path import _build_weekly_plan


class LearningPathTests(unittest.TestCase):
    def test_weekly_plan_chunks_missing_skills(self):
        missing = ["python", "sql", "flask", "docker"]
        plan = _build_weekly_plan(missing, total_weeks=2)

        self.assertEqual(len(plan), 2)
        self.assertEqual(plan[0]["week"], 1)
        self.assertEqual(plan[0]["focus_skills"], ["python", "sql"])
        self.assertEqual(plan[1]["focus_skills"], ["flask", "docker"])

    def test_weekly_plan_empty_when_no_missing_skills(self):
        plan = _build_weekly_plan([], total_weeks=4)
        self.assertEqual(plan, [])


if __name__ == "__main__":
    unittest.main()
