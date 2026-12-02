# Casino Aneta24 — Login System

User management API for **Casino Aneta24**: registration, JWT authentication and
per-user balance handling. Built with Django REST Framework; consumed by the
[front-end](https://github.com/naftpink-archives/ca24-frontend) and the
[games service](https://github.com/naftpink-archives/ca24-egs).

## Features

- Register / login with JWT access and refresh tokens (SimpleJWT)
- User info endpoint (timestamps returned as UNIX time)
- Balance manager with system-level endpoints used by the games service
- User management and update-info views
- Guards such as minimum username length and a blocked `SYSTEM` account

## Getting started

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv/Scripts/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver       # http://127.0.0.1:8000
```

## Configuration

Settings come from environment variables (see `.env.example`):

| Variable | Default | Description |
| --- | --- | --- |
| `DJANGO_DEBUG` | `true` | set to `false` in production |
| `DJANGO_SECRET_KEY` | dev-only key | **required** when debug is off; also signs JWTs |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost` | comma-separated host list |
