from decimal import Decimal
from types import SimpleNamespace
import unittest

from ml.interview_prep import generate_interview_prep_from_jobs


class InterviewPrepTests(unittest.TestCase):
    def _job(self, job_id: int, title: str, skills: str):
        return SimpleNamespace(
            id=job_id,
            job_title=title,
            required_skills=skills,
            min_salary=Decimal("40000"),
            max_salary=Decimal("60000"),
            experience_level="beginner",
        )

    def test_interview_prep_uses_target_role_and_questions(self):
        jobs = [
            self._job(1, "Backend Developer", "Python, SQL, Flask"),
            self._job(2, "Backend Developer", "Python, SQL"),
            self._job(3, "Data Analyst", "Python, SQL, Power BI"),
        ]

        result = generate_interview_prep_from_jobs(
            requested_role="Backend Developer",
            student_skills="Python, SQL",
            jobs=jobs,
            limit=8,
        )

        self.assertEqual(result["target_role"], "Backend Developer")
        self.assertIn("flask", result["missing_skills"])
        self.assertGreater(result["question_count"], 0)
        self.assertLessEqual(result["question_count"], 8)

    def test_interview_prep_rejects_empty_job_pool(self):
        with self.assertRaises(ValueError):
            generate_interview_prep_from_jobs(
                requested_role="Backend Developer",
                student_skills="Python",
                jobs=[],
            )


if __name__ == "__main__":
    unittest.main()
