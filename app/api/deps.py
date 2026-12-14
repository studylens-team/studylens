from datetime import date, datetime, timezone

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.database import SessionLocal


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(x_user_id: str = Header(..., alias="X-User-Id")) -> str:
    if not x_user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="X-User-Id header is required")
    return x_user_id


def server_today() -> date:
    """The server's notion of today, in UTC (independent of the host timezone)."""
    return datetime.now(timezone.utc).date()


def resolve_client_today(today: date | None) -> date:
    """Accept the client's local date when it is within one day of the server's UTC date."""
    reference = server_today()
    if today is None:
        return reference
    if abs((today - reference).days) > 1:
        raise HTTPException(status_code=422, detail="today must be within one day of the server date")
    return today
