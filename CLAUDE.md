# Raffle

Flask + SQLite app (no ORM). See README for setup.

- Run tests: `.venv/bin/python -m pytest`. Dev server: `DEBUG=True SKIP_GOOGLE_AUTH=true .venv/bin/python app.py`.
- Modules: `app.py` (factory), `auth.py` (Google OAuth, CSRF, `require_admin`), `admins.py` (hashed super-admins), `public.py` (landing/room), `admin.py` (JSON API under `/admin/api`, page at `/admin/`), `randomizer.py` (server-side pick; draws are `shown`→`confirmed`/`discarded`), `matching.py` (duplicate-name similarity), `schema.sql`.
- All non-GET requests need the session CSRF token (`X-CSRF-Token` header or `csrf_token` form field); login rotates it.
- The winner is chosen server-side with `secrets.SystemRandom`; `static/js/reveal.js` only animates it.
- Admin status is computed per request (hash check or `users.role='admin'` + active), never stored in the session.
- Single test: `.venv/bin/python -m pytest tests/test_flow.py::test_name`. `tests/conftest.py` has a `Client` wrapper that attaches the CSRF token and re-reads it after `login()`; fixtures `anon`, `admin`, `raffle`. Dev sign-in posts to `/dev-login` (needs `DEBUG` + `SKIP_GOOGLE_AUTH`).
- Schema is `CREATE TABLE IF NOT EXISTS`, run on every startup (`db.init_app`). There are no migrations, so changing an existing column means a manual migration or a fresh DB.
- Data model: a raffle code is unique only among *open* raffles. Entrants go `pending`→`approved`/`rejected`. Only `approved` entrants with `won_round IS NULL` are eligible, and `won_round` is set on `confirm`, not on `draw`. A new draw discards any unconfirmed `shown` draw.
- Config: `SECRET_KEY` falls back to a random value per process (sessions die on restart). `SESSION_COOKIE_SECURE` defaults to on unless `DEBUG`, so plain-http deploys need `SESSION_COOKIE_SECURE=false`.
