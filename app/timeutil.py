"""Naive UTC timestamps, as stored in SQLite by the models."""

from datetime import datetime, timezone


def utcnow() -> datetime:
    """Return the current UTC time without tzinfo (replaces the deprecated datetime.utcnow)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
