from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, resolve_client_today
from app.schemas import DashboardResponse
from app.services.dashboard_service import build_dashboard

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/", response_model=DashboardResponse)
def get_dashboard(
    today: date | None = Query(default=None, description="Client local date, YYYY-MM-DD"),
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> DashboardResponse:
    return build_dashboard(db, user_id, resolve_client_today(today))
