"""Standalone public Streamlit entry point. Does not dispatch to hosted/development UI."""

import logging
import os
import sys
from pathlib import Path

from yemen_customer_service.public_demo.settings import validate_environment


def main():
    try:
        port = validate_environment()
        logging.disable(logging.CRITICAL)
        os.environ.pop("OPENAI_LOG", None)
        os.umask(0o077)
        if len(sys.argv) != 1:
            raise ValueError("No local initialization or storage override is supported")
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            os.setgroups([])
            os.setgid(10001)
            os.setuid(10001)
    except Exception:
        raise SystemExit("PUBLIC_DEMO_STARTUP_REFUSED: check demo environment") from None
    os.umask(0o077)
    from streamlit.web import cli

    sys.argv = [
        "streamlit",
        "run",
        str(Path(__file__).with_name("app.py")),
        "--theme.base=dark",
        "--server.address=0.0.0.0",
        f"--server.port={port}",
        "--server.headless=true",
        "--server.enableCORS=true",
        "--server.enableXsrfProtection=true",
        "--server.enableStaticServing=false",
        "--server.fileWatcherType=none",
        "--server.maxMessageSize=1",
        "--server.maxUploadSize=1",
        "--server.disconnectedSessionTTL=60",
        "--browser.gatherUsageStats=false",
        "--client.showErrorDetails=none",
        "--logger.level=error",
    ]
    raise SystemExit(cli.main())


if __name__ == "__main__":
    main()
