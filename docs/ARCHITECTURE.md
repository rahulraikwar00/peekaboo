# Peekaboo — Architecture & Interview Notes

> Plain-language answers to "explain your architecture and the decisions you made", with an annotated data-flow diagram.

---

## What is Peekaboo?

A website chat widget. A **website visitor** types in a floating widget; the **site owner** replies from **Telegram**; the reply is pushed back to the widget in near-real time over WebSocket. Offline replies are queued and delivered when the visitor reconnects.

Telegram is the only channel enabled end-to-end right now. Discord and Slack adapters remain in the codebase as dormant extensions and are rejected by the dashboard/API.

**Elevator pitch:** *"Peekaboo turns a Telegram group into a support inbox. Each visitor gets their own topic, the owner replies where they already live, and the visitor sees the answer in the widget live — with offline delivery and no visitor message history stored server-side."*

---

## Architecture decisions — asked & answered

### Q1. What is the end-to-end flow?

1. Visitor opens the widget → sends a message via **HTTP `POST /v1/messages`**.
2. Server validates (size, schema, honeypot, origin), rate-limits, then forwards to enabled integrations through the adapter registry.
3. The Telegram adapter creates a forum topic per conversation and sends the message.
4. Owner replies in Telegram.
5. Telegram webhook receives the reply, verifies the per-integration secret, and deduplicates `update_id`.
6. If the visitor's WebSocket is open → push `owner.message` instantly. If not → **enqueue** a pending reply.
7. On reconnect, the visitor socket replays pending replies and purges them.

**Why this split:** *send* over HTTP (client-initiated, fits REST APIs), *receive* over WebSocket (server-initiated push, no polling).

Source: `server/routes/messages.py`, `server/integrations/router.py`, `server/routes/webhook.py`, `server/routes/websockets.py`.

---

### Q2. How does the channel abstraction work?

