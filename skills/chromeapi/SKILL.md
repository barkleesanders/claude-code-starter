---
name: chromeapi
user-invocable: true
description: Capture a site's internal API routes from your REAL logged-in Chrome and replay them browserless (kuri/unbrowse-style, all local). The deeper-level API layer on top of your browser-automation CLI. Invoke as /chromeapi when the user wants to record the XHR/fetch calls a page makes and re-fire them as plain HTTP with their real cookies — no browser, no telemetry. /chrome (your browser-automation CLI) remains the tool for ordinary page driving.
---

# /chromeapi — capture & replay a site's internal API (on your real Chrome)

The **deeper-level API layer** built on top of `/chrome`. Same real logged-in
Default-profile Chrome — but instead of clicking/reading a page, it **records the internal
API calls the page fires** into a manifest, then **replays them browserless** as plain `curl`
using your real Chrome cookies. This is the local, no-telemetry equivalent of unbrowse/kuri's
capture→replay trick (reverse-engineered 2026-07-22).

`/chrome` stays exactly as-is for ordinary driving (open/read/click/type/js/pdf/…).
`/chromeapi` is when the goal is **"find the API call and replay it without a browser."**

## Step 0 — does the site PUBLISH its API? Check before you capture anything

**Run this first, every time.** A capture window is a guess: you get only the endpoints the
page happened to fire in those N seconds, method+URL only, no schema. If the site publishes
a spec, that's the **entire API surface with parameter names, types and response schemas** —
strictly better data, in one request, with no browser.

Note this is the API analog of `/chrome`'s sitemap-first rule, **not sitemap.xml itself**.
A sitemap enumerates *pages*; it tells you nothing about an API. The right artifacts here
are OpenAPI/Swagger/GraphQL. (Do still glance at `robots.txt` — it sometimes names an
`/api-docs` path.)

```bash
# Prefer the logged-in browser CLI probe (robots/sitemap/OpenAPI/headers/scripts):
<web-cli> inspect https://<host>
# Old unbrowse MCP spec-discover is UNINSTALLED — do not invoke it.
# Unpublished / cookie-gated: <web-cli> capture <url> [--real-chrome]
#   or <api-capture> capture <url> [secs]
# HAR distill: <web-cli> distill <file.har>
```

Decision rule:
- **Spec found** → read it. You now have every route, its params and its response shape.
  Skip `<api-capture> capture` entirely and go straight to `curl` (still with real cookies for
  authenticated routes). This is also the only way to learn about endpoints the UI never calls.
- **GraphQL** (`/graphql` responds) → introspection may be enabled; that's the whole schema.
  Introspection is often disabled in production — if so, fall through to capture.
- **Nothing published** (the common case for consumer web apps) → proceed to `<api-capture> capture`
  below. That's the normal path, not a failure.

A 404 on all of the above is a 5-second answer, so there's no reason to skip it — and when
it hits, it saves the capture cycle *and* gives you schemas `<api-capture>` structurally cannot infer
(see the "Gap vs unbrowse/kuri" note below: `<browser-cli> intercept` surfaces method+URL, not bodies).

## The tool: `<api-capture>`

`<api-capture>`. Built on `<browser-cli> intercept` (capture) +
`~/tools/cookies-txt` (real-profile cookies) + `curl` (browserless replay). Nothing leaves the machine.

```bash
<api-capture> capture <url> [secs]   # open a bg tab in REAL Chrome, intercept the API calls it fires -> manifest
<api-capture> list                   # list captured domains
<api-capture> show <domain>          # print the endpoint manifest (JSON)
<api-capture> replay <domain> [n]    # browserless curl replay of GET endpoint(s), with real Chrome cookies
```

Manifests live in `~/.api-capture/<domain>.json`: `{domain, trigger, captured_at, endpoints:[{method,url,idempotency}]}`.

## How to run it

1. **Capture** — pick a URL that fires the API you want (the page, or the API URL itself). Give it
   enough seconds to let the page's XHRs fire (default 8):
   ```bash
   <api-capture> capture "https://app.example.com/dashboard" 8
   ```
   Report the endpoints it found (`<api-capture> show <domain>`). If it found 0, the page may fire its
   XHRs later than the window — re-run with more seconds, or point `capture` directly at the API URL.
2. **Replay** — re-fire the safe (GET) endpoints without a browser, using the user's real cookies:
   ```bash
   <api-capture> replay app.example.com
   ```
   This is step 3 of the web-lookup ladder (cached endpoint replay, no live browser) done against
   the user's OWN session.

## Rules & safety

- **GET-only auto-replay.** `<api-capture> replay` fires only `GET` endpoints. POST/PUT/DELETE/PATCH are
  listed but NEVER auto-fired — a mutation is an outward, irreversible action: show the exact
  request and get explicit per-action approval, then fire it by hand with `curl`.
- **Real cookies, local only.** `~/tools/cookies-txt` reads the Default profile's cookie SQLite +
  Keychain. Cookies never leave the machine. Only capture/replay sites the user is lawfully using
  their own account on.
- **One debugger per tab.** `<api-capture> capture` uses `<browser-cli> intercept`, which attaches `chrome.debugger`
  to a fresh background tab and closes it after — it won't fight a tab you're driving with `/chrome`.
- **Gap vs unbrowse/kuri (by design):** stores method+URL only — no response-schema inference or
  ranked semantic resolve, because `<browser-cli> intercept` surfaces method+URL, not response bodies. If
  schema inference is ever wanted, add `Network.getResponseBody` capture to your browser-automation CLI. Better than kuri
  in the way that matters here: it runs against the user's REAL logins (no separate auth step).

## When to use which

| Want to… | Use |
|---|---|
| inspect / fetch / capture / GET-replay / drive as one stack | a logged-in browser CLI (preferred for new work) |
| open/read/click/type/screenshot/PDF a page, run JS | `/chrome` |
| record a site's internal API calls and replay them browserless | `<web-cli> capture` + `replay`, or this skill's `<api-capture>` |
| decompile a binary / RE how some app talks to its API | `/decompile` |
| turn a captured HAR/JSON into a **repeatable assert** (jsonpath on unwrap, status, body keys) | `hurl --test file.hurl` (installed 2026-08-14). Capture with `<har-recorder>`/`<api-capture>`/`<web-cli>`, flatten with `gron` to find the path, then write the Hurl file. Never commit the raw HAR. |
