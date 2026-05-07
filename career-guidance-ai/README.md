# Smart Career Guidance & Skill Gap Analysis Platform

Flask-based final year project for student career guidance with role-based dashboards, AI modules, and admin analytics.

## Completed Modules

- Module 1: Authentication & User Management
- Module 2: Student Profile Management
- Module 3: Job Role Management (Admin)
- Module 4: Data Preprocessing (Pandas) for job data cleaning and skill normalization
- Module 5: Skill Gap Analysis
- Module 6: Job Recommendation Engine
- Module 7: Salary Prediction (Regression + deterministic fallback)
- Module 8: Learning Path Generator
- Module 9: Interview Prep Generator

## Enhancement Pack (1-10) Included

1. DB-backed login rate limit + account lockout (`login_security_states`)
2. Strict application status transitions in admin pipeline
3. Learning path progress tracking (persisted task check-offs)
4. Interview prep scoring history (attempt save + history API)
5. Skill-gap proficiency levels and weighted readiness
6. Recommendation preferences (location/mode/company/salary floor)
7. Salary confidence band + feature influence explanation
8. Email queue hardening (scheduled retries + exponential backoff + dead-letter reason)
9. Audit log filtering + audit CSV export
10. CI quality gates via GitHub Actions workflow

## Tech Stack

- Python 3.10+
- Flask + Flask-SQLAlchemy + Flask-Login + Flask-Migrate
- MySQL (primary)
- SQLite (tests)
- Pandas / Scikit-learn
- `unittest` for automated tests

## Project Structure

```text
career-guidance-ai/
|-- app.py
|-- config.py
|-- extensions.py
|-- run.py
|-- manage.py
|-- requirements.txt
|-- .github/workflows/ci.yml
|-- migrations/
|   `-- README.md
|-- models/
|   |-- user_model.py
|   |-- student_model.py
|   |-- job_model.py
|   |-- application_model.py
|   |-- application_timeline_model.py
|   |-- password_reset_model.py
|   |-- email_queue_model.py
|   |-- audit_log_model.py
|   |-- login_security_model.py
|   |-- learning_progress_model.py
|   `-- interview_attempt_model.py
|-- routes/
|   |-- auth_routes.py
|   |-- student_routes.py
|   |-- job_routes.py
|   `-- ai_routes.py
|-- ml/
|   |-- preprocess.py
|   |-- skill_gap.py
|   |-- recommendation.py
|   |-- salary_prediction.py
|   |-- learning_path.py
|   `-- interview_prep.py
|-- utils/
|   |-- email_service.py
|   |-- email_queue.py
|   |-- email_queue_worker.py
|   |-- application_timeline.py
|   |-- audit.py
|   `-- export_utils.py
|-- templates/
|   |-- login.html
|   |-- register.html
|   |-- forgot_password.html
|   |-- reset_password.html
|   |-- student_profile.html
|   |-- dashboard.html
|   `-- job_admin.html
|-- static/
|   |-- css/app.css
|   |-- js/main.js
|   `-- js/admin_jobs.js
|-- tests/
|   |-- test_auth_security.py
|   |-- test_skill_gap.py
|   |-- test_recommendation.py
|   |-- test_salary_prediction.py
|   |-- test_learning_path.py
|   |-- test_interview_prep.py
|   |-- test_ai_routes.py
|   `-- test_admin_features.py
`-- database/
    `-- schema.sql
```

## Local Setup

1. Create and activate virtual environment.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

2. Install dependencies.

```powershell
pip install -r requirements.txt
```

3. Create `.env` in project root.

```env
SECRET_KEY=replace-with-a-long-random-secret
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_HOST=localhost
DB_PORT=3306
DB_NAME=career_guidance_ai

# Cookie / session
SESSION_COOKIE_SECURE=0
REMEMBER_COOKIE_SECURE=0

# CSRF + login protections
CSRF_ENABLED=1
LOGIN_RATE_LIMIT_ATTEMPTS=20
LOGIN_RATE_LIMIT_WINDOW_SECONDS=300
LOGIN_LOCKOUT_THRESHOLD=5
LOGIN_LOCKOUT_MINUTES=15

# Password reset
PASSWORD_RESET_TOKEN_MINUTES=30

# Mail
MAIL_ENABLED=0
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USERNAME=
MAIL_PASSWORD=
MAIL_USE_TLS=1
MAIL_USE_SSL=0
MAIL_SENDER=noreply@career-guidance.local
ADMIN_NOTIFICATION_EMAIL=

# Async email queue
EMAIL_QUEUE_AUTORUN=0
EMAIL_QUEUE_POLL_SECONDS=30
EMAIL_QUEUE_MAX_ATTEMPTS=3
EMAIL_QUEUE_BASE_BACKOFF_SECONDS=30
EMAIL_QUEUE_MAX_BACKOFF_SECONDS=3600
```

