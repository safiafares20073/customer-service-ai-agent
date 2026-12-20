# Customer Service AI Agent

LLM4Yemen Track B — Week 5 capstone. One bounded OpenAI agent discovers and calls
seven tools through the official MCP Python SDK, with SQLite memory, authorization,
audit logging, cost tracking and a bilingual Streamlit interface.

**Existing invite-only Railway app:** https://yemen-customer-service-review-production.up.railway.app

## Separate public demo (no sign-in)

A separate **OpenAI-powered natural-language** Streamlit + genuine MCP demo is
prepared for **Render Free + Supabase Free**, with no Google/email login. Only synthetic catalog/order
data is available, and tickets remain **SIMULATED**, requiring a separate Confirm
click. Railway, Google OIDC, the root Dockerfile and hosted settings are unchanged.
**Public URL:** https://customer-service-public-demo.onrender.com — the Arabic-first
live demo passed the hosted functional checks on **2026-12-21**. See
[public-demo acceptance](docs/PUBLIC_DEMO_ACCEPTANCE.md) for evidence and limitations;
availability remains subject to free-tier sleep, storage availability and quotas.

Live mode uses `gpt-6-luna`, with at most **100
API attempts/day shared across all visitors**, **20/session**, **3/question** and
**512 output tokens/request**, with no SDK retries. Limits can be lowered, not raised.
Supabase PostgreSQL holds request counters only, using an atomic protected RPC;
synthetic tool records and tickets remain in memory. **No paid service or persistent
disk is required.** Local ephemeral storage is never used for request counters.
A keyless scripted fallback remains
available with `PUBLIC_DEMO_MODE=scripted` and no paid settings or API key.

Arabic is the default, with RTL layout and isolated Latin identifiers such as MCP;
English switches the UI to LTR. The switch updates controls, notices and ticket
review, and sets the language of future answers without charging to translate old
messages. Visitor/model history remains as originally written. Successful MCP
calls show safe tool-name receipts, never raw arguments, credentials or debug data.

With `PUBLIC_DEMO_PAID_ENABLED=true`, live chat stays enabled **until manually
disabled**. There is no automatic approval expiry. The code still defaults a
missing flag to false and fails closed without valid configuration/storage.
OpenAI spending can recur every UTC day while enabled; the daily cap is not a
lifetime dollar budget. Disable by setting the flag to `false` and restarting,
revoking the dedicated key, or suspending the service.

**Supabase Free may pause after a week of inactivity. If Supabase is paused or
unavailable, the public demo stops making further OpenAI requests until storage
is restored and a new reservation succeeds.** There is no local-counter fallback,
automatic ledger creation or automatic retry. Render sleep/restarts cannot reset
the global allowance. Restore the same ledger; never recreate it to refill limits.

### Deploy later, only after reviewing and approving these changes

1. Review the diff and run the checks in
   [PUBLIC_DEMO_DEPLOYMENT.md](docs/PUBLIC_DEMO_DEPLOYMENT.md). After separate
   publication approval, make the reviewed revision available on a dedicated
   branch/fork; do not deploy the current upstream revision, which lacks these files.
   Check that publishing cannot trigger the existing Railway service's auto-deploy.
2. In Render, create a **new Blueprint**, select that reviewed branch, and set its
   Blueprint path to **`deployment/render-public-demo.yaml`**. Do **not** use the
   root `render.yaml` (the older authenticated deployment) or alter Railway.
3. Confirm one **Free Docker web service** (`plan: free`), a distinct service name, Dockerfile
   `deployment/public-demo.Dockerfile`, build context `.`, automatic deploys off,
   health path `/_stcore/health`, and **no disk or paid datastore**. Never attach
   production data, an environment group, or a paid resource.
   Creating a Blueprint starts its first deployment even with auto-deploy off;
   do not click create/apply until deployment is separately approved.
