# OAuth URL Configuration

Peekaboo uses Supabase Auth for Google/GitHub OAuth. Sign-in is optional; API-key
login works without OAuth configured. The server also supports a developer-mode
fallback when Supabase is not configured.

## Google Cloud Console

Authorized redirect URI:

```
https://<your-project-ref>.supabase.co/auth/v1/callback
```

> Google always redirects to Supabase. Supabase then forwards to the `redirect_to`
> URL supplied by Peekaboo.

## GitHub OAuth App

Authorization callback URL:

```
https://<your-project-ref>.supabase.co/auth/v1/callback
```

## Supabase Dashboard

Set the **Site URL** to your Peekaboo origin and add redirect URLs:

```
https://<your-peekaboo-host>/auth/oauth/callback
http://localhost:8000/auth/oauth/callback
```

The server redirects to `/dashboard` after a successful callback. First-time
owners land on `/dashboard?welcome=1&key=...` once so they can save their API key.

## Environment variables

```bash
PEEKABOO_SERVER_URL=https://<your-peekaboo-host>
SUPABASE_URL=https://<your-project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
GOOGLE_CLIENT_ID=<optional>
GOOGLE_CLIENT_SECRET=<optional>
GITHUB_CLIENT_ID=<optional>
GITHUB_CLIENT_SECRET=<optional>
```

`SUPABASE_ANON_KEY` is not used by the server; the SPA authenticates through
Peekaboo's own session cookie.

## OAuth flow

```
1. Browser opens:      /auth/oauth/start?provider=google
2. Server builds:      redirect_to=<PUBLIC_BASE_URL>/auth/oauth/callback?state=xxx
3. Supabase authorize: <SUPABASE_URL>/auth/v1/authorize?...&redirect_to=...
4. Provider callback:  <SUPABASE_URL>/auth/v1/callback?code=xxx
5. Supabase callback:  <PUBLIC_BASE_URL>/auth/oauth/callback?state=xxx&code=xxx
6. Server exchanges code, sets the session cookie, redirects to /dashboard
```

The provider is stored with the PKCE state, so callback attribution is correct.

## Checklist

- [ ] Google/GitHub redirect URI points at Supabase's `/auth/v1/callback`
- [ ] Supabase redirect URLs include `/auth/oauth/callback` for local and production
- [ ] `PEEKABOO_SERVER_URL` (or `PUBLIC_BASE_URL`) matches the environment
- [ ] At least one provider's client id/secret is set, or API-key login is used