4. Create/update database tables.

```powershell
mysql -u root -p < database/schema.sql
```

5. Run the Flask app.

```powershell
python app.py
```

Open: `http://127.0.0.1:5000`

## Important Routes

### Auth

- `GET/POST /register`
- `GET/POST /login`
- `GET/POST /forgot-password`
- `GET/POST /reset-password/<token>`
- `GET /logout`

### Student

- `GET /student/dashboard`
- `GET/POST /student/profile`
- `POST /student/jobs/<job_id>/apply`

### Admin

- `GET/POST /admin/jobs`
- `POST /admin/jobs/<job_id>/delete`
- `POST /admin/applications/<application_id>/status`
- `POST /admin/email-queue/process`
- `GET /admin/reports/jobs.csv`
- `GET /admin/reports/applications.csv`
- `GET /admin/reports/applications.pdf`
- `GET /admin/reports/audit-logs.csv`

### AI

- `GET /ai/preprocess/jobs?apply=0`
- `GET /ai/preprocess/jobs?apply=1`
- `GET /ai/skill-gap`
- `GET /ai/recommend/jobs?limit=5`
- `GET /ai/salary-prediction`
- `GET /ai/learning-path?weeks=6`
- `GET /ai/learning-path/progress?limit=100`
- `POST /ai/learning-path/progress`
- `GET /ai/interview-prep?limit=10`
- `POST /ai/interview-prep/attempt`
- `GET /ai/interview-prep/history?limit=20`

## Pipeline Rules

Allowed status flow:

- `applied -> reviewed -> shortlisted -> interviewing -> hired`
- `rejected` is terminal (can be set from active states)
- `hired` is terminal

Invalid transitions are blocked by backend validation.

## Learning Path Progress

- Learning path generation auto-syncs task rows into `learning_path_progress`.
- Students can mark each activity complete/incomplete.
- Progress summary includes total/completed/completion-rate.

## Interview Attempt History

- Students can save interview self-score attempts.
- Attempts are stored in `interview_prep_attempts` with score percent and weak skills.
- Dashboard can fetch attempt history and summary stats.

## Async Email Queue

### Queue behavior

- Student apply action writes notification to `email_queue`.
- Sending is handled asynchronously via:
  - manual process route (`/admin/email-queue/process`)
  - optional worker (`EMAIL_QUEUE_AUTORUN=1`)

### Reliability controls

- `next_attempt_at` controls retry scheduling.
- Exponential backoff is applied for transient failures.
- Terminal failures are marked with `dead_letter_reason`.

## Audit Logs

Audit entries are saved in `audit_logs` for key actions:

- auth register/login/logout/password reset
- student profile update and job apply
- admin job create/delete
- admin application updates
- admin report exports
- admin email queue processing

Admin dashboard supports audit filtering by query/action/entity/actor/date range and audit CSV export.

## CI Workflow

`.github/workflows/ci.yml` runs on push/PR and executes:

1. `python -m unittest discover -s tests -p "test_*.py" -v`
2. `python -m unittest discover -v fastapi_backend`

## Database Migrations (Flask-Migrate)

Use:

```powershell
flask --app manage.py db init
flask --app manage.py db migrate -m "schema update"
flask --app manage.py db upgrade
```

## Admin Account and Password Reset

### Promote an existing user to admin

```sql
UPDATE users SET role = 'admin' WHERE email = 'admin@example.com';
```

### If admin password is forgotten

1. Open `/forgot-password`.
2. Enter admin email.
3. Use reset link from email.
4. If `MAIL_ENABLED=0`, reset link is shown as a flash message in local/dev mode.

## Troubleshooting

### Mail setup note

Gmail app passwords are usually shown in grouped blocks like `abcd efgh ijkl mnop`. In `.env`, set `MAIL_PASSWORD` as a single 16-character value without spaces.

### `ModuleNotFoundError: No module named 'pandas'`

Install dependencies in the same environment used to run Flask:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### `/student/profile` gives 500 due schema mismatch

Run latest schema and restart app:

```powershell
mysql -u root -p < database/schema.sql
```

App startup includes compatibility patches for older MySQL schemas.

## Test Commands

Run Flask project tests:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```

Run FastAPI backend tests (expected none unless later added):

```powershell
python -m unittest discover -v fastapi_backend
```
