# Deployment on cPanel (Setup Python App / Passenger)

The API runs at `https://api.bfs.madprotekcorp.com`. cPanel serves Django through Apache +
Passenger, so there is no Nginx or Gunicorn here (see `DEPLOYMENT.md` for a plain VPS).

Throughout, `CPUSER` is the cPanel username and `FRONTEND` is the frontend's address, e.g.
`https://bfs.madprotekcorp.com`. Login cookies only work when the frontend is on the same
main domain as the API (`*.madprotekcorp.com`).

## 1. Subdomain and HTTPS

1. cPanel → **Domains** → **Create A New Domain**: `api.bfs.madprotekcorp.com`.
   Untick "Share document root"; the suggested folder is fine (the code does not go there).
2. cPanel → **SSL/TLS Status** → select the new domain → **Run AutoSSL**.
   Wait until it shows a valid certificate.

## 2. PostgreSQL database

cPanel → **PostgreSQL Databases**:

1. Create database `bfs` → it becomes `CPUSER_bfs`.
2. Create user `bfs` with a strong password → `CPUSER_bfs`.
3. **Add user to database** with all privileges.

## 3. Code

cPanel → **Terminal**:

```bash
cd ~
git clone https://github.com/madprotekcorp-ftu/BFS_backend_apis.git bfs_api
mkdir -p ~/bfs_private_media && chmod 750 ~/bfs_private_media
```

Both folders are in the home directory, **outside `public_html`**, so Apache never serves
them as files.

## 4. Python app

cPanel → **Setup Python App** → **Create Application**:

| Field | Value |
|---|---|
| Python version | 3.12 (or 3.13) |
| Application root | `bfs_api` |
| Application URL | `api.bfs.madprotekcorp.com` |
| Application startup file | `passenger_wsgi.py` |
| Application Entry point | `application` |

Click **Create**. If cPanel replaced `passenger_wsgi.py`, restore ours with
`cd ~/bfs_api && git checkout passenger_wsgi.py`.

Copy the "Enter to the virtual environment" command shown at the top. It looks like:
`source /home/CPUSER/virtualenv/bfs_api/3.12/bin/activate && cd /home/CPUSER/bfs_api`

## 5. Dependencies

In the Terminal, run the copied `source …` command, then:

```bash
pip install --upgrade pip
pip install -r requirements.txt
python -c "import magic; print(magic.from_buffer(b'%PDF-1.4', mime=True))"   # must print application/pdf
```

If the last line fails with "failed to find libmagic", ask the host to install `file-libs`
(libmagic). Uploads are refused without it.

## 6. Production `.env`

Create `~/bfs_api/.env` (then `chmod 600 ~/bfs_api/.env`):

```ini
DJANGO_SECRET_KEY=<new 50+ random characters — never reuse the dev key>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=api.bfs.madprotekcorp.com
DATABASE_URL=postgres://CPUSER_bfs:<db-password>@localhost:5432/CPUSER_bfs
CORS_ALLOWED_ORIGINS=FRONTEND
CSRF_TRUSTED_ORIGINS=FRONTEND
SESSION_COOKIE_DOMAIN=.madprotekcorp.com
PRIVATE_MEDIA_ROOT=/home/CPUSER/bfs_private_media
DOCUMENT_MAX_SIZE_MB=10
IMPORT_MAX_ROWS=5000
TIME_ZONE=Asia/Kolkata
# cPanel specifics
TRUST_X_FORWARDED_PROTO=False
DOCUMENTS_USE_X_ACCEL=False
NUM_PROXIES=0
```

Generate the secret key with:
`python -c "import secrets; print(secrets.token_urlsafe(60))"`

If the password contains `@ : / ? #`, URL-encode it in `DATABASE_URL` (e.g. `@` → `%40`).

## 7. Database setup and admin account

Still inside the virtual environment, in `~/bfs_api`:

```bash
export DJANGO_SETTINGS_MODULE=config.settings.prod
python manage.py migrate
python manage.py createcachetable
python manage.py check --deploy
python manage.py createsuperuser        # the real BFS admin, strong password
```

Never run `seed_demo` in production.

Restart the app: **Setup Python App** → **Restart**, or `touch ~/bfs_api/tmp/restart.txt`.

## 8. Scheduled jobs

cPanel → **Cron Jobs** (replace the `source` path with yours):

```
0 * * * *   source /home/CPUSER/virtualenv/bfs_api/3.12/bin/activate && cd /home/CPUSER/bfs_api && DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py cleanup_import_previews
30 3 * * *  source /home/CPUSER/virtualenv/bfs_api/3.12/bin/activate && cd /home/CPUSER/bfs_api && DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py clearsessions
```

## 9. Smoke test

```bash
curl -i https://api.bfs.madprotekcorp.com/api/services/          # 200, 15 services
curl -i http://api.bfs.madprotekcorp.com/api/services/           # 301 to https
curl -i https://api.bfs.madprotekcorp.com/api/admin/leads/       # 401
curl -i https://api.bfs.madprotekcorp.com/api/docs/              # 404 (docs off in production)
```

Then sign in from the frontend, upload a 9 MB PDF (checks the upload size limit) and download it.

## 10. Updating later

```bash
source /home/CPUSER/virtualenv/bfs_api/3.12/bin/activate && cd /home/CPUSER/bfs_api
git pull
pip install -r requirements.txt
DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py migrate
touch tmp/restart.txt
```

## 11. Backups

Back up the database (cPanel **Backup** or `pg_dump`) **and** `~/bfs_private_media` together:
document records point at files by `storage_key`.

## Release checklist

- [ ] `https://api.bfs.madprotekcorp.com/api/services/` returns 200; HTTP redirects to HTTPS
- [ ] `check --deploy` shows no issues; `DJANGO_DEBUG=False`
- [ ] `/api/docs/`, `/api/schema/`, `/django-admin/` return 404
- [ ] `.env` is `chmod 600` and not in git; secret key is new
- [ ] `CORS_ALLOWED_ORIGINS` / `CSRF_TRUSTED_ORIGINS` list only the real frontend address
- [ ] Code and `bfs_private_media` are outside `public_html`
- [ ] Admin account has a strong password; no demo data
- [ ] Document upload (≤ 10 MB) and download work from the frontend
