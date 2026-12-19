"""An explicit public mode, not a relaxation of production or development auth."""

import os
import re
import time
from collections.abc import Mapping
from uuid import UUID


def supabase_configuration(env: Mapping[str, str]) -> tuple[str, str, str]:
    url = env.get("SUPABASE_URL", "")
    key = env.get("SUPABASE_SECRET_KEY", "")
    ledger_id = env.get("PUBLIC_DEMO_LEDGER_ID", "")
    # Only the dedicated project's HTTPS Data API, never model/user URLs,
    # redirects, custom endpoints, database connection strings or localhost.
    if not re.fullmatch(r"https://[a-z0-9]{20}\.supabase\.co", url):
        raise ValueError("Dedicated Supabase HTTPS project URL required")
    if not key.startswith("sb_secret_") or len(key) < 24:
        raise ValueError("Supabase server secret required")
    if str(UUID(ledger_id)) != ledger_id or UUID(ledger_id).int == 0:
        raise ValueError("Expected ledger ID required")
    return url, key, ledger_id


def validate_environment(env: Mapping[str, str] | None = None) -> int:
    env = os.environ if env is None else env
    if (
        env.get("PUBLIC_DEMO") != "true"
        or env.get("APP_ENV") != "public-demo"
        or env.get("PUBLIC_DEMO_MODE", "scripted") not in {"scripted", "openai"}
    ):
        raise ValueError("Explicit public-demo configuration required")
    # Catch accidentally copied production/development environments. Values are
    # never logged. No .env, Streamlit secrets or API credential loader is used.
    forbidden = {
        "LLM_API_KEY",
        "DATABASE_PATH",
        "DATABASE_URL",
        "CS_SESSION_TOKEN",
        "UI_PROVIDER",
        "UI_CUSTOMER_ID",
        "UI_PAID_APPROVED",
    }
    if (
        any(
            value and (key in forbidden or key.startswith(("HOSTED_", "OIDC_", "SMTP_")))
            for key, value in env.items()
        )
        or env.get("ENABLE_DEMO_AUTH", "false") != "false"
    ):
        raise ValueError("Public demo must not inherit credentials, storage or auth settings")
    mode = env.get("PUBLIC_DEMO_MODE", "scripted")
    enabled = env.get("PUBLIC_DEMO_PAID_ENABLED", "false")
    if enabled not in {"true", "false"}:
        raise ValueError("Invalid paid gate")
    if mode == "scripted" and (
        env.get("OPENAI_API_KEY") or env.get("SUPABASE_SECRET_KEY") or enabled != "false"
    ):
        raise ValueError("Scripted mode must not use credentials or paid execution")
    if mode == "openai":
        if enabled == "true" and not env.get("OPENAI_API_KEY"):
            raise ValueError("Hosting secret OPENAI_API_KEY required")
        if enabled == "true" or any(
            env.get(name)
            for name in ("SUPABASE_URL", "SUPABASE_SECRET_KEY", "PUBLIC_DEMO_LEDGER_ID")
        ):
            supabase_configuration(env)
        for name, maximum in (
            ("PUBLIC_DEMO_DAILY_REQUESTS", 100),
            ("PUBLIC_DEMO_SESSION_REQUESTS", 20),
        ):
            if not 1 <= int(env.get(name, str(maximum))) <= maximum:
                raise ValueError("Request limit outside fixed bounds")
        expiry = int(env.get("PUBLIC_DEMO_APPROVAL_UNTIL", "0"))
        if expiry < 0 or expiry > time.time() + 31 * 86400:
            raise ValueError("Approval must expire within 31 days")
    port = int(env.get("PORT", "10000"))
    if not 1024 <= port <= 65535 or port in {18012, 18013, 19099}:
        raise ValueError("Invalid public port")
    return port


def paid_allowed():
    validate_environment()
    return (
        os.getenv("PUBLIC_DEMO_MODE") == "openai"
        and os.getenv("PUBLIC_DEMO_PAID_ENABLED") == "true"
        and time.time() < int(os.getenv("PUBLIC_DEMO_APPROVAL_UNTIL", "0"))
    )
