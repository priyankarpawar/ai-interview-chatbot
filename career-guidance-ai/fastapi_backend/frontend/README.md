# Student Frontend (HTML/CSS/JS)

## Run

1. Start backend:

```powershell
cd ..
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

2. In a new terminal, serve frontend static files:

```powershell
cd d:\Major Project\career-guidance-ai\fastapi_backend\frontend
python -m http.server 5500
```

3. Open:

- `http://127.0.0.1:5500/index.html`

## Pages

- Login: `index.html`
- Dashboard: `dashboard.html`
- Profile Editing: `profile.html`
- Skill Input: `skills.html`
- Skill Gap Analysis: `skill-gap.html`
- Recommended Courses: `courses.html`
- Job Recommendations + Apply: `jobs.html`
- Admin Login: `admin-login.html`
- Admin Dashboard: `admin-dashboard.html`
