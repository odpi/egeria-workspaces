"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Demo-mode database — PostgreSQL via SQLAlchemy.
Tables live in the `demo_auth` schema inside the `coco_pharma` database on
egeria-shared-postgres:5442.  The Egeria metadata store is separate and unaffected.
"""

import json
import os
import uuid
from datetime import datetime
from typing import Generator, Optional

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session

from demo_config import DEMO_DB_SCHEMA
from demo_db_access import demo_db_url, describe

# ── Models ─────────────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": DEMO_DB_SCHEMA}

    id            = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    display_name  = Column(String(200), nullable=False)
    org           = Column(String(200))
    email         = Column(String(200), unique=True, nullable=False, index=True)
    password_hash = Column(String(200), nullable=False)
    role          = Column(String(20), default="user")   # 'user' | 'admin'
    verified      = Column(Boolean, default=False)
    verify_token  = Column(String(200))
    reset_token   = Column(String(200))
    reset_expires = Column(DateTime)
    created_at    = Column(DateTime, default=datetime.utcnow)
    last_login    = Column(DateTime)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = {"schema": DEMO_DB_SCHEMA}

    id                = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id           = Column(String(36))       # user UUID (kept for reference)
    user_email        = Column(String(200))      # denormalised for fast admin display
    user_display_name = Column(String(200))
    persona_name      = Column(String(200))      # human-readable Coco persona, if selected
    tool              = Column(String(100))      # tool that was opened (tool_open events)
    event_type        = Column(String(50), nullable=False)
    detail            = Column(Text)             # JSON-encoded dict
    created_at        = Column(DateTime, default=datetime.utcnow)


class Favorite(Base):
    __tablename__ = "favorites"
    __table_args__ = {"schema": DEMO_DB_SCHEMA}

    id         = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_email = Column(String(200), nullable=False, index=True)
    persona_id = Column(String(100), nullable=False)
    app        = Column(String(100), nullable=False)
    section    = Column(String(100), nullable=False)
    label      = Column(String(200), nullable=False)
    icon       = Column(String(10))
    url        = Column(String(500), nullable=False)
    position   = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class Config(Base):
    __tablename__ = "config"
    __table_args__ = {"schema": DEMO_DB_SCHEMA}

    key   = Column(String(100), primary_key=True)
    value = Column(Text)


# ── Engine ─────────────────────────────────────────────────────────────────────

_engine = None

_CONFIG_DEFAULTS = {
    "reset_interval_hours":       "0",   # 0 = disabled; set via admin page to enable
    "obsidian_vault_url":         "",    # obsidian:// URI or vault name for the portal tile
    "obsidian_github_url":        "https://github.com/odpi/egeria-workspaces/tree/main/coco-workbooks",
    "directive_cap":              "validate",
    "session_lifetime_user":      "7200",
    "session_lifetime_admin":     "604800",
    "reset_notify_minutes":       "30",
    "last_reset_at":              "",
    "reset_state":                "ready",   # 'ready' | 'resetting'
    # Obsidian lock tuning (all overridable via env vars too)
    "obsidian_session_minutes":   "20",   # default session length
    "obsidian_idle_soft_minutes": "5",    # show idle warning after this many minutes
    "obsidian_idle_hard_minutes": "10",   # mark STUCK after this many minutes
    "obsidian_buffer_minutes":    "10",   # buffer before a reserved block
    "obsidian_evict_grace_secs":  "300",  # 5 min grace period for admin eviction
}


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(
            demo_db_url(),
            pool_pre_ping=True,
            connect_args={"options": f"-csearch_path={DEMO_DB_SCHEMA},public"},
        )
        # Ensure the schema exists before creating tables
        with _engine.connect() as conn:
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {DEMO_DB_SCHEMA}"))
            conn.commit()
        Base.metadata.create_all(_engine)
        _migrate_events_table(_engine)
        _migrate_favorites_table(_engine)
        _seed_config()
    return _engine


def _migrate_events_table(engine) -> None:
    """Add columns introduced after initial schema creation — safe for existing data."""
    new_cols = [
        ("user_email",        "VARCHAR(200)"),
        ("user_display_name", "VARCHAR(200)"),
        ("persona_name",      "VARCHAR(200)"),
        ("tool",              "VARCHAR(100)"),
    ]
    with engine.connect() as conn:
        for col, coltype in new_cols:
            conn.execute(text(
                f"ALTER TABLE {DEMO_DB_SCHEMA}.events ADD COLUMN IF NOT EXISTS {col} {coltype}"
            ))
        conn.commit()


def _migrate_favorites_table(engine) -> None:
    """Add favorites table columns introduced after initial schema — safe for existing data."""
    with engine.connect() as conn:
        conn.execute(text(
            f"ALTER TABLE {DEMO_DB_SCHEMA}.favorites ADD COLUMN IF NOT EXISTS icon VARCHAR(10)"
        ))
        conn.commit()


def _seed_config() -> None:
    with Session(get_engine()) as session:
        for key, value in _CONFIG_DEFAULTS.items():
            if not session.get(Config, key):
                session.add(Config(key=key, value=value))
        session.commit()


# ── Dependency ─────────────────────────────────────────────────────────────────

def get_db() -> Generator[Session, None, None]:
    with Session(get_engine()) as session:
        yield session


# ── Config helpers ─────────────────────────────────────────────────────────────

def get_config(key: str, default: str = "") -> str:
    with Session(get_engine()) as session:
        row = session.get(Config, key)
        return row.value if row else default


def set_config(key: str, value: str) -> None:
    with Session(get_engine()) as session:
        row = session.get(Config, key)
        if row:
            row.value = value
        else:
            session.add(Config(key=key, value=value))
        session.commit()


# ── Admin bootstrap ────────────────────────────────────────────────────────────

def bootstrap_admin() -> None:
    """Create an admin account from ADMIN_BOOTSTRAP_EMAIL/PASSWORD env vars if no admin exists."""
    email    = os.environ.get("ADMIN_BOOTSTRAP_EMAIL", "").strip().lower()   # as sign-in looks it up
    password = os.environ.get("ADMIN_BOOTSTRAP_PASSWORD", "").strip()
    if not email or not password:
        return
    import bcrypt as _bcrypt
    try:
        with Session(get_engine()) as db:
            if db.query(User).filter_by(role="admin").first():
                return  # at least one admin already exists
            if db.query(User).filter_by(email=email).first():
                print("[demo] Bootstrap admin NOT created: ADMIN_BOOTSTRAP_EMAIL already belongs to a user "
                      "who isn't an admin. Use another address.", flush=True)
                return
            user = User(
                id=str(uuid.uuid4()),
                display_name="Admin",
                email=email,
                password_hash=_bcrypt.hashpw(password.encode("utf-8"), _bcrypt.gensalt()).decode("utf-8"),
                role="admin",
                verified=True,
                created_at=datetime.utcnow(),
            )
            db.add(user)
            db.commit()
            print(f"[demo] Bootstrap admin created: {email}", flush=True)
    except Exception as e:
        print(f"[demo] Bootstrap admin FAILED: {describe(e)}", flush=True)


# ── Event helper ───────────────────────────────────────────────────────────────

def log_event(
    db: Session,
    user_id: Optional[str],
    event_type: str,
    detail: Optional[dict] = None,
    *,
    user_email: Optional[str] = None,
    user_display_name: Optional[str] = None,
    persona_name: Optional[str] = None,
    tool: Optional[str] = None,
) -> None:
    event = Event(
        user_id=user_id,
        user_email=user_email,
        user_display_name=user_display_name,
        persona_name=persona_name,
        tool=tool,
        event_type=event_type,
        detail=json.dumps(detail or {}),
    )
    db.add(event)
    db.commit()
