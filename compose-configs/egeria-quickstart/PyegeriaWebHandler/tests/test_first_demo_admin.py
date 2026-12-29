"""The first admin of a new demo (ADMIN_BOOTSTRAP_EMAIL / _PASSWORD) is created when the Portal starts.

It was wired with @app.on_event("startup"), which FastAPI ignores when the app has a lifespan, so it never ran. These
tests therefore start the real app (`with TestClient(app)` runs its lifespan) over an in-memory database; only the
background schedulers, which would call Egeria, are replaced.
"""
import concurrent.futures
import sys
import types
from pathlib import Path

import bcrypt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import demo_config  # noqa: E402
import demo_db  # noqa: E402
import pyegeria_handler as handler  # noqa: E402

PASSWORD = "a-password-for-this-test-only"


@pytest.fixture
def db(monkeypatch):
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    with engine.connect() as conn:
        conn.execute(text(f"ATTACH DATABASE ':memory:' AS {demo_db.DEMO_DB_SCHEMA}"))
        conn.commit()
    demo_db.Base.metadata.create_all(engine)
    monkeypatch.setattr(demo_db, "_engine", engine)
    yield engine
    engine.dispose()


@pytest.fixture
def start(monkeypatch, db):
    """Start and stop the real app; returns the executor it was given."""
    async def nothing(*args, **kwargs):
        return None

    for name in ("obsidian_lock_handler", "jupyter_lock_handler", "bootstrap_monitor_handler"):
        module = __import__(name)
        monkeypatch.setattr(module, "start_scheduler", nothing)
        monkeypatch.setattr(module, "stop_scheduler", nothing)
    # A stand-in, because freshstart doesn't ship this module.
    monkeypatch.setitem(sys.modules, "demo_reset_handler",
                        types.SimpleNamespace(start_scheduler=nothing, stop_scheduler=nothing))
    import rest_api_handler
    monkeypatch.setattr(rest_api_handler, "warm_openapi_cache", nothing)
    monkeypatch.setenv("PORTAL_WARM_COLLECTIONS", "0")
    monkeypatch.setenv("PORTAL_REPORT_SPEC_SYNC_AT_STARTUP", "0")
    monkeypatch.setattr(demo_config, "MCP_ACCESS_TOKEN", "")
    monkeypatch.setenv("ADMIN_BOOTSTRAP_EMAIL", "First.Admin@Example.com")
    monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", PASSWORD)

    def run(demo_mode=True):
        monkeypatch.setattr(handler, "DEMO_MODE", demo_mode)
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        monkeypatch.setattr(handler, "executor", executor)
        with TestClient(handler.app):
            executor.submit(int).result(5)          # usable while the app runs
        return executor
    return run


def _users(engine):
    with Session(engine) as session:
        return [(u.email, u.role, u.verified, u.password_hash) for u in session.query(demo_db.User).all()]


def _add(engine, email, role):
    with Session(engine) as session:
        session.add(demo_db.User(display_name="x", email=email, password_hash="x", role=role))
        session.commit()


def test_starting_the_app_creates_the_admin_once(start, db):
    start()
    start()
    (email, role, verified, hashed), = _users(db)
    assert (email, role, verified) == ("first.admin@example.com", "admin", True)    # sign-in looks up the lower-case address
    assert bcrypt.checkpw(PASSWORD.encode(), hashed.encode())


def test_no_admin_is_created_outside_demo_mode(start, db):
    start(demo_mode=False)
    assert _users(db) == []


def test_an_existing_admin_is_kept(start, db):
    _add(db, "someone@example.com", "admin")
    start()
    assert [u[0] for u in _users(db)] == ["someone@example.com"]


def test_a_user_who_has_the_address_is_not_made_admin_and_the_log_says_why(start, db, capsys):
    _add(db, "first.admin@example.com", "user")
    start()
    assert [u[1] for u in _users(db)] == ["user"]
    out = capsys.readouterr().out
    assert "Bootstrap admin NOT created" in out and PASSWORD not in out


def test_stopping_the_app_shuts_its_executor_down(start):
    executor = start()
    with pytest.raises(RuntimeError):
        executor.submit(int)


def test_nothing_is_wired_with_on_event():
    root = Path(__file__).resolve().parents[1]
    assert [p.name for p in root.glob("*.py") if "@app.on_event(" in p.read_text().replace('in @app.on_event("startup"):', "")] == []
