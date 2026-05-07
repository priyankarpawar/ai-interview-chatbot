# Migrations

Use Flask-Migrate/Alembic commands:

```powershell
flask --app manage.py db init
flask --app manage.py db migrate -m "schema update"
flask --app manage.py db upgrade
```

Commit generated migration scripts in this directory.
