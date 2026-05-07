from decimal import Decimal
from types import SimpleNamespace
import unittest

from ml.recommendation import recommend_jobs_from_jobs


class RecommendationTests(unittest.TestCase):
    def _job(
        self,
        job_id: int,
        title: str,
        skills: str,
        exp: str,
        min_salary: str,
        max_salary: str,
        location: str = "Bengaluru",
        work_mode: str = "hybrid",
        company_type: str = "Product",
    ):
        return SimpleNamespace(
            id=job_id,
            job_title=title,
            required_skills=skills,
            experience_level=exp,
            min_salary=Decimal(min_salary),
            max_salary=Decimal(max_salary),
            location=location,
            work_mode=work_mode,
            company_type=company_type,
        )

    def test_ranking_respects_priority_and_tie_breakers(self):
        jobs = [
            self._job(1, "Backend Developer", "Python, Flask, SQL", "intermediate", "50000", "70000"),
            self._job(2, "Data Analyst", "Python, SQL, Power BI", "beginner", "55000", "75000"),
            self._job(3, "Backend Developer", "Python", "beginner", "45000", "50000"),
        ]

        result = recommend_jobs_from_jobs(
            student_skills="Python, SQL, Flask",
            student_experience_level="beginner",
            jobs=jobs,
            preferred_role="Backend Developer",
            limit=3,
        )

        recommendations = result["recommendations"]
        self.assertEqual(len(recommendations), 3)
        self.assertEqual(recommendations[0]["id"], 3)
        self.assertEqual(recommendations[1]["id"], 1)
        self.assertTrue(recommendations[0]["role_priority"])
        self.assertTrue(recommendations[1]["role_priority"])

    def test_preferences_influence_tie_breaker(self):
        jobs = [
            self._job(
                1,
                "Backend Developer",
                "Python, SQL",
                "beginner",
                "50000",
                "70000",
                location="Bengaluru",
                work_mode="hybrid",
                company_type="Product",
            ),
            self._job(
                2,
                "Backend Developer",
                "Python, SQL",
                "beginner",
                "50000",
                "70000",
                location="Mumbai",
                work_mode="onsite",
                company_type="Service",
            ),
        ]

        result = recommend_jobs_from_jobs(
            student_skills="Python, SQL",
            student_experience_level="beginner",
            jobs=jobs,
            preferred_role="Backend Developer",
            preferred_location="Bengaluru",
            preferred_work_mode="hybrid",
            preferred_company_type="Product",
            preferred_min_salary="60000",
            limit=2,
        )

        recommendations = result["recommendations"]
        self.assertEqual(recommendations[0]["id"], 1)
        self.assertGreater(recommendations[0]["preference_score"], recommendations[1]["preference_score"])

    def test_limit_is_applied(self):
        jobs = [
            self._job(1, "Backend Developer", "Python, SQL", "beginner", "40000", "60000"),
            self._job(2, "Data Analyst", "Python, SQL", "beginner", "42000", "62000"),
            self._job(3, "ML Engineer", "Python, SQL", "beginner", "45000", "65000"),
        ]

        result = recommend_jobs_from_jobs(
            student_skills="Python, SQL",
            student_experience_level="beginner",
            jobs=jobs,
            preferred_role="Backend Developer",
            limit=2,
        )

        self.assertEqual(len(result["recommendations"]), 2)

    def test_zero_match_returns_empty_recommendations(self):
        jobs = [
            self._job(1, "Backend Developer", "Python, SQL", "beginner", "40000", "60000"),
            self._job(2, "Data Analyst", "Power BI, Excel", "beginner", "42000", "62000"),
        ]

        result = recommend_jobs_from_jobs(
            student_skills="Java",
            student_experience_level="beginner",
            jobs=jobs,
            preferred_role="Backend Developer",
            limit=5,
        )

        self.assertEqual(result["recommendations"], [])


if __name__ == "__main__":
    unittest.main()
