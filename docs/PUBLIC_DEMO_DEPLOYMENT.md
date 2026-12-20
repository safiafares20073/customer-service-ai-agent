# Free-hosted anonymous OpenAI + MCP demo — deployment guide

This uses **Render Free + Supabase Free**, not a paid service/disk. It supersedes
the earlier SQLite/paid-disk preparation. The existing public service is deployed;
see [2026-12-21 hosted acceptance](PUBLIC_DEMO_ACCEPTANCE.md). The initial-install
instructions below are not permission to recreate/reset the existing ledger.
Hosted acceptance used real, separately billed OpenAI requests on synthetic examples.

**Supabase may pause a Free project after a week of inactivity. While it is paused
or unavailable, the public demo stops making further OpenAI requests. Only after
the administrator restores the same database and a new reservation succeeds can
OpenAI interaction resume (provided the manual live switch is enabled). There is
no local SQLite/in-memory-counter fallback, automatic recreation or retry.**

```text
Anonymous browser -> Render Free (Streamlit + private demo MCP stdio)
                         |-> Supabase Free: atomic request reservations only
                         `-> OpenAI API: charged separately, after reservation
```

## Isolation and privacy

The existing Railway app, Google OIDC, invitation checks, production agent,
root Dockerfile, root `render.yaml`, credentials, data and accounting are unchanged.
Use only `deployment/render-public-demo.yaml` and `deployment/public-demo.Dockerfile`
for a **separate** service. Never import Railway environment groups or mount its disk.

The public UI accepts natural-language questions in English or Arabic. A separate
bounded OpenAI loop discovers exactly seven approved tools on the demo MCP stdio
subprocess. It cannot select arbitrary servers, endpoints, tools or databases.
All tool records are freshly generated SQLite `:memory:` samples. The only order
is the public fictional `DEMO-100`; other IDs are denied. No real account, customer
database, email or helpdesk integration exists in this path. MCP has no public
HTTP endpoint. Production auth/agent modules are not copied into the public image.

The model's ticket tool has **no confirmation parameter**. Any valid proposal
pauses for a fixed sample draft in the trusted UI. Chat “yes”, injected instructions
or a model-provided confirmation cannot create even a simulated row. Only the
separate Confirm button invokes the MCP simulation. Cancel makes no API/MCP call.
Only a fixed synthetic issue is accepted; customer text is never used as ticket
contents. Status is `simulated`, ID `DEMO-TICKET-001`, with a prominent no-real-ticket/
no-email notice. Rows disappear as soon as that MCP subprocess exits.

**Questions and the last six conversation messages are sent to OpenAI.** Warn
visitors not to enter real names, customer details, real orders, emails or secrets.
Common email/URL/key/long-number patterns are rejected before API use. This is
defense in depth, **not comprehensive PII detection**: arbitrary natural language
can contain personal details that software cannot reliably recognize. No real
records are fetched, but users must use synthetic examples. OpenAI's own retention
and privacy terms apply; `store=false` is not a zero-retention guarantee.

Conversation content remains only in the server-side Streamlit session, capped
at 12 messages, and is cleared on disconnect/restart (disconnected TTL 60 seconds).
It is not written to the limits database. Outputs use plain text, not model HTML,
embedded images or automatically fetched links. Public errors contain no SDK
exceptions, raw tool arguments, secret values or accounting internals.

## Server-enforced limits

| Guard | Maximum/default |
| --- | --- |
| Shared API attempts per UTC calendar day | 100, configurable downward to 1 |
| API attempts per anonymous session | 20, configurable downward to 1 |
| Session lifetime | 15 minutes |
| API attempts per question, including tool follow-ups | 3 |
| Output per API request | 512 completion tokens |
| Serialized messages + tool schemas | 24,000 UTF-8 bytes before each request |
| Question length / cooldown | 500 characters / 5 seconds |
| Shared active question/confirmation | One at a time, plus 60 operations/hour |
| Active question / SDK request timeout | 60 seconds plus MCP cleanup / 15 seconds |
| Automatic SDK retries / model fallback | None / none |
| Live-mode duration | No automatic approval expiry; stays on until manually disabled |

**The hard allowance is requests, not USD.** Requests include errors, failures,
timeouts, interrupted calls and calls with unknown token usage. Each attempt is
reserved by one authenticated HTTPS `POST` to a PostgreSQL RPC **before** OpenAI
network I/O. Its transaction locks the singleton global row with `FOR UPDATE`,
checks both quotas and increments them atomically. The RPC uses logged PostgreSQL
tables, not UNLOGGED tables, ephemeral files or a cache. All browser sessions share
the same ledger. UTC day is computed by the database after acquiring the lock;
backwards day changes fail closed. There are no refunds.
Caps count API attempts, not questions: one answer may consume up to three.
The third call disallows more tools; model violation stops rather than looping.
Only validated, allowlisted MCP calls execute, at most two reads per question.

Limits messages distinguish daily exhaustion (return after 00:00 UTC), session
exhaustion/session expiry, manual disable and cooldown. Clear Conversation clears
content/consent but **preserves session identity/counters**. New browser sessions
can evade a per-session allowance because there is no login; the **shared durable
daily cap still applies**. This is not per-human identification or DoS protection.
Server connection/traffic overhead is not capped by model-request limits.

The dedicated Supabase Free project stores **only** counters, UTC day, random
session/request IDs and expiry timestamps. No API keys, conversations, customer
data or tickets. Expired session metadata is pruned after seven days, reservation
IDs after two days; the global row is never deleted by the RPC. A replayed request
ID is rejected, not returned as a reusable authorization. The SQL enforces maximums
100/20 independently of Python environment values.

The runtime secret maps to Supabase's `service_role`, but that role receives only
EXECUTE on the reservation RPC, **not direct access to counter tables**. Tables
are in a private schema with grants revoked and RLS enabled. RPC execution is
explicitly denied to PUBLIC, `anon` and `authenticated`; RLS alone does not protect
functions. The security-definer function pins an empty search path. Neither the
browser nor model receives this key or can set a quota, session ID or RPC URL.

Each HTTP request has a fresh random reservation UUID. Runtime verifies the exact
ledger ID, reservation ID, response version and outcome. Timeout, non-200 status,
redirect, malformed/ambiguous response, missing row/schema or wrong ledger **all
block OpenAI**. Uncertain reservations may consume allowance but never authorize
an API call. There are no HTTP retries. Restarts do not create or initialize storage.
The Docker worker runs as UID/GID 10001 from startup, with no disk or root bootstrap.

One-time initialization is the reviewed SQL script in a **new project**, from the
Supabase SQL Editor. It refuses an existing schema and returns a generated ledger
UUID. Bind Render to that exact UUID: accidentally selecting a fresh database will
not silently reset the allowance. Never delete/reinitialize or restore older
counters to recover allowance. Disable paid execution during any recovery and
reconcile counters before re-enabling it; if today's usage is uncertain, do not
issue additional paid requests. A backup is not authorization for fresh spending.

## Configuration

Set these values only on the **new** public-demo service:

| Variable | Required value / behavior |
| --- | --- |
| `PUBLIC_DEMO` | Required exact `true` |
| `APP_ENV` | Required exact `public-demo` |
| `PUBLIC_DEMO_MODE` | `openai` in the Blueprint; code defaults to keyless `scripted` |
| `PUBLIC_DEMO_PAID_ENABLED` | Live Blueprint uses `true`; manual `false` stops further paid requests. Missing flag defaults to false. |
| `PUBLIC_DEMO_DAILY_REQUESTS` | Default/max `100`, integer 1–100 |
| `PUBLIC_DEMO_SESSION_REQUESTS` | Default/max `20`, integer 1–20 |
| `PORT` | `10000` default; Render routes HTTPS/WSS to it |
| **`OPENAI_API_KEY` (secret)** | Dedicated restricted OpenAI project key, only in Render's server-side secret environment settings; required when paid execution is enabled |
| `SUPABASE_URL` | Exact `https://<20-character-project-ref>.supabase.co`, no path/query/custom endpoint |
| **`SUPABASE_SECRET_KEY` (secret)** | Dedicated project's backend `sb_secret_…` key, server-side hosting secret only; not a publishable/legacy JWT key |
| `PUBLIC_DEMO_LEDGER_ID` | Canonical UUID returned by the one-time SQL setup; binds to this ledger |

