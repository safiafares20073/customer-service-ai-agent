# Public demo acceptance — 2026-12-21

Public URL: **https://customer-service-public-demo.onrender.com**

Service: `customer-service-public-demo`, **Render Free**. Branch:
`public-demo-free` only. Functional runtime tested: **`b714cb6`**. A subsequent
documentation-only publication records these results without changing that runtime.
No changes were made to `main`, Railway, Google OIDC, production data or production
accounting. No paid hosting plan, disk, upgrade or payment method was selected.

## Hosted checks passed

| Check | Observation |
| --- | --- |
| Deployment/health | Render reports the reviewed branch/commit Live on Free; `/_stcore/health` returns `ok` |
| Anonymous entry | Public page opens without Google, email or other sign-in; live chat is enabled |
| Arabic default | Fresh session opens in Arabic; title, notices, language control, buttons and chat input have computed RTL direction and right alignment |
| Mixed title | `MCP` is preserved as an isolated LTR run inside the Arabic RTL title |
| Arabic live question | “ما سياسة الإرجاع في المتجر التجريبي؟” received an Arabic answer stating 14 days and the original receipt, with a genuine `get_store_policies` receipt |
| English live question | After switching to English, a question about Example Mouse `P-300` returned USD 15 and out-of-stock status, with a genuine `get_product_details` receipt |
| English layout | Checked title, notices, language control, buttons and input switch to computed LTR direction and left alignment; conversation is retained |
| Chat layout | Actual rendered message elements, including their shadow DOM, have the selected direction/alignment and preserve whitespace |
| Ticket proposal | English proposal showed a fixed SIMULATED draft; chat paused and no `create_support_ticket` write receipt appeared |
| Review language switch | Switching to Arabic during review updated the draft, status and Confirm/Cancel controls to Arabic/RTL without losing pending state |
| Cancel | Arabic Cancel closed review, re-enabled chat, and produced no ticket-write receipt |
| Separate confirmation | A second Arabic proposal remained pending until the separate Confirm control; only then did genuine MCP return `DEMO-TICKET-001`, explicitly SIMULATED with no real ticket/email |
| Confirmation localization | Switching back to English localized the success message to “SIMULATED ONLY”; its message direction was LTR and the old confirmation control was absent |
| Runtime configuration | Required variable names `OPENAI_API_KEY`, `SUPABASE_SECRET_KEY`, `SUPABASE_URL`, `PUBLIC_DEMO_LEDGER_ID` are present; secret values were not revealed |
| Persistent enablement | Nonsecret settings confirmed live flag true, daily 100 and session 20; obsolete approval-deadline setting removed |

MCP receipts are emitted by trusted code only after successful actual tool calls,
not copied from model assertions. No real accounts/orders, production database,
email system or helpdesk was accessed. Ticket records are disposable in-memory
samples. Only Supabase counter storage and OpenAI were used as approved external
services. Hosted OpenAI requests are billed separately from free hosting; no invoice
or exact token-cost total is claimed here.

## Offline checks passed

- **90 Python public-demo tests**: Arabic/English state/rendering, bounded live
  SDK fixtures, genuine MCP subprocesses, strict tool allowlist and schemas,
  confirmation/replay/cancel, quotas, storage failure, manual disable and no
  automatic approval deadline.
- **6 embedded PostgreSQL tests**: actual SQL quotas, role grants, logged tables,
  transaction rollback, UTC rollover, missing/mismatched ledger and replay refusal.
- Ruff lint and formatting; branch/scope, credential-pattern and whitespace checks.

These offline tests use mock API transports where stated; they are distinct from
the real hosted questions above. PGlite serializes one connection, so its queued
calls are not a hosted multi-connection contention benchmark.

## Limits and checks not performed

- The desktop browser window was not visible, so screenshots/pixel review and
  pointer-driven tests could not be completed. Hosted functional interactions used
  standard DOM events; layout checks used the real rendered computed styles.
- The shared hosted 100/day and 20/session allowances were **not deliberately
  exhausted**, avoiding depletion of visitor/model budget. Exact runtime settings
  were checked, and boundary enforcement was tested offline in Python/PostgreSQL.
- The live Supabase project was **not paused or disrupted** for testing. Unavailable/
  paused/ambiguous storage blocking is covered by fail-closed offline tests. Supabase
  Free may pause after a week of inactivity; further OpenAI requests then stop until
  the same ledger is restored and a new reservation succeeds.
- No hosted multi-connection contention/load benchmark, mobile-device pixel test,
  disaster-recovery test, uptime guarantee or verified billing statement is claimed.

Live mode has no automatic approval expiry. To stop recurring model usage, manually
set `PUBLIC_DEMO_PAID_ENABLED=false` and restart/deploy, revoke the dedicated API
key, or suspend the separate public service. Daily caps renew at 00:00 UTC; they
are not a lifetime USD budget. Session lifetime remains 15 minutes. Full operational
instructions are in [PUBLIC_DEMO_DEPLOYMENT.md](PUBLIC_DEMO_DEPLOYMENT.md).
