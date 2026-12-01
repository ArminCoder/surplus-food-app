# Mezabox — Handoff / Resume Here

_Last updated: 2026-12-01_

A quick-start note so you can pick this back up cold. **Short version: v1 is built,
branded, and all the plumbing is ready — the only thing left is running the deploy
on the server.**

---

## Where the project stands

**Mezabox** is the Sarajevo surplus-food app (shops sell unsold end-of-day food as
cheap "bags"; customers reserve in-app, pay at pickup). The full v1 (milestones
M1–M9) is **built and pushed to GitHub**. It is **not deployed yet**.

| Area | Status |
|---|---|
| App code (customer + partner + admin, backend, worker) | ✅ Done (M1–M8) |
| Deploy artifacts (prod compose, nginx, backup script, runbook) | ✅ Done (M9) |
| Brand name + domain | ✅ **Mezabox** / **mezabox.app** (bought on Porkbun) |
| DNS | ✅ Live — mezabox.app + www → the droplet |
| Server backups | ✅ DigitalOcean weekly backups enabled |
| **Deployed and live over HTTPS** | ❌ **Not yet — this is the next step** |
| Real SMS provider | ❌ Not chosen (login codes print to the backend log for now) |
| Final theme/colours, Terms & Privacy text | ❌ Placeholders (business decisions) |

Git: `github.com/ArminCoder/surplus-food-app`, branch `main`, fully synced at commit
`2d01d3c`. Nothing is sitting unpushed.

---

## What got done this session

1. **Pushed M7 and M8** (numbers/statements; ratings, account delete, PWA, copy pass).
2. **Built and pushed M9 (deploy):** production `docker-compose.prod.yml`, a frontend
   production image (multi-stage build → nginx), a host nginx site, a prod env
   template, a nightly `pg_dump` backup script, and a full deploy runbook.
3. **Picked the brand name:** explored options, avoided "charity"-sounding names,
   landed on **Mezabox** and registered **mezabox.app** on Porkbun.
4. **Wired "Mezabox" + mezabox.app through the whole app** (PWA manifest, page title,
   UI brand, `APP_NAME`, SMS sender text, env templates, nginx config). Committed + pushed.
5. **Set up DNS** at Porkbun: `mezabox.app` and `www.mezabox.app` → the droplet
   (`46.101.207.209`), matching your other apps. Verified live.
6. **Enabled DigitalOcean weekly backups** for the droplet ($1.20/mo, Sunday
   12–4 AM UTC, 28-day retention — covers all apps on the box).

---

## Key facts to remember

- **Domain:** `mezabox.app` (+ `www`). DNS is managed **at Porkbun** (nameservers
  `*.ns.porkbun.com`), with A records → the droplet. **DigitalOcean DNS is _not_ used** —
  don't go looking there. Your other domains (dutyboard.online, komercijalista.online,
  skroz.app) work the same way.
- **Server:** one DigitalOcean droplet, `ubuntu-s-1vcpu-1gb-fra1`, **IP `46.101.207.209`**,
  Frankfurt (FRA1), Ubuntu 24.04, **1 GB RAM** (small — it already runs your other apps,
  so watch memory during the Docker build).
- **Backups:** DO weekly backups are ON. There's _also_ a free nightly database-dump
  script (`deploy/backup.sh`) you can add on the server for finer-grained DB restores.
- **SMS:** still `console` mode — login codes appear in `docker compose logs backend`.
  Fine for a soft launch; pick a provider before real customers depend on it.
- **Billing note:** you paid the $6 DigitalOcean past-due balance **twice** — check the
  DO billing page for a leftover credit / possible refund.

---

## Next steps to go live (in order)

**1. Deploy on the droplet** — runs on the server, via [`deploy/README.md`](deploy/README.md):
- SSH in, `git clone` (or `git pull`) the repo.
- `cp deploy/.env.prod.example .env` and fill in secrets
  (`openssl rand -hex 32` → `JWT_SECRET`; `openssl rand -hex 24` → `POSTGRES_PASSWORD`,
  which must match the password inside `DATABASE_URL`).
- `docker compose -f docker-compose.prod.yml up -d --build` _(watch RAM on the 1 GB box)_.
- `... run --rm backend alembic upgrade head`, then
  `... run --rm backend python -m app.cli create-admin --email you@…`.
  **Don't run `seed` in prod** — that's demo data.

**2. HTTPS via the host nginx:**
- Copy `deploy/nginx/mezabox.conf` into the server's existing nginx, enable it.
- `sudo certbot --nginx -d mezabox.app -d www.mezabox.app`, then reload nginx.
- Visit `https://mezabox.app` — the app should load and `/api/v1/health` return `{"status":"ok"}`.

**3. Verify the two "done" checks** (both in the runbook): app live over HTTPS, and a
   restore-from-backup test into a throwaway database.

**4. (Optional) Add the nightly DB backup cron** (`deploy/backup.sh`), on top of DO's backups.

**5. Before opening to the public (business decisions, not code):**
- Choose an SMS provider and wire it into `HttpSmsProvider` (set `SMS_PROVIDER=http`).
- Finalise the brand theme/colours (currently a neutral placeholder).
- Write real **Terms** and **Privacy** text (currently placeholder pages).
- Optional: refresh the tagline (still "Spasi hranu, uštedi novac").

**6. Soft launch:** onboard one or two partners by hand via the admin panel, read login
   codes from the log, confirm the full flow end-to-end.

---

## Quick file reference

| File | What it is |
|---|---|
| [`deploy/README.md`](deploy/README.md) | The deploy runbook — exact commands |
| `docker-compose.prod.yml` | Production stack (db, backend, worker, web/nginx) |
| `deploy/nginx/mezabox.conf` | Host nginx site (TLS + proxy to the app) |
| `deploy/.env.prod.example` | Production env template |
| `deploy/backup.sh` | Nightly DB backup script (14-day retention) |
| `BRIEF.md` / `IMPLEMENTATION_PLAN.md` | Spec and milestone plan |

**When you're back:** easiest is to open this file, then say "let's deploy" and I'll walk
you through step 1 command by command.
