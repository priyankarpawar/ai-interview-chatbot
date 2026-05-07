from app import create_app

app = create_app()

if __name__ == "__main__":
    # Use Flask CLI for migrations, for example:
    # flask --app manage.py db init
    # flask --app manage.py db migrate -m "message"
    # flask --app manage.py db upgrade
    app.run()
