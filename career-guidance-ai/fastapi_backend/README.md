# FastAPI Backend - Smart Career Guidance

## Setup

```powershell
cd fastapi_backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open Swagger docs: `http://127.0.0.1:8000/docs`

## Main Endpoints

### Auth
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`

### Student
- `GET /api/v1/student/profile`
- `PUT /api/v1/student/profile`
- `GET /api/v1/student/skill-gap`
- `GET /api/v1/student/recommended-jobs`
- `POST /api/v1/student/jobs/{job_id}/apply`

### Admin
- `POST /api/v1/admin/job-roles`
- `POST /api/v1/admin/skills`
- `GET /api/v1/admin/skills`
- `POST /api/v1/admin/courses`
- `GET /api/v1/admin/courses`
- `POST /api/v1/admin/jobs`
- `GET /api/v1/admin/jobs`
- `GET /api/v1/admin/students`
- `GET /api/v1/admin/student-profiles`
- `GET /api/v1/admin/skill-gap-reports`
- `DELETE /api/v1/admin/jobs/{job_id}`
- `GET /api/v1/admin/analytics`

## Notes

- This project auto-creates tables on startup with `Base.metadata.create_all`.
- For production, replace with Alembic migrations.
- JWT auth uses Bearer token in `Authorization` header.
- Static frontend is available in `fastapi_backend/frontend/`.
