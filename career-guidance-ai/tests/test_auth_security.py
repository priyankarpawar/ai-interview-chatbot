import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

from extensions import db
from models.login_security_model import LoginSecurityState
from models.user_model import User


ROOT_DIR = Path(__file__).resolve().parents[1]
APP_FILE = ROOT_DIR / "app.py"
os.environ["CAREER_GUIDANCE_AUTO_CREATE_APP"] = "0"


def _load_app_module():
    spec = importlib.util.spec_from_file_location("career_guidance_app_auth_security_test", APP_FILE)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load app module for tests")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


APP_MODULE = _load_app_module()


class AuthSecurityTests(unittest.TestCase):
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
            MAIL_ENABLED = False
            EMAIL_QUEUE_AUTORUN = False
            LOGIN_RATE_LIMIT_ATTEMPTS = 20
            LOGIN_RATE_LIMIT_WINDOW_SECONDS = 300
            LOGIN_LOCKOUT_THRESHOLD = 2
            LOGIN_LOCKOUT_MINUTES = 1

        self.app = APP_MODULE.create_app(TestConfig)
        self.client = self.app.test_client()

        with self.app.app_context():
            db.drop_all()
            db.create_all()
            admin = User(name="admin", email="admin@example.com", role="admin")
            admin.set_password("Password@123")
            db.session.add(admin)
            db.session.commit()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def test_failed_logins_create_db_backed_lockout_state(self):
        first = self.client.post(
            "/login",
            data={"email": "admin@example.com", "password": "wrong"},
            follow_redirects=True,
        )
        self.assertEqual(first.status_code, 200)

        second = self.client.post(
            "/login",
            data={"email": "admin@example.com", "password": "wrong"},
            follow_redirects=True,
        )
        self.assertEqual(second.status_code, 200)

        with self.app.app_context():
            email_state = LoginSecurityState.query.filter_by(
                key_type="email",
                key_value="admin@example.com",
            ).first()
            self.assertIsNotNone(email_state)
            self.assertIsNotNone(email_state.locked_until)

        locked_login = self.client.post(
            "/login",
            data={"email": "admin@example.com", "password": "Password@123"},
            follow_redirects=True,
        )
        self.assertEqual(locked_login.status_code, 200)
        html = locked_login.get_data(as_text=True)
        self.assertIn("temporarily locked", html)

    def test_rate_limit_state_is_stored_per_ip(self):
        with self.app.app_context():
            self.app.config["LOGIN_RATE_LIMIT_ATTEMPTS"] = 2
            self.app.config["LOGIN_RATE_LIMIT_WINDOW_SECONDS"] = 300

        self.client.post(
            "/login",
            data={"email": "admin@example.com", "password": "wrong"},
            follow_redirects=True,
        )
        self.client.post(
            "/login",
            data={"email": "admin@example.com", "password": "wrong"},
            follow_redirects=True,
        )

        limited = self.client.post(
            "/login",
            data={"email": "admin@example.com", "password": "wrong"},
            follow_redirects=True,
        )
        self.assertEqual(limited.status_code, 200)

        with self.app.app_context():
            ip_state = LoginSecurityState.query.filter_by(key_type="ip", key_value="127.0.0.1").first()
            self.assertIsNotNone(ip_state)
            self.assertGreaterEqual(ip_state.rate_window_count, 2)


if __name__ == "__main__":
    unittest.main()
