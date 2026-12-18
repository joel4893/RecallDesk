"""Live reachability of the services RecallDesk depends on, for the desk's status bar.

Each check is short and read-only. A failure is reported as a plain fact
("no answer"); the underlying error goes to the server log, never to the page.
"""

import logging
import os
import socket
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import UTC, datetime
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 3.0
SIMPAY_DEFAULT_URL = "http://127.0.0.1:8002/mcp"


def _check_groq() -> bool:
    from app.agent import groq

    groq.with_options(timeout=TIMEOUT_SECONDS, max_retries=0).models.list()
    return True


def _check_hindsight() -> bool:
    from app.memory import get_version

    get_version()
    return True


def _check_invoke() -> bool:
    base_url = os.getenv("INVOKE_API_URL", "").rstrip("/")
    if not base_url:
        return False
    return httpx.get(f"{base_url}/health", timeout=TIMEOUT_SECONDS).status_code == 200


def _check_simpay() -> bool:
    # SimPay is reached through Invoke, never by RecallDesk directly, so only
    # check that its MCP server is listening.
    url = urlparse(os.getenv("SIMPAY_URL", SIMPAY_DEFAULT_URL))
    address = (url.hostname, url.port or 80)
    with socket.create_connection(address, timeout=TIMEOUT_SECONDS):
        return True


CHECKS = {
    "groq": ("Groq", _check_groq),
    "hindsight": ("Hindsight", _check_hindsight),
    "invoke": ("Invoke", _check_invoke),
    "simpay": ("SimPay (simulated)", _check_simpay),
}


def check_services() -> dict:
    pool = ThreadPoolExecutor(max_workers=len(CHECKS))
    futures = {key: pool.submit(check) for key, (_, check) in CHECKS.items()}

    services = []
    for key, (name, _) in CHECKS.items():
        try:
            ok = bool(futures[key].result(timeout=TIMEOUT_SECONDS + 0.5))
        except FutureTimeout:
            logger.warning("Status check timed out: %s", key)
            ok = False
        except Exception:
            logger.warning("Status check failed: %s", key, exc_info=True)
            ok = False

        services.append({"id": key, "name": name, "ok": ok})

    # Don't wait for a check that is still hanging; its result is unused.
    pool.shutdown(wait=False)

    return {
        "services": services,
        "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