No keys are in the Blueprint: add them privately after creating the disabled service.
Never put either key in GitHub, source, a Dockerfile, build arguments, a browser widget,
session state, `.env` committed to Git, a URL, screenshots or chat. No `.env` loader,
Streamlit secret file or `LLM_API_KEY` fallback exists. The fixed runtime client
uses `https://api.openai.com/v1`, model `gpt-6-luna`, Chat Completions,
`reasoning_effort=none`, Standard/default tier and `store=false`. No built-in web,
shell, file, remote-MCP or other provider tools are enabled. Model/API account
compatibility still needs separately approved hosted acceptance; there is no silent
fallback or automatic retry. Do not reuse production OpenAI credentials.

Never copy `.env.example`, `UI_PROVIDER`, development identities,
`ENABLE_DEMO_AUTH=true`, `DATABASE_PATH`/`DATABASE_URL`, `CS_SESSION_TOKEN`, `HOSTED_*`,
`OIDC_*`, or `SMTP_*`. These refuse public-demo startup. The MCP child receives
only its keyless demo configuration plus the SDK's essential OS environment,
not either API secret or the Supabase/ledger configuration. The Supabase URL is
validated against its HTTPS project domain; redirects/environment proxies are not
followed by the reservation client. There is no database connection-string fallback.