4. In a **new dedicated Supabase Free project**, later run the reviewed
   `deployment/supabase-demo-limits.sql` once through its SQL Editor. This creates
   logged tables and a protected atomic reservation function. It refuses an existing
   schema and never resets counters. Copy the returned ledger UUID into
   `PUBLIC_DEMO_LEDGER_ID`. Render Free has no shell; no Render initialization command
   or volume is needed. Then configure these server environment variables:

   | Variable | Value |
   | --- | --- |
   | `PUBLIC_DEMO` | `true` (required; missing/false refuses startup) |
   | `APP_ENV` | `public-demo` (required; never `development` or `production`) |
   | `PUBLIC_DEMO_MODE` | `openai` (Blueprint value; code defaults to keyless `scripted`) |
   | `PUBLIC_DEMO_PAID_ENABLED` | `true` in the reviewed live Blueprint; use `false` for unconfigured bootstrap or manual shutdown |
   | `PUBLIC_DEMO_DAILY_REQUESTS` | `100`, range 1–100 API attempts per UTC day |
   | `PUBLIC_DEMO_SESSION_REQUESTS` | `20`, range 1–20 API attempts per anonymous session |
   | `SUPABASE_URL` | Exact `https://<project-ref>.supabase.co`, dedicated demo project |
   | `PUBLIC_DEMO_LEDGER_ID` | UUID returned by the one-time SQL setup |
   | `PORT` | `10000` (default; Render forwards HTTPS/WebSockets to this port) |

   Required secrets for live use: **`OPENAI_API_KEY`** (dedicated restricted OpenAI
   project) and **`SUPABASE_SECRET_KEY`** (backend `sb_secret_…`, not a browser key).
   Set them **only** in this new service's Render secret environment settings.
   No key in source, Blueprint, Docker arguments, chat or GitHub.
   Never copy `.env.example`, Railway secrets, `DATABASE_PATH`, `HOSTED_*` or `OIDC_*`.
5. After separate approval, create the Free resources with model spending disabled.
   Verify account Free-plan eligibility and quotas; do not enter payment details
   or accept an upgrade. Set the two secrets, ledger configuration
   and paid-enabled flag privately, then restart. Never delete/reinitialize/restore
   older counters to recover allowance. The guide includes pause/recovery handling.
6. Test private-browser natural-language questions in English/Arabic, MCP grounding,
   denied non-demo orders, ticket draft → Cancel / Confirm, quota messages and
   restart persistence. Follow the full [guide](docs/PUBLIC_DEMO_DEPLOYMENT.md)
   before sharing the new `https://…onrender.com` URL.

For the existing demo, deploy **only `public-demo-free`** to
`customer-service-public-demo`, verify the four required variable names without
revealing their values, remove any obsolete approval-deadline variable, and enable
the manual flag. Do not modify `main`, the root Dockerfile, Railway, Google OIDC,
the hosted invitation list, existing data or the original production paid allowance.

Official docs checked **2026-12-19**: **Hosting and counter storage are USD 0/month
on Render Free + Supabase Free**. Render sleeps after 15 idle minutes and may take
about a minute to wake; its 750 monthly instance hours are workspace-wide. Supabase
Free includes 500 MB/project and may pause after a week of inactivity; manual
restoration is required, and automatic backups are not included. Both have quotas
and availability limits. Render can bill bandwidth/build overages on accounts with
payment methods: to keep hosting at $0, use a no-payment-method Free setup or stop
if account settings cannot prevent charges. Never accept paid resources or upgrades.

**OpenAI usage is separate, not free.** At 100 API calls/day with
2,000 input + 512 output tokens/call, OpenAI is approximately **USD 1.37/30 days**
at current Standard rates (USD 0.10/M input, 0.50/M output). This is an estimate,
not a monetary ceiling; actual token usage and applicable prices vary.
The enforced cap is **requests**, not invoice dollars. Recheck account pricing.

Local preview (Python 3.12; no paid calls):

```sh
uv sync --frozen
PUBLIC_DEMO=true APP_ENV=public-demo PUBLIC_DEMO_MODE=scripted .venv/bin/python -m yemen_customer_service.public_demo.launch
# Open http://localhost:10000; this launcher binds all interfaces, so use a trusted
# machine/firewall. Do not use the development --demo launcher for public hosting.
```

The remaining sections describe the **existing authenticated app**, not this new
anonymous public demo.

The owner reports a working Railway deployment with Google OIDC and real OpenAI
chat. This workspace cannot independently access its health endpoint (proxy CONNECT
403). The final changes below are offline-tested preparation for review, not an
automatic deployment. **The owner reports hosted ticket confirmation now works. The latest dark-theme,
assistant RTL and optional email invitation changes still need review and hosted
acceptance before final submission.**

## Architecture and tools

Browser -> invite-only Google OIDC -> trusted Streamlit controller -> single
OpenAI tool-calling loop -> genuine MCP stdio subprocess -> persistent SQLite.
Model arguments cannot establish identity, ownership or consent. MCP is private;
there is no public database or MCP endpoint and no package named mcp in this project.

