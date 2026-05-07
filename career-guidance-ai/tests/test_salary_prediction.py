from decimal import Decimal
from types import SimpleNamespace
import unittest

from ml.salary_prediction import predict_salary_from_jobs


class SalaryPredictionTests(unittest.TestCase):
    def _job(self, job_id: int, title: str, skills: str, exp: str, min_salary: str, max_salary: str):
        return SimpleNamespace(
            id=job_id,
            job_title=title,
            required_skills=skills,
            experience_level=exp,
            min_salary=Decimal(min_salary),
            max_salary=Decimal(max_salary),
        )

    def test_regression_path_when_enough_rows(self):
        jobs = [
            self._job(1, "Data Analyst", "Python, SQL", "beginner", "30000", "40000"),
            self._job(2, "Data Analyst", "Python, SQL, Power BI", "intermediate", "40000", "55000"),
            self._job(3, "Backend Developer", "Python, Flask, SQL", "beginner", "35000", "50000"),
            self._job(4, "Backend Developer", "Python, Flask, SQL, Docker", "intermediate", "50000", "70000"),
            self._job(5, "ML Engineer", "Python, Machine Learning, SQL", "advanced", "70000", "100000"),
            self._job(6, "Data Scientist", "Python, Machine Learning, Statistics, SQL", "advanced", "80000", "120000"),
        ]

        result = predict_salary_from_jobs(
            student_skills="Python, SQL, Flask",
            student_experience_level="intermediate",
            preferred_role="Backend Developer",
            jobs=jobs,
        )

        self.assertEqual(result["source"], "regression")
        self.assertGreaterEqual(result["predicted_min"], 0)
        self.assertGreaterEqual(result["predicted_max"], result["predicted_min"])
        self.assertIn("confidence_score", result)
        self.assertIn("confidence_label", result)
        self.assertIn("confidence_band", result)
        self.assertIn("feature_influence", result)

    def test_fallback_role_median_when_rows_are_sparse(self):
        jobs = [
            self._job(1, "Backend Developer", "Python, SQL", "beginner", "40000", "60000"),
            self._job(2, "Backend Developer", "Python, Flask, SQL", "intermediate", "50000", "70000"),
        ]

        result = predict_salary_from_jobs(
            student_skills="Python, SQL",
            student_experience_level="beginner",
            preferred_role="Backend Developer",
            jobs=jobs,
        )

        self.assertEqual(result["source"], "fallback_role_median")
        self.assertEqual(result["predicted_min"], 45000.0)
        self.assertEqual(result["predicted_max"], 65000.0)

    def test_no_jobs_raises_error(self):
        with self.assertRaises(ValueError):
            predict_salary_from_jobs(
                student_skills="Python",
                student_experience_level="beginner",
                preferred_role="Backend Developer",
                jobs=[],
            )


if __name__ == "__main__":
    unittest.main()
