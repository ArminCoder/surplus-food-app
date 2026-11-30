# Deploy (production)

How to run the surplus food app on a Linux server with Docker, behind the
server's existing nginx + Let's Encrypt, with a nightly database backup.

This is a runbook: **you** run these commands on the server. Nothing here is run
for you. Replace `app.example.com`, the repo path, and the secrets with real
values.

## What runs

`docker compose -f docker-compose.prod.yml` starts four containers:

| Service   | What it does                                              | Exposed |
|-----------|-----------------------------------------------------------|---------|
| `db`      | PostgreSQL 16, data in the `pg_data_prod` volume          | internal only |
| `backend` | FastAPI via gunicorn + uvicorn workers                    | internal only |
| `worker`  | APScheduler jobs (daily offers, no-shows)                 | internal only |
| `web`     | nginx serving the built SPA, proxies `/api` to `backend`  | `127.0.0.1:8080` |

The server's **existing** nginx terminates HTTPS for the public domain and
proxies to `127.0.0.1:8080`, so the app sits next to the other sites and is the
only thing on ports 80/443.

```
Internet ──HTTPS──> host nginx (certbot) ──> 127.0.0.1:8080 web(nginx) ──┬─> static SPA
                                                                         └─/api─> backend:8000
```

## 1. One-time: get the code and secrets

```bash
# pick a location, e.g. /srv
cd /srv
git clone https://github.com/ArminCoder/surplus-food-app.git
cd surplus-food-app

# create the production env file next to docker-compose.prod.yml
cp deploy/.env.prod.example .env
```

Edit `.env` and set the secrets. Generate strong values:

```bash
openssl rand -hex 32    # paste as JWT_SECRET
openssl rand -hex 24    # paste as POSTGRES_PASSWORD
```

In `.env`, `POSTGRES_PASSWORD` **must** match the password inside `DATABASE_URL`
(`postgresql+asyncpg://app:<that-password>@db:5432/app`). Keep `COOKIE_SECURE=true`
and `SMS_PROVIDER=console` for now.

> `.env` holds secrets and is gitignored — never commit it.

## 2. Build and start

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps        # all healthy?
```

## 3. Create the schema and the first admin

Seed data is **dev-only** (demo shops/users) — do not run it in production. Just
migrate and create your admin; the admin then creates real partners in the admin
panel.

```bash
docker compose -f docker-compose.prod.yml run --rm backend alembic upgrade head
docker compose -f docker-compose.prod.yml run --rm backend \
    python -m app.cli create-admin --email you@yourdomain.com
```

## 4. Public domain over HTTPS (host nginx + Let's Encrypt)

Point the domain's DNS A/AAAA record at the server first. Then add the site to
the existing nginx:

```bash
sudo cp deploy/nginx/surplus-food.conf /etc/nginx/sites-available/surplus-food.conf
sudo ln -s /etc/nginx/sites-available/surplus-food.conf /etc/nginx/sites-enabled/
# edit the file and replace app.example.com with the real domain
sudo nano /etc/nginx/sites-available/surplus-food.conf
```

The config references TLS certificate paths that do not exist yet, so let certbot
create the cert and wire them in. Using the nginx plugin:

```bash
sudo certbot --nginx -d app.example.com
sudo nginx -t && sudo systemctl reload nginx
```

If you prefer the webroot method (challenge files under `/var/www/certbot`),
ensure that directory exists and is served by the HTTP server block (it is, in
the provided config) and run `sudo certbot certonly --webroot -w /var/www/certbot
-d app.example.com` instead, then reload nginx.

Visit `https://app.example.com` — the app should load and `/api/v1/health`
should return `{"status":"ok"}`.

## 5. Nightly backups (14-day retention)

```bash
chmod +x deploy/backup.sh      # already executable in git, but harmless
crontab -e
```

Add (adjust the repo path), runs 03:15 every night:

```
15 3 * * * cd /srv/surplus-food-app && ./deploy/backup.sh >> /var/log/surplus-backup.log 2>&1
```

Dumps land in `backups/app-YYYY-MM-DD.sql.gz`; anything older than 14 days is
deleted automatically. Run it once by hand to confirm:

```bash
./deploy/backup.sh
ls -lh backups/
```

## 6. Verify a restore works (do this at least once)

Restore last night's dump into a throwaway database and check it, then drop it —
this never touches the live `app` database:

```bash
docker compose -f docker-compose.prod.yml exec -T db \
    psql -U app -d postgres -c 'CREATE DATABASE app_restore_test OWNER app;'

gunzip -c "$(ls -1t backups/app-*.sql.gz | head -1)" | \
    docker compose -f docker-compose.prod.yml exec -T db psql -U app -d app_restore_test

# sanity check: should list the app's tables
docker compose -f docker-compose.prod.yml exec -T db \
    psql -U app -d app_restore_test -c '\dt'

docker compose -f docker-compose.prod.yml exec -T db \
    psql -U app -d postgres -c 'DROP DATABASE app_restore_test;'
```

## 7. SMS (later)

Login codes currently print to the backend log only
(`docker compose -f docker-compose.prod.yml logs -f backend`). That is fine for a
soft launch where you read codes to the first users. Before real customers depend
on SMS, choose a provider and set in `.env`:

```
SMS_PROVIDER=http
SMS_HTTP_URL=https://provider.example/send
SMS_HTTP_API_KEY=...
```

Then `docker compose -f docker-compose.prod.yml up -d` to restart with the new
settings. (The `HttpSmsProvider` request shape may need adjusting to the chosen
provider's API — that is a small code change, not part of M9.)

## Updating to a new version

```bash
cd /srv/surplus-food-app
git pull
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml run --rm backend alembic upgrade head
```

## Handy commands

```bash
docker compose -f docker-compose.prod.yml logs -f backend     # tail backend logs
docker compose -f docker-compose.prod.yml logs -f worker      # tail job logs
docker compose -f docker-compose.prod.yml ps                  # container health
docker compose -f docker-compose.prod.yml down                # stop (keeps the volume/data)
```