| MCP tool | Purpose |
| --- | --- |
| list_products | Paginated public catalog summaries |
| search_products | Bounded catalog text search |
| get_product_details | Price, description and actual stock availability |
| get_store_policies | Returns, shipping, privacy and support policies |
| verify_order_access | Verify trusted authenticated ownership |
| get_order_status | Read a verified own order using a private scoped reference |
| create_support_ticket | Create an explicitly confirmed, idempotent ticket |

The synthetic catalog contains Example Headphones (USD 25, in stock), Example
Keyboard (USD 40, in stock), and Example Mouse (USD 15, out of stock). Returns
require the original receipt within 14 days. These facts come from MCP data, not
UI answer templates. List/search catalog entries do not establish stock: detail
tools must be consulted. No real customer data is used or requested.

## Run locally

Use Linux/WSL2, Python 3.12 and uv. POSIX process/file locks are required.
Dependencies are pinned in uv.lock; validation versions are in the final report.

```sh
uv sync --frozen
# Storage + genuine MCP only; no model request:
.venv/bin/customer-service-demo
# Loopback-only UI with clearly labeled scripted provider fixtures:
UI_PROVIDER=fixture APP_ENV=development .venv/bin/customer-service-ui --demo
```

Open http://127.0.0.1:8501 on the same machine. Choose English or العربية.
Development identities and their seeded orders are local-only; never expose this
launcher, its capabilities or development database publicly. Windows users should
run these commands in WSL2. Commands read environment variables; .env is not loaded
automatically. Use [.env.example](.env.example) only as an empty-credential template.

The hosted entrypoint is a separate Docker launcher: one Caddy proxy, private
Streamlit worker, one mounted disk and native OIDC. See
[Railway setup](docs/RAILWAY_DEPLOYMENT.md). No change to the existing live secrets,
Google configuration, volume, USD 3 approved global allowance or accounting was
made during this final task. Do not reapply new-deployment zero-budget defaults
to the already configured live service.

## Assessor access and walkthrough

An administrator can privately preapprove the professor's exact primary Google
email in HOSTED_REVIEWER_EMAILS_JSON and add it to Google Test Users if required.
Native cryptographically validated Google OIDC plus email_verified=true permits
first enrollment; subsequent authorization uses an immutable issuer/subject
principal binding. Existing HOSTED_REVIEWERS_JSON users continue unchanged.
No manual subject, tokens, passwords or new registration portal are needed.
See [private setup and migration](docs/PROFESSOR_ACCESS_AND_DARK_RTL.md).

Follow [FINAL_DEMO_GUIDE.md](docs/FINAL_DEMO_GUIDE.md) for administrator steps and a
five-task walkthrough covering catalog/stock/policies, Arabic, cancel, edit/confirm
and unauthorized order denial. Existing rate limits also apply to demonstrations;
logging out never resets the principal's allowance.

## Permissions, memory and spending

- Native OIDC plus invitation validation binds each principal. Login expires after
  at most 15 minutes; logout revokes capabilities and pending consent. No model
  message, chat “yes”, guessed order ID or unsigned header proves authorization.
- A ticket request must call create_support_ticket to produce an editable draft.
  Only the trusted Confirm control authorizes the exact payload. Edits invalidate
  old confirmation; Cancel writes nothing and makes no additional model call.
  Confirmation resumes the same task/counters, with server-side idempotence.
- SQLite scopes conversations, tasks and tickets by principal. Restart tests prove
  scoped memory and durable accounting. Production initializes public catalog
  data only, without demo identities or preloaded orders. Protected own-order
  success is tested locally; the public demo has no preloaded private orders.
- Each task permits at most 8 model requests, USD 0.05 estimated, 60 cumulative
  active seconds and 10 seconds/tool. Durable global/per-principal reservations,
  rate limits, one-operation concurrency, approval expiry and kill remain enforced.
  The owner-reported approved global cap is USD 3; it was not inspected, changed,
  reset or increased here. Missing/ambiguous usage blocks further paid calls.
- Secrets stay in host private settings. Customer views omit API accounting,
  capabilities and debug details. Assistant Markdown supports basic formatting
  after redaction, with HTML and external links/media disabled; user text stays plain.

