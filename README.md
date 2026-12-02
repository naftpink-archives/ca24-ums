# Casino Aneta24 — Login System

User-management API for **Casino Aneta24**: registration, JWT authentication and
per-user balances. Built with Django REST Framework; consumed by the
[front-end](https://github.com/naftpink-archives/ca24-frontend) and the
[games service](https://github.com/naftpink-archives/ca24-egs).

## How authentication works

- `POST /login/` and `POST /register/` return a signed JWT access token.
- Clients send it as `Authorization: Bearer <token>`. Tokens are verified
  cryptographically and expire (`JWT_ACCESS_DAYS`). Each token carries the
  user's `token_version`; `POST /logout_all/` bumps it and so revokes every
  token that user holds. Nothing else is stored per token.
- Money (balances, bets, payouts) is stored as exact decimals with two places,
  never floats; amounts with more decimals are rejected. JSON carries plain numbers.
- The games service is a **system user**. For balance changes it sends the
  player's token in `Authorization` and its own token in `X-System-Token`, so a
  player can never call those endpoints directly.

## Endpoints

| Method | Path | Who | Purpose |
| --- | --- | --- | --- |
| POST | `/register/`, `/login/` | anyone | create an account / sign in |
| POST | `/logout_all/` | signed in | revoke all of your tokens (every device) |
| GET | `/get_user/` | player | the signed-in user |
| PUT | `/update_user/` | player | change own username and e-mail |
| GET | `/get_user/<username>` | admin | look up any user |
| POST | `/manage_balance/` | admin | set a user's balance |
| GET, POST | `/bans/` | admin | list active bans / ban a player (`username`, `reason`, optional `duration_hours`) |
| DELETE | `/bans/<id>/` | admin | lift a ban early (the record is kept) |
| GET | `/rounds/`, `/stats/` | player; admins may add `?username=` | recent rounds (`?limit=`, max 100) / lifetime totals |
| POST | `/rounds/` | games service | record a played round for the player |
| GET | `/users/` | admin | search and paginate users (`?search=&page=&page_size=`) |
| GET | `/overview/` | admin | headline numbers: users, bans, wagered, paid out, house profit |
| POST | `/remove_balance_system/`, `/add_balance_system/` | games service | debit / credit a player (`{"MONEY": n}`, `n > 0`) |

## Bans

An active ban (not lifted, not expired) is enforced on every authenticated
request, so a banned player's existing session stops working at once and the
games service cannot take their bets. Login is refused too, after the password
check so nobody can probe who is banned. Refusals are `403` with
`{ "message", "banned": true, "ban": { reason, expires, ... } }`. Admins and the
system account cannot be banned, and nobody can ban themselves.

Balance changes run in a transaction with a row lock, so concurrent bets cannot
spend the same coins twice.

## Getting started

Requires Python 3.12+.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv/Scripts/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver       # http://127.0.0.1:8000
python manage.py test            # run the test suite
```

### Connect the games service

```bash
python manage.py create_system_token          # prints a token for SYSTEM_TOKEN
```

## Configuration

Settings come from environment variables (see `.env.example`):

| Variable | Default | Description |
| --- | --- | --- |
| `DJANGO_DEBUG` | `true` | set to `false` in production |
| `DJANGO_SECRET_KEY` | dev-only key | **required** when debug is off; also signs JWTs |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost` | comma-separated host list |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | browser origins allowed to call the API |
| `JWT_ACCESS_DAYS` | `7` | login token lifetime |
| `LOGIN_MAX_FAILURES` | `5` | failed logins per username before a lockout |
| `LOGIN_MAX_FAILURES_PER_IP` | `30` | failed logins per address before a lockout |
| `LOGIN_LOCKOUT_SECONDS` | `900` | how long a lockout lasts (counted from the first failure) |
