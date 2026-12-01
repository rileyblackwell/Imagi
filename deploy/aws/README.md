# Imagi on AWS

Production runs in AWS `us-east-2` in two pieces:

| Piece | Where | Cost |
| --- | --- | --- |
| Vue SPA (`frontend/vuejs`) | AWS Amplify Hosting (Gen 3), app `imagi`, configured by `frontend/vuejs/amplify.jsonc` | Basic plan, $0 |
| Django web tier, Django workspace tier, Postgres | One Lightsail instance (Ubuntu 24.04, 4 GB / 2 vCPU / 80 GB), Docker Compose from this folder | $24/mo + snapshots |

Why the split: Amplify runs static sites and Node.js server code with a 60 s
request limit, no WebSockets, no background processes and no disk. The
workspace tier keeps per-project Vite + Django dev servers and a headless
Chromium running, streams agent runs over SSE for minutes, and keeps project
working copies on disk. That needs a real server.

```
browser ──► https://<app>.amplify.app          (Amplify: static SPA)
   │
   ├──► https://$API_HOST/api/...              (Lightsail: Caddy)
   │        ├─ /api/v1/builder|agents|project-manager|ops/workspace/*,
   │        │  sell template install          ──► workspace:8000
   │        └─ everything else under /api     ──► backend:8000
   └──► https://$PREVIEW_HOST/...              ──► workspace:8790 (preview edge)
```

The SPA calls the API origin directly (`VITE_API_ORIGIN`, baked in at build).
Amplify's rewrites can't proxy to another host, so there is no same-origin
`/api` in production. Consequences:

- Requests authenticate with the `Authorization: Token` header, which works
  cross-origin. CORS allows the Amplify origin (`DJANGO_CORS_ALLOWED_ORIGINS`).
- Sign-in and register can't use the csrftoken cookie across sites. The
  server accepts a request whose browser-set `Origin` is in
  `DJANGO_CSRF_TRUSTED_ORIGINS` instead (`apps/Auth/api/csrf.py`).
- The preview stays on its own site (`PREVIEW_HOST`), as the preview sandbox
  requires (`docs/preview-browser/SECURITY.md`).

Until Imagi has its own domain, both server hostnames are
[sslip.io](https://sslip.io) names that resolve to the instance's static IP,
e.g. `api-3-15-2-7.sslip.io`. Caddy gets Let's Encrypt certificates for them.
With a domain, point `api.` and a separate preview domain at the IP, attach the
app domain to Amplify (`aws amplifygen3 domain add`), and update `.env` and
`VITE_API_ORIGIN`.

## First-time setup

1. **Instance.** Lightsail, `us-east-2`, Ubuntu 24.04, bundle `medium_3_0`
   ($24/mo, IPv4). Attach a static IP. Open TCP 80 and 443 (and UDP 443) in
   its firewall; keep 22 open for SSH.
2. **Bootstrap.** Copy `bootstrap.sh` up and run it. It installs Docker, adds
   4 GB of swap, clones the repo to `~/imagi`, creates `deploy/aws/.env` from
   `.env.example` (mode 600) and installs the uptime cron. If the repository
   is private, add a read-only deploy key first and clone over SSH.
3. **Secrets.** Fill in `~/imagi/deploy/aws/.env`. Values carried over from
   Railway are in `~/.config/imagi/railway-export/` on Riley's Mac. Keep the same
   `DJANGO_SECRET_KEY`: secrets stored in the database are encrypted with it.
4. **Deploy.** `~/imagi/deploy/aws/deploy.sh`. Then check both tiers:
   `curl https://$API_HOST/api/v1/ops/web/version/` and
   `.../ops/workspace/version/`. The two `commit`s must match, and
   `missing_binaries` must be empty.
5. **Frontend.** From `frontend/vuejs`: `aws amplifygen3 create --name imagi`
   (first time), then
   `aws amplifygen3 var set VITE_API_ORIGIN https://$API_HOST -e production`,
   the same for `VITE_STRIPE_PUBLISHABLE_KEY`, then
   `aws amplifygen3 deploy -e production`.
6. **Stripe (test mode).** Point the platform webhook at
   `https://$API_HOST/api/v1/payments/webhook/` and the Connect webhook at
   `https://$API_HOST/api/v1/sell/webhooks/connect/`.

## Moving data from Railway

Postgres: `pg_dump --format=custom --no-owner --no-acl "$RAILWAY_DATABASE_URL" > imagi.dump`,
copy it to the server, then
`docker compose exec -T postgres pg_restore --clean --if-exists --no-owner -U imagi -d imagi < imagi.dump`
before the first `deploy.sh` starts the Django tiers (or stop them while restoring).

Project working copies: the old workspace volume's `/data/projects` (a tar of it)
unpacks into the `imagi_workspace-data` volume at `projects/`.

## Day to day

- **Deploy main:** `ssh` in and run `~/imagi/deploy/aws/deploy.sh`; the
  frontend deploys with `aws amplifygen3 deploy -e production` from `frontend/vuejs`.
- **Logs:** `docker compose -f ~/imagi/deploy/aws/docker-compose.yml logs -f workspace` (or `backend`, `caddy`, `postgres`).
- **Backups:** enable Lightsail automatic daily snapshots on the instance
  (7 kept). For a portable copy:
  `docker compose exec -T postgres pg_dump -U imagi -Fc imagi > imagi-$(date +%F).dump`.
- **Bigger box:** snapshot, then create a larger bundle (`large_3_0`, 8 GB,
  $44/mo) from it and move the static IP over.
