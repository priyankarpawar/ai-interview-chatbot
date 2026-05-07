import importlib.util
import os
from pathlib import Path
import re
import tempfile
import unittest

from extensions import db
from models.application_model import JobApplication
from models.application_timeline_model import ApplicationTimelineEvent
from models.audit_log_model import AuditLog
from models.email_queue_model import EmailQueueItem
from models.job_model import Job
from models.student_model import StudentProfile
from models.user_model import User


ROOT_DIR = Path(__file__).resolve().parents[1]
APP_FILE = ROOT_DIR / "app.py"
os.environ["CAREER_GUIDANCE_AUTO_CREATE_APP"] = "0"


def _load_app_module():
    spec = importlib.util.spec_from_file_location("career_guidance_app_admin_test", APP_FILE)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load app module for tests")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


APP_MODULE = _load_app_module()


class AdminEnhancementsTests(unittest.TestCase):
    def setUp(self):
        handle = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        handle.close()
        self.db_path = handle.name
        db_uri = f"sqlite:///{Path(self.db_path).as_posix()}"

        class TestConfig:
            TESTING = True
            SECRET_KEY = "test-secret"
            SQLALCHEMY_DATABASE_URI = db_uri
            SQLALCHEMY_TRACK_MODIFICATIONS = False
            CSRF_ENABLED = False
            LOGIN_RATE_LIMIT_ATTEMPTS = 1000
            LOGIN_LOCKOUT_THRESHOLD = 1000
            MAIL_ENABLED = False
            ADMIN_NOTIFICATION_EMAIL = "admin@example.com"
            EMAIL_QUEUE_AUTORUN = False

        self.app = APP_MODULE.create_app(TestConfig)
        self.client = self.app.test_client()

        with self.app.app_context():
            db.drop_all()
            db.create_all()
            self.student_user_id = self._create_user("student@example.com", "student")
            self.admin_user_id = self._create_user("admin@example.com", "admin")
            self._create_profile(self.student_user_id)

            self.jobs = []
            for idx in range(1, 13):
                job = self._add_job(
                    title=f"Data Role {idx}",
                    skills="Python, SQL",
                    min_salary=40000 + idx * 100,
                    max_salary=60000 + idx * 100,
                )
                self.jobs.append(job)

            db.session.flush()
            self.application_id = self._add_application(self.jobs[0].id, self.student_user_id).id
            db.session.add(
                EmailQueueItem(
                    to_email="admin@example.com",
                    subject="Queue Test",
                    body="Queue test body",
                    status="pending",
                )
            )
            db.session.commit()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def _create_user(self, email: str, role: str) -> int:
        user = User(name=email.split("@")[0], email=email, role=role)
        user.set_password("Password@123")
        db.session.add(user)
        db.session.flush()
        return user.id

    def _create_profile(self, user_id: int) -> None:
        db.session.add(
            StudentProfile(
                user_id=user_id,
                education="B.Tech",
                branch="Computer Science",
                skills="Python, SQL",
                interests="Backend",
                experience_level="beginner",
                preferred_role="Data Analyst",
                preferred_location="Bengaluru",
                preferred_work_mode="hybrid",
                preferred_company_type="Product",
                preferred_min_salary=45000,
            )
        )
        db.session.flush()

    def _add_job(self, title: str, skills: str, min_salary: int, max_salary: int) -> Job:
        job = Job(
            job_title=title,
            required_skills=skills,
            min_salary=min_salary,
            max_salary=max_salary,
            experience_level="beginner",
            location="Bengaluru",
            work_mode="hybrid",
            company_type="Product",
        )
        db.session.add(job)
        db.session.flush()
        return job

    def _add_application(self, job_id: int, student_id: int) -> JobApplication:
        application = JobApplication(job_id=job_id, student_id=student_id, status="applied")
        db.session.add(application)
        db.session.flush()
        return application

    def _login(self, email: str, password: str = "Password@123"):
        response = self.client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)

    def test_admin_jobs_page_supports_search_and_pagination(self):
        self._login("admin@example.com")

        response = self.client.get("/admin/jobs?job_q=Role 1&per_page=5&job_page=1")
        self.assertEqual(response.status_code, 200)

        html = response.get_data(as_text=True)
        self.assertIn("Existing Job Roles", html)
        self.assertIn("Page 1 of", html)
        self.assertIn("Data Role 1", html)

    def test_admin_can_update_application_status_with_pipeline_fields(self):
        self._login("admin@example.com")

        reviewed = self.client.post(
            f"/admin/applications/{self.application_id}/status",
            data={
                "status": "reviewed",
                "admin_notes": "Profile checked",
                "interview_at": "",
                "rejected_reason": "",
            },
            follow_redirects=False,
        )
        self.assertEqual(reviewed.status_code, 302)

        shortlisted = self.client.post(
            f"/admin/applications/{self.application_id}/status",
            data={
                "status": "shortlisted",
                "admin_notes": "Good project portfolio",
                "interview_at": "2026-05-10T10:30",
                "rejected_reason": "",
            },
            follow_redirects=False,
        )
        self.assertEqual(shortlisted.status_code, 302)

        with self.app.app_context():
            application = db.session.get(JobApplication, self.application_id)
            self.assertEqual(application.status, "shortlisted")
            self.assertEqual(application.admin_notes, "Good project portfolio")
            self.assertIsNotNone(application.interview_at)

            timeline = db.session.query(ApplicationTimelineEvent).filter_by(application_id=self.application_id).all()
            self.assertGreaterEqual(len(timeline), 2)

            audit_count = db.session.query(AuditLog).filter(AuditLog.action == "admin.application.update").count()
            self.assertGreaterEqual(audit_count, 1)

    def test_strict_status_transition_rejects_skip(self):
        self._login("admin@example.com")

        response = self.client.post(
            f"/admin/applications/{self.application_id}/status",
            headers={"Accept": "application/json"},
            json={"status": "shortlisted"},
        )
        self.assertEqual(response.status_code, 400)
        payload = response.get_json()
        self.assertEqual(payload["status"], "error")
        self.assertIn("Invalid status transition", payload["message"])

    def test_student_cannot_update_application_status(self):
        self._login("student@example.com")

        response = self.client.post(
            f"/admin/applications/{self.application_id}/status",
            data={"status": "shortlisted"},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/student/dashboard", response.headers.get("Location", ""))

    def test_export_reports_csv_and_pdf(self):
        self._login("admin@example.com")

        jobs_csv = self.client.get("/admin/reports/jobs.csv")
        self.assertEqual(jobs_csv.status_code, 200)
        self.assertIn("text/csv", jobs_csv.headers.get("Content-Type", ""))
        self.assertIn("job_title", jobs_csv.get_data(as_text=True))
        self.assertIn("work_mode", jobs_csv.get_data(as_text=True))

        applications_csv = self.client.get("/admin/reports/applications.csv")
        self.assertEqual(applications_csv.status_code, 200)
        self.assertIn("text/csv", applications_csv.headers.get("Content-Type", ""))
        self.assertIn("student@example.com", applications_csv.get_data(as_text=True))
        self.assertIn("admin_notes", applications_csv.get_data(as_text=True))

        applications_pdf = self.client.get("/admin/reports/applications.pdf")
        self.assertEqual(applications_pdf.status_code, 200)
        self.assertIn("application/pdf", applications_pdf.headers.get("Content-Type", ""))
        self.assertTrue(applications_pdf.data.startswith(b"%PDF"))

    def test_export_audit_logs_csv(self):
        self._login("admin@example.com")

        response = self.client.get("/admin/reports/audit-logs.csv")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response.headers.get("Content-Type", ""))

        csv_text = response.get_data(as_text=True)
        self.assertIn("action", csv_text)
        self.assertIn("metadata_json", csv_text)

    def test_process_email_queue_route(self):
        self._login("admin@example.com")

        response = self.client.post("/admin/email-queue/process", data={"limit": "5"}, follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        with self.app.app_context():
            pending = db.session.query(EmailQueueItem).filter_by(status="pending").count()
            self.assertEqual(pending, 0)

            failed = db.session.query(EmailQueueItem).filter_by(status="failed").count()
            self.assertGreaterEqual(failed, 1)

            audit_count = db.session.query(AuditLog).filter(AuditLog.action == "admin.email_queue.process").count()
            self.assertGreaterEqual(audit_count, 1)

    def test_password_reset_flow_updates_password(self):
        response = self.client.post(
            "/forgot-password",
            data={"email": "admin@example.com"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)

        html = response.get_data(as_text=True)
        match = re.search(r"/reset-password/([A-Za-z0-9_\-]+)", html)
        self.assertIsNotNone(match)
        token = match.group(1)

        reset_response = self.client.post(
            f"/reset-password/{token}",
            data={"password": "NewPassword@123", "confirm_password": "NewPassword@123"},
            follow_redirects=False,
        )
        self.assertEqual(reset_response.status_code, 302)
        self.assertIn("/login", reset_response.headers.get("Location", ""))

        login_response = self.client.post(
            "/login",
            data={"email": "admin@example.com", "password": "NewPassword@123"},
            follow_redirects=False,
        )
        self.assertEqual(login_response.status_code, 302)
        self.assertIn("/admin/jobs", login_response.headers.get("Location", ""))


if __name__ == "__main__":
    unittest.main()