Production uses the official OpenAI SDK, gpt-6-luna, Chat Completions with
reasoning_effort="none", Standard/default processing, no automatic SDK retries
and no model fallback. Paid execution requires separate explicit authorization.
Never place API keys in Git, Docker images, browser widgets or public documentation.
Historical compatibility/pricing provenance is documented in the
[compatibility audit](docs/OPENAI_COMPATIBILITY_AUDIT.md); current account/model
support and pricing must be checked privately before future authorized use.

## Evidence and measured costs

The three reviewed original files remain byte-for-byte unchanged:

- [success_1.jsonl](traces/success_1.jsonl): completed product/policy task.
- [near_failure_recovery.jsonl](traces/near_failure_recovery.jsonl): completed after
  one disclosed harness-controlled read fault and bounded recovery in the same task.
- [explicit_failure.jsonl](traces/explicit_failure.jsonl): terminal turn_limit,
  deliberately limited to one model request; incomplete rather than fabricated success.

[Cost analysis](cost_analysis.md) records six requests across n=3 tasks, including
failure: 5,500 input, 152 output and 0 cached tokens; **USD 0.0006260 total**, mean
**USD 0.000208666667/task**. At historical November 3, 2026 Standard prices, projected
model costs for 100/1,000/10,000 tasks are USD 0.02086667/0.20866667/2.08666667.
These are usage-derived estimates, not independently verified invoices or hosting
prices; the sample size and workload assumptions limit extrapolation.

## Verification and remaining limits

**Final offline regression: 283 passed, 0 failed, 0 skipped**, one existing Authlib
warning; four Railway configuration checks pass. Real local Chromium desktop/mobile
RTL/Markdown/control checks passed. No fresh local Docker image-build pass is claimed.

See [FINAL_VALIDATION.md](docs/FINAL_VALIDATION.md), the
[requirements matrix](docs/REQUIREMENTS_MATRIX.md), and
[final checklist](docs/FINAL_SUBMISSION_CHECKLIST.md) for exact outcomes and sources.
The [one-page specification](agent_spec.md) contains all six official elements.

```sh
CADDY_TEST_BINARY=/tmp/hosting-caddy .venv/bin/pytest -q --tb=short
.venv/bin/ruff check .
.venv/bin/ruff format --check .
uv pip check --python .venv/bin/python
uv lock --check --offline
uv build --offline
npm ci --prefix .railway --ignore-scripts
npm test --prefix .railway
docker build --check .
docker build -t customer-service-railway:review .
git diff --check
```

The full suite needs a real Caddy binary; the Railway guide documents extraction.
It exercises actual MCP subprocesses and explicitly labeled SDK/OIDC fixtures,
not paid OpenAI or real Google login. Local headless Chromium visual/DOM checks
are distinguished from hosted/mobile-device checks. The known cloud proxy CA
restriction can block the full Docker build without weakening TLS; no fresh local
image-build pass is claimed. Owner-reported Railway operation is separate evidence.

Text-only model proposals do not create draft forms or tickets; clearer model/tool
instructions reduce this ambiguity but cannot guarantee live-model compliance.
Malformed arguments remain denied. Hourly task exhaustion now has a safe localized
wait message instead of a generic failure; limits are unchanged. The specific live
failure is not conclusively attributed to either case without live records.
Actual hosted ticket confirmation, post-review deployment, professor access and
browser/provider acceptance remain required. No paid calls, live configuration
changes, deployment or merge occurred in this final improvement workflow.


## Latest targeted correction

The native dark appearance from pre-polish revision a9bae01 is restored; the
navy/teal/light overrides are removed. Only a minimal native primary-label contrast
correction remains. Assistant Markdown has per-message direction, with actual
Arabic paragraphs/lists/markers RTL and English messages LTR, even on an Arabic
page. Safe formatting, redaction and all ticket/permission/spending behavior remain.

Optional private Google-email enrollment is additive and disabled when unconfigured.
Its versioned extension stores keyed invitation hashes and stable opaque principals,
without resetting existing sessions, data or accounting. Existing model, pricing,
limits, USD 3 authorization, original traces and cost analysis are unchanged.
See PROFESSOR_ACCESS_AND_DARK_RTL.md in docs for current exact checks and release gates;
earlier final-polish visual/test results above are historical.

New conversations offer three localized suggested questions for products, returns,
and support. Selecting one submits immediately through the same trusted chat path
as typed input. Suggestions disappear after use and are disabled while busy,
awaiting ticket review, or unavailable. Ticket suggestions still require explicit
confirmation; authentication, rate limits, spending controls and the native dark
theme are unchanged. This source update requires a separate deployment to appear
in the hosted demo.
