# Raffle

Small Flask app: join a raffle room with a 4-digit code, register your name, and let an admin run an animated random draw.

## Run locally
```
python -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env            # set SECRET_KEY, Google creds
DEBUG=True SKIP_GOOGLE_AUTH=true .venv/bin/python app.py   # dev sign-in form, no Google
.venv/bin/python -m pytest
```

## Google login
Create an OAuth client in Google Cloud Console and register `http://localhost:5000/auth/callback` plus each deployed `https://<host>/auth/callback`. Put the id/secret in `.env`.

## Admins
Super-admins are hard-coded in `admins.py` as salted HMAC-SHA256 hashes. Add one with
`python scripts/hash_email.py someone@example.com` and paste the digest into `SUPER_ADMIN_HASHES`.
Super-admins can promote other signed-in users to admin from the dashboard. Since the salt is in the source, this hides the addresses from casual reading but isn't strong protection.

## Deploy
`docker compose up` mounts `./data` for the SQLite file (`DATABASE_PATH`). App Runner has no persistent disk, so data resets on redeploy unless a volume is attached. Set `SECRET_KEY` explicitly, or sessions break on restart.