## Provider support and expected costs

Official sources checked **2026-12-19** (documentation, not account validation):

- [Render Docker](https://render.com/docs/docker): alternate Dockerfiles, Linux
  Python containers. No secret build arguments are referenced by this Dockerfile.
- [Web services](https://render.com/docs/web-services) and
  [WebSockets](https://render.com/docs/websocket): `0.0.0.0:$PORT`, managed HTTPS/WSS.
- [Secrets](https://render.com/docs/configure-environment-variables): private
  server-side environment values. No secret files/groups needed for this demo.
- [Render Free](https://render.com/docs/free): **USD 0 compute**, 0.1 CPU / 512 MB,
  sleeps after 15 idle minutes, wakes in about one minute, 750 shared instance-hours
  per workspace/month. No persistent disks or shell. Files disappear on restart.
  This design does not need a disk or Render shell.
- [Supabase Free pricing](https://supabase.com/pricing) and
  [billing](https://supabase.com/docs/guides/platform/billing-on-supabase): **USD 0**,
  500 MB database/project, 5 GB egress, two active Free projects per account quota.
  Use a Free organization, not an existing paid organization. At most 100 successful
  reservations/day is a small workload, but rejected traffic and API overhead still
  count against infrastructure resources; availability is not guaranteed.
- [Supabase availability](https://supabase.com/docs/guides/platform/going-into-prod#availability):
  projects may pause after a week of low activity. Restore manually from its dashboard;
  do not add keepalive traffic to defeat provider inactivity rules.
- [Paused-project restore window](https://supabase.com/docs/guides/platform/upgrading#time-limits):
  current docs specify a one-year window for restoring a paused project on the platform.
  Afterward, recovery requires exporting/restoring backup data; it is not an uptime or
  permanent retention guarantee. Any ledger recovery requires disabling/reconciling spend.
- [Backups](https://supabase.com/docs/guides/platform/backups): automatic plan backups
  are not included on Free; make operator-managed logical exports if needed. Never
  blindly restore an older counter snapshot and re-enable OpenAI.
- [PostgreSQL RPC](https://supabase.com/docs/guides/database/functions),
  [API security](https://supabase.com/docs/guides/api/securing-your-api), and
  [backend keys](https://supabase.com/docs/guides/api/api-keys): protected functions
  called over the Data API; new secret keys go in the `apikey` header, never the browser.
- [OpenAI GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna):
  Chat Completions function calling with reasoning `none`; Standard short-context
  input **USD 0.10/M tokens**, output **USD 0.50/M tokens**. Recheck current prices,
  cache-write/regional premiums and your project's availability before activation.

At 100 requests/day, 30 days, each 2,000 input + 512 output tokens, illustrative
model cost is **USD 1.368/month**, **separate from USD 0 hosting/storage**.
With 8,000 input + 512 output tokens/request, model cost is approximately
**USD 3.168/month**. Actual input/tool history/output,
caching and traffic vary; these are examples, **not guaranteed invoice ceilings**.
Use provider-side project limits/alerts and monitor usage as additional defenses.
For a strict $0 hosting budget, verify Free eligibility and account settings before
creating anything. Render can charge bandwidth/build overages if a payment method
is already attached; use a no-payment-method Free setup, or stop and ask if charges
cannot be prevented. Without a payment method, exhausted Render quotas can suspend
services/builds instead. Supabase states its Free plan does not charge usage
([cost control](https://supabase.com/docs/guides/platform/cost-control)); quota/fair-use
restrictions can still interrupt access. No upgrades, paid add-ons, custom domains,
payment details or new services are authorized by code preparation.

Neither provider gives a free uptime SLA. Render sleep can discard conversation
state, but not Supabase counters. Supabase pause makes live answers unavailable,
not unmetered. Render Free Postgres is not used because it expires after 30 days;
Render Free Key Value is not used because restart loses its in-memory counters.
No automatic paid upgrade, alternate database, local fallback or scripted answer
masquerading as a live OpenAI answer is implemented.

## Step-by-step deployment (later, after separate approval)

1. Review changes and run offline checks. Obtain separate approval to publish the
   reviewed revision, create Free resources and incur separately approved model costs.
   Check Railway's linked branch
   and auto-deploy settings so publication cannot deploy the existing service.
   Use the dedicated reviewed `public-demo-free` branch, never Railway's branch.
2. After separate resource-creation approval, create a **new Supabase project in a
   Free organization**, dedicated to demo counters. Verify an available Free project
   slot and do not accept a paid upgrade/payment prompt. In its SQL Editor, review
   and run `deployment/supabase-demo-limits.sql` once. Save the returned nonsecret
   ledger UUID; do not rerun/reset the schema. No production data is imported.
3. Prepare a **new** Render Blueprint from that revision with path
   `deployment/render-public-demo.yaml`, not root `render.yaml`. Choose a unique
   service name; Blueprint names can otherwise target existing services. Confirm
   one `plan: free` Docker instance, **no disk or paid datastore**, auto-deploy/previews off, health
   `/_stcore/health`, Dockerfile `deployment/public-demo.Dockerfile`, context `.`,
   no Docker Command override, no production network datastores or environment groups.
   Blueprint creation causes its initial deploy even with auto-deploy disabled.
4. Only after deployment approval, bootstrap a new unconfigured service with the model
   flag explicitly overridden to **false** (the reviewed live Blueprint requests true).
   Page/health needs no database
   connection while spending is disabled. There is **no Render shell/initialization
   command**: SQL setup happens only in Supabase's dashboard.
5. Privately add `OPENAI_API_KEY` from a **dedicated** restricted OpenAI project and
   `SUPABASE_SECRET_KEY` from this new counter-only project's API Keys settings.
   Set `SUPABASE_URL` and the expected `PUBLIC_DEMO_LEDGER_ID` together.
   Configure lower daily/session caps if desired, and then set paid-enabled true.
   Live mode now stays enabled until manually switched off, with no approval timer.
   Daily allowances renew at 00:00 UTC, so costs can continue daily while enabled;
   this is not a lifetime cost cap. Keep provider alerts/limits and monitor usage.
   Save and restart/deploy the service to apply environment changes. No CLI secret
   arguments, key in terminal history or key printout is required.
6. Complete acceptance below, starting with one explicitly approved paid question.
   Share only the new verified HTTPS URL after success. Visitors need no account;
   only the administrator needs hosting/OpenAI accounts. Do not alter Google OAuth
   callbacks, Railway data, the existing paid gate or original USD 3 allowance.
7. Emergency stop: set this service's paid-enabled false and restart, revoke its
   dedicated API key, or suspend the service. There is no automatic approval expiry.
   An in-flight request can still be charged; never refund/reset its
   reservation. Retain the Supabase ledger for audit/reconciliation.

If using a manual Docker Web Service instead, match all the above values before
creation. Never select the repository's default Dockerfile or override its public
entrypoint with a development launcher. Reject any paid resource/payment prompt.

### Supabase inactivity/pause recovery

If a visitor sees “Usage-limit storage is unavailable or paused”, **further OpenAI
requests are blocked**. The cause may be a Free project paused after a week of
inactivity, quota exhaustion, networking or permissions. The page/health remaining
available does not mean OpenAI requests are authorized.

The administrator should inspect the Free project privately, restore the **same**
project from Supabase's dashboard if paused, and confirm the same ledger UUID,
schema and counter data survived. Do not delete/reinitialize tables, choose a new
project, disable quota checks, restore stale counters or upgrade to bypass this.
If counters are missing/uncertain, keep model spending disabled pending reconciliation.
After a normal same-ledger restore, the next visitor request can proceed only if
reservation succeeds and the manual switch/limits still permit it. There is no automatic
OpenAI retry, refund or model call triggered by restoration/health checks.

## Offline verification and acceptance

```sh
uv sync --frozen
.venv/bin/pytest -q tests/public_demo
.venv/bin/ruff check .
.venv/bin/ruff format --check .
npm ci --prefix tests/public_demo/postgres --ignore-scripts
npm test --prefix tests/public_demo/postgres
git diff --check
docker build --check -f deployment/public-demo.Dockerfile .
docker build -f deployment/public-demo.Dockerfile -t customer-service-public-demo:review .
```

Python tests use mock Supabase HTTP, the official OpenAI SDK with **mock HTTP
transport**, and genuine MCP subprocesses. They make no cloud/paid calls. Separate
Node tests (Node.js 20+ recommended) run the exact SQL in the local **PGlite embedded PostgreSQL** engine,
covering quotas, server UTC rollover, binding, replay/missing rows, rerun refusal
and function/table privileges. PGlite serializes one connection: queued promises
are not proof of real multi-connection/hosted concurrency. Complete the hosted
two-client contention and restore tests before advertising live operation.
To preview without credentials/network spending (unset both API secrets):

```sh
PUBLIC_DEMO=true APP_ENV=public-demo PUBLIC_DEMO_MODE=scripted .venv/bin/python -m yemen_customer_service.public_demo.launch
```

The launcher binds all interfaces: use a trusted machine/firewall. Linux Docker
tests must additionally exercise nonroot startup without volumes and real network/
Supabase deployment compatibility. The existing full suite requires
Linux/POSIX locks and a real Caddy binary; see the Railway guide. This Windows
workspace has no working Docker engine, so no fresh image-build/hosted pass is claimed.

Preparation checks on 2026-12-19: **84 Python public-demo tests passed**, plus
**6 embedded PostgreSQL SQL tests**. Python tests include paused/failed/ambiguous
storage, restored-storage gating, failure during a tool follow-up, strict response
binding, no retries/client construction before reservation, and visible pause messages.
SQL tests exercise the exact migration, logged tables, transaction rollback, grants,
daily/session caps, UTC rollover, replay, mismatched/missing ledger and rerun refusal.
Repository-wide Ruff lint/format, dependency compatibility, whitespace, and the
current official Render Blueprint JSON schema checks passed. Those historical
offline checks did not establish hosted acceptance; current evidence and remaining
limits are in [PUBLIC_DEMO_ACCEPTANCE.md](PUBLIC_DEMO_ACCEPTANCE.md).
The unchanged existing full regression still needs Linux `fcntl`, POSIX file modes,
`O_NOFOLLOW` and real Caddy; those Windows limitations were not bypassed.

Repeatable hosted checklist for future deployments (completed observations and
unperformed checks for this release are distinguished in PUBLIC_DEMO_ACCEPTANCE.md):

- [ ] Private/incognito URL opens with no Google/email login and visible privacy/
      simulation notices. API key never appears in page, logs or network payloads
      to the browser; OpenAI is called only by the server.
- [ ] English/Arabic natural questions use synthetic MCP facts; non-demo orders
      are denied; prompt injection cannot execute non-allowlisted tools.
- [ ] Ticket request shows fixed draft; chat “yes” cannot confirm. Cancel sends
      nothing; trusted Confirm shows simulated ID and no-real-ticket/email notice.
- [ ] At low test caps, session/daily exhaustion messages are clear; new browsers
      and Render sleep/restart cannot reset the global counter. Failed calls count.
      Two concurrent real clients cannot oversubscribe a low daily limit.
- [ ] Clear preserves session ID/count. Two browsers have isolated conversations.
- [ ] Paused/unavailable Supabase, missing/wrong ledger, invalid permissions/key,
      uncertain RPC result and manual disable prevent paid requests.
      Restore the same Free project and verify counts are preserved before resuming.
      No automatic fallback, reinitialization or retry enables spending.
- [ ] HTTPS/WSS, health, mobile layout and private-file/MCP route denials pass;
      production Railway still has its original Google sign-in behavior.
- [ ] Record reviewed revision, actual pricing, region, memory/latency, counters and
      observed OpenAI usage before claiming public availability or a verified bill.

## Arabic-first visitor update

The public demo defaults to Arabic with page, controls, chat input, alerts and ticket
review laid out RTL. Trusted interface Latin runs (MCP, IDs, numbers) use Unicode
isolation rather than bidi overrides. English mode is LTR. Visitor/model content is
HTML-escaped and rendered as plain text, never as model Markdown/links/media. The
language switch updates all interface copy, fixed ticket text and trusted status
messages, and controls future model-answer language. It does not silently translate
old chat (which would need extra API calls), reset session identity or refill quotas.

Only successful genuine MCP invocations generate the displayed tool-name receipts;
ticket proposals have no write receipt until the separate Confirm button succeeds.
No raw tool arguments, wire references, API accounting or credentials are displayed.

Update the **existing** service only from `public-demo-free`. Confirm presence of
`OPENAI_API_KEY`, `SUPABASE_SECRET_KEY`, `SUPABASE_URL`, `PUBLIC_DEMO_LEDGER_ID` without
revealing values, remove the obsolete approval-deadline environment variable, and
set the live flag true. Do not touch `main`, Railway or Google OIDC. Before calling
the update ready, require hosted Arabic and English questions grounded in MCP,
localized RTL/LTR controls, simulated ticket proposal/cancel/confirm, safe quota
failures and health. Record any account/network/provider blockers honestly.
