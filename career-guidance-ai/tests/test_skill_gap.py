from types import SimpleNamespace
import unittest

from ml.skill_gap import analyze_skill_gap_from_jobs


class SkillGapTests(unittest.TestCase):
    def _job(self, job_id: int, title: str, required_skills: str):
        return SimpleNamespace(
            id=job_id,
            job_title=title,
            required_skills=required_skills,
            min_salary=0,
            max_salary=0,
            experience_level="beginner",
        )

    def test_exact_role_match_skill_gap(self):
        jobs = [
            self._job(1, "Data Analyst", "Python, SQL, Power BI"),
            self._job(2, "Data Analyst", "Python, SQL"),
            self._job(3, "Backend Developer", "Python, Flask, API"),
        ]

        result = analyze_skill_gap_from_jobs("Python, SQL", "Data Analyst", jobs)

        self.assertEqual(result["target_role"], "Data Analyst")
        self.assertEqual(result["resolution_mode"], "exact")
        self.assertEqual(result["matched_skills"], ["python", "sql"])
        self.assertEqual(result["missing_skills"], ["power bi"])
        self.assertEqual(result["readiness_score"], 0.67)

    def test_proficiency_parsing_and_weighted_readiness(self):
        jobs = [
            self._job(1, "Data Analyst", "Python, SQL, Power BI"),
        ]

        result = analyze_skill_gap_from_jobs("Python:advanced, SQL (intermediate)", "Data Analyst", jobs)

        self.assertEqual(result["current_skill_proficiency"]["python"], "advanced")
        self.assertEqual(result["current_skill_proficiency"]["sql"], "intermediate")
        self.assertGreater(result["proficiency_weighted_readiness"], 0.0)
        self.assertIn("proficiency_summary", result)

    def test_fuzzy_role_fallback_uses_count_then_alphabetical(self):
        jobs = [
            self._job(1, "Data Analyst", "Python, SQL"),
            self._job(2, "Data Analyst", "Python, Power BI"),
            self._job(3, "Data Engineer", "Python, SQL, Spark"),
        ]

        result = analyze_skill_gap_from_jobs("Python", "Data Analytics", jobs)

        self.assertEqual(result["resolution_mode"], "fuzzy")
        self.assertEqual(result["target_role"], "Data Analyst")

    def test_unknown_role_raises_error_when_no_overlap(self):
        jobs = [
            self._job(1, "Data Analyst", "Python, SQL"),
            self._job(2, "Backend Developer", "Python, Flask"),
        ]

        with self.assertRaises(ValueError):
            analyze_skill_gap_from_jobs("Python", "Civil Engineer", jobs)


if __name__ == "__main__":
    unittest.main()
