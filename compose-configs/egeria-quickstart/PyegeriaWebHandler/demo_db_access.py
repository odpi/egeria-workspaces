"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

How the Portal reaches its own database (demo accounts, favorites, feedback), and what it says when it can't.

The login's password comes from DEMO_DB_PASSWORD and has no default. A missing value is raised when the database is first
used, not on import, so a Portal that runs without this database still starts. Shared by quickstart and freshstart
(compose-configs/shared-portal-files.txt).

Nothing here puts the password, or the database's address, into a log line or an answer: the driver's own error text
holds the address, so it is never passed on.
"""

import asyncio
import time

from fastapi.responses import JSONResponse, RedirectResponse
from loguru import logger
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError

import demo_config


class DemoDbNotConfigured(RuntimeError):
    """DEMO_DB_PASSWORD is missing."""


# What a route sees when the database can't be used. Routes with a broad `except Exception` re-raise these first, so the
# handler registered below answers.
DB_UNAVAILABLE = (OperationalError, DemoDbNotConfigured)

_MISSING = ("DEMO_DB_PASSWORD is not set, so the Portal can't use its own database (accounts, favorites, feedback). "
            "Run this stack's start script, which sets it.")
_MISMATCH = ("DEMO_DB_PASSWORD doesn't match the database login's password, so the Portal can't use its own database "
             "(accounts, favorites, feedback). Run this stack's start script, which sets both to the same value.")
_UNREACHABLE = "The Portal can't reach its own database (accounts, favorites, feedback). Is the shared Postgres running?"

SIGN_IN_UNAVAILABLE = "Sign-in isn't available right now. Please try again later."
FEATURE_UNAVAILABLE = "This isn't available right now, because the Portal can't use its database. Please try again later."


def demo_db_url() -> URL:
    """The database URL, built when it is used. Raises DemoDbNotConfigured when the password is missing."""
    if not demo_config.DEMO_DB_PASSWORD:
        raise DemoDbNotConfigured(_MISSING)
    return URL.create("postgresql+psycopg2", username=demo_config.DEMO_DB_USER, password=demo_config.DEMO_DB_PASSWORD,
                      host=demo_config.DEMO_DB_HOST, port=demo_config.DEMO_DB_PORT, database=demo_config.DEMO_DB_NAME)


def describe(exc: BaseException) -> str:
    """Why the database can't be used, in words that hold no password and no address."""
    if isinstance(exc, DemoDbNotConfigured):
        return _MISSING
    text = str(exc)
    if "password authentication failed" in text or "no password supplied" in text:
        return _MISMATCH
    if isinstance(exc, OperationalError):
        return _UNREACHABLE
    return f"The Portal's own database gave an error ({type(exc).__name__})."


def check() -> str:
    """Try one connection. "" when it works, else the words to log."""
    engine = None
    try:
        engine = create_engine(demo_db_url(), connect_args={"connect_timeout": 5})
        with engine.connect():
            return ""
    except Exception as exc:  # noqa: BLE001 -- the Portal comes up regardless
        return describe(exc)
    finally:
        if engine is not None:
            engine.dispose()


async def log_state_at_startup() -> None:
    """One log line when the database can't be used. Never raises, and never holds up the event loop."""
    words = await asyncio.to_thread(check)
    if words:
        logger.error(words)


_last_logged: dict = {}
_LOG_EVERY_S = 60


def unavailable_response(path: str, method: str, accept: str, exc: BaseException):
    """The answer to a request that needed the database: a page goes to the sign-in page, anything else gets 503."""
    words = describe(exc)
    now = time.monotonic()
    if now - _last_logged.get(words, -_LOG_EVERY_S) >= _LOG_EVERY_S:
        _last_logged[words] = now
        logger.error(words)
    if method == "GET" and "text/html" in accept and path != "/login" and not path.startswith("/api/"):
        return RedirectResponse(url="/login", status_code=302)
    detail = SIGN_IN_UNAVAILABLE if path.startswith("/api/auth/") else FEATURE_UNAVAILABLE
    return JSONResponse(status_code=503, content={"detail": detail})


async def _handler(request, exc):
    return unavailable_response(request.url.path, request.method, request.headers.get("accept", ""), exc)


def register(app) -> None:
    for kind in DB_UNAVAILABLE:
        app.add_exception_handler(kind, _handler)
