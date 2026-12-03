# Peekaboo Privacy

Peekaboo is designed to collect the minimum amount of data required to connect a
website visitor with the website owner.

## What we store

**Visitors**

- A signed visitor token with a short TTL. It is generated client-side and proves
  which conversation a visitor belongs to; it is not tied to a personal account.
- Reconnect batching so visitors receive replies they missed while offline. These
  pending replies contain owner reply text only and are deleted after delivery.
- Privacy-safe per-site counters (messages received, replies sent,
  last-message timestamp) — never message content.
- Visitor messages are relayed to the configured Telegram channel and are not
  written to Peekaboo's database.

**Owners**

- An owner id and a per-owner API key (stored hashed).
- Sites the owner creates, including the allowed website origin(s) and any widget
  configuration.
- Telegram integrations: a bot token (encrypted with `ENCRYPTION_KEY`), the
  destination chat id, and a webhook secret.

## What we do not store

- No visitor name or email in the database. An optional display name is sent to
  the owner's Telegram channel and kept only in the visitor's browser storage.
- No visitor message history. The widget keeps chat messages in memory only and
  clears them on reload.
- No IP-address logs.
- Site stats are aggregate and never contain chat content.

## Network behavior

- The visitor widget sends messages over HTTPS and listens on WebSocket `wss://`.
- The widget stores a random visitor id and optional display name in
  `localStorage`; message content is not written to `localStorage`.
- Replies are delivered from your Telegram group chat back to the widget through
  the server; the server only relays the reply text to the matching conversation.
- Webhook requests are verified with a per-integration secret token; server
  responses and the widget honor rate limits and size caps noted in the README.

## Retention

Pending replies are held only until the visitor is reachable again and are then
deleted. Aggregate per-site counters are retained for display as long as the site
exists.

For any data-deletion or privacy request, contact the operator of the Peekaboo
instance you use.