- One `IntegrationAdapter` ABC with `deliver(event, conversation)` plus webhook hooks.
- Adapters: `TelegramAdapter` (active), `DiscordAdapter`, `SlackAdapter` (dormant).
- Registry in the `ADAPTERS` dict, keyed by provider name. Adding a channel = one new adapter + registration.
- The router calls `build_adapter(integration)`, then `deliver()`.
- Each adapter handles token decryption, API calls, and conversation routing.
- `set_http_client()` is an explicit adapter hook so the router can inject a test/lifecycle HTTP client without overwriting adapter internals (e.g. Slack's SDK client).

Source: `server/integrations/base.py`, `server/integrations/router.py`.

---

### Q3. Why a storage abstraction with three backends?

- One `Storage` ABC with **Memory** (tests), **SQLite** (self-host default), and **Supabase** (hosted).
- One shared test suite exercises the core behavior; swapping persistence is a config change.
- Visitor messages are relayed, never persisted. Conversations store routing handles (Telegram topic id), and pending replies are stored only until delivered.

Source: `server/services/base_storage.py`, `storage.py`, `memory_storage.py`, `sqlite_storage.py`, `supabase_storage.py`.

---

### Q4. How do offline replies work?

- When the visitor's socket is not open, the webhook calls `enqueue_reply(conversation_id, text)` → stored in `pending_replies`.
- On WebSocket connect, the server selects pending replies for that conversation, pushes each as `owner.message`, and **deletes** the delivered rows.
- Expired rows are garbage-collected after a 7-day TTL (`PENDING_TTL_SECONDS`).

Source: `server/routes/webhook.py`, `server/routes/websockets.py`.

---

### Q5. How does the owner dashboard work?

- The React SPA at `/dashboard` talks to the JSON API under `/api/*`.
- **Session cookie:** signed HMAC token in the `peekaboo_session` cookie, 14-day TTL, httpOnly.
- Owner can sign in with Google/GitHub OAuth or paste an API key.
- Owners can create sites, edit allowed origins, customize widget settings, and connect Telegram.
- First-time OAuth signup creates an `owners` row, mints one API key shown once, and stores only its hash.

Source: `frontend/src/`, `server/routes/api.py`, `server/routes/auth.py`, `server/services/session.py`.

---

### Q6. What security controls exist?

- **Signed visitor tokens:** `base64(payload).HMAC-SHA256(secret)` with a 15-minute TTL; binds the token to `(site_id, visitor_id)`.
- **Origin checks:** allowed-origin allowlist (exact, `*.subdomain` wildcards, dev localhost).
- **Encrypted credentials:** bot tokens encrypted with **Fernet** (`ENCRYPTION_KEY`) before storage; decrypted only at send time.
- **Hashed API keys:** only SHA-256 hashes are stored; revoked by setting `revoked_at`.
- **Session cookies:** HMAC-signed, httpOnly, SameSite=Lax.
- **Webhook verification:** Telegram `X-Telegram-Bot-Api-Secret-Token`.
- **Rate limiting:** per-IP, per-site, per-visitor sliding windows.
- **Startup validation:** production refuses to boot without `ENCRYPTION_KEY`/signing secret.
- **Privacy by design:** visitor messages are never stored server-side.

---

### Q7. Why bundle the widget into one JS file + Shadow DOM?

- **Single `<script>` install** — trivial for any site.
- **Shadow DOM** isolates the widget's CSS/HTML from the host page → no style bleed.
- The widget fetches `/v1/widget/config/{site_id}` for title, greeting, placeholder, and accent color.
- `scripts/build_widget.py` inlines HTML/CSS/JS into `pboo.bundle.js`. Edit sources → run the script to regenerate.
- Reconnects use exponential backoff. Message content is kept in memory only.

Source: `server/widget/pboo.js`, `scripts/build_widget.py`.

---

## Data-flow diagram

```mermaid
flowchart TD
    subgraph VISITOR_SIDE["Visitor browser"]
        V[Widget in Shadow DOM<br/>server/widget/pboo.js] -->|1. visitor.connected w/ signed token| WS_SOCK
        V -->|2. HTTP POST /v1/messages| MSG_ROUTE
    end

    subgraph SERVER["Peekaboo server (FastAPI)"]
        MSG_ROUTE[POST /v1/messages<br/>server/routes/messages.py] -->|validate + origin + rate-limit| DELIVER
        DELIVER[deliver_to_site<br/>server/integrations/router.py] -->|get_or_create_conversation| CONV[(conversations)]
        DELIVER --> TELEGRAM

        TELEGRAM[TelegramAdapter<br/>server/integrations/telegram.py]

        WS_SOCK[WS /ws/visitor/{site}<br/>server/routes/websockets.py] -->|pending replay| PENDING[(pending_replies)]
        WS_SOCK -.->|deliver again to visitor| V

        WEBHOOK_T[POST /v1/telegram/webhook<br/>server/routes/webhook.py] -->|dedup update_id| UPD[(telegram_updates)]
        WEBHOOK_T -->|match integration + thread| CONV
    end

    subgraph EXTERNAL["External channels"]
        TG[Telegram<br/>Topics-enabled group]
    end

    TELEGRAM -->|3. createForumTopic / sendMessage| TG
    TG -.->|4. webhook callback| WEBHOOK_T
    WEBHOOK_T -->|5. owner.message to socket| WS_SOCK
    WEBHOOK_T -->|5b. enqueue if offline| PENDING

    classDef storage fill:#eef3f5,stroke:#8aa4b0;
    class CONV,PENDING,UPD storage;
    classDef ext fill:#fdf0ea,stroke:#d98a63;
    class TG ext;
```

---

## Key file map

| Concern | File | Purpose |
|---------|------|---------|
| Visitor widget | `server/widget/pboo.js`, `widget.html`, `styles.css` | Send via fetch, receive via WS, reconnect, config, Shadow DOM |
| Widget bundle | `scripts/build_widget.py` | Inline HTML/CSS/JS → `pboo.bundle.js` |
| Receive message | `server/routes/messages.py` | Validate, honeypot, origin, rate-limit, deliver, mint token |
| Delivery router | `server/integrations/router.py` | ADAPTERS registry, dispatch to adapters |
| Telegram adapter | `server/integrations/telegram.py` | Token decrypt, webhook set, topic create, send, stale-thread heal |
| Telegram webhook | `server/routes/webhook.py` | Secret auth, dedup, route reply back, offline enqueue, GC |
| Visitor WebSocket | `server/routes/websockets.py` | Token auth, socket registry, pending replay, WS rate limit |
| Dashboard SPA | `frontend/src/` | Login, sites, site settings, channels, snippet |
| JSON API | `server/routes/api.py` | Session-auth API for the SPA |
| Auth | `server/routes/auth.py` | OAuth (PKCE) + API-key login + session cookies |
| Session cookies | `server/services/session.py` | HMAC-signed cookies for owner auth |
| Storage interface | `server/services/base_storage.py`, `storage.py` | Pluggable backends + facade |
| Backends | `memory_storage.py`, `sqlite_storage.py`, `supabase_storage.py` | Memory / SQLite / Supabase |
| Schema | `supabase_schema.sql` | Tables, atomic counters, RLS |
| Security | `server/services/signing.py`, `domain.py`, `crypto.py`, `security.py`, `session.py` | Tokens, origins, Fernet, key hashing, sessions |
| Rate limit | `server/services/ratelimit.py`, `server/state.py` | Sliding-window limiter |

---

## Gotchas / things to improve

- **Rate limiter is process-local** — move to Redis before scaling workers.
- **No server-side visitor history** — messages are relayed, not stored; only pending owner replies are retained.
- **Telegram requires a topics-enabled supergroup** — `createForumTopic` fails cleanly otherwise.
- **Discord/Slack are dormant** — the adapters and tests exist, but the API rejects creating those channels until they are re-enabled.
