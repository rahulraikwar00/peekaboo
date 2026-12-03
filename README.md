# Peekaboo

Peekaboo connects a website visitor to the website owner through a floating chat widget. Visitors chat from the widget; the owner replies from **Telegram**.

> Discord and Slack adapters exist in the codebase but are temporarily disabled in the dashboard and API. Only Telegram is supported end-to-end right now.

## How it works

1. **Owner** opens the web dashboard, signs in with Google, GitHub, or an API key, creates a site, and connects a Telegram channel.
2. **Visitor** opens the floating widget, sends a message via `POST /v1/messages`.
3. The message is forwarded to the site's enabled Telegram channel, one forum topic per visitor.
4. **Owner** replies in Telegram. The webhook routes the reply back and delivers it live to the visitor's widget over WebSocket. If the visitor is offline, the reply is queued and delivered when they reconnect.

Message bodies are not stored server-side; only aggregate counters and undelivered replies are retained. See `PRIVACY.md`.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env: set ENCRYPTION_KEY and at least one login method.

uvicorn server.main:app --reload --port 8000
```

Open `http://localhost:8000`.

### First-time setup

1. Open `http://localhost:8000`
2. Sign in with Google/GitHub, or paste an existing API key
3. Create a site (enter your website origins; leave blank to allow any origin)
4. Copy the embed snippet
5. Paste the snippet on your website
6. Add a Telegram channel with the bot token and chat ID
7. Optionally edit the site's widget title, greeting, placeholder, and accent color

### Embed your website

Paste this snippet before `</body>` (or in `<head>`):

```html
<script src="http://localhost:8000/widget/pboo.bundle.js" data-site="YOUR_SITE_ID"></script>
```

### Docker

```bash
cp .env.example .env   # set ENCRYPTION_KEY first
docker compose up --build
```

The compose file uses SQLite in a named volume by default. Set
`STORAGE_BACKEND=supabase` and the Supabase variables to use hosted storage.
Set `PUBLIC_BASE_URL` to your public HTTPS domain before adding Telegram so the
webhook can be registered. When using Docker, keep
`DATABASE_URL=/data/peekaboo.db` (the default) so the database lives on the
persistent volume.

## Telegram channel

- **Bot token**: from [@BotFather](https://t.me/BotFather)
- **Chat ID**: a topics-enabled supergroup where the bot is an admin
- The webhook is registered automatically when you save the channel
- The server URL must be public HTTPS (`PEEKABOO_SERVER_URL` or `PUBLIC_BASE_URL`)

## Environment variables

| Variable | Description |
|----------|-------------|
| `ENV` | Set to `production` to fail fast when required secrets are missing |
| `ENCRYPTION_KEY` | Fernet key for encrypting credentials (required in production) |
| `WIDGET_SIGNING_SECRET` | Secret for signing visitor tokens; defaults to `ENCRYPTION_KEY` |
| `PEEKABOO_SERVER_URL` / `PUBLIC_BASE_URL` | Public HTTPS URL of the server |
| `STORAGE_BACKEND` | `sqlite` (default), `supabase`, or `memory` for tests |
| `DATABASE_URL` | SQLite database file (default `peekaboo.db`) |
| `SUPABASE_URL` | Supabase project URL (optional hosted storage) |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service role key |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Google OAuth (optional) |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | GitHub OAuth (optional) |

## Development

```bash
# Backend tests and lint
PYTHONPATH=. pytest -q
ruff check server tests scripts

# Frontend
cd frontend
npm ci
npm run lint
npm run build

# Rebuild the embeddable widget after editing server/widget/*
python scripts/build_widget.py
```

## Backend structure

- `server/main.py` — deployment entry point
- `server/app.py` — FastAPI app, routes, middleware
- `server/routes/` — HTTP and WebSocket endpoints
- `server/services/` — auth, persistence, security, signing
- `server/integrations/` — channel adapters (Telegram active; Discord/Slack dormant)
- `server/widget/` — embeddable widget source and generated bundle
- `server/state.py` — in-memory runtime state (sockets, counters, rate limiting)

## Privacy

Peekaboo collects minimal data and does not store message bodies. See `PRIVACY.md` for details.
