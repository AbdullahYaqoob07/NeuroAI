"""Admin dashboard KPI summary and chart analytics router."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permission
from app.core.permissions import Permission
from app.db.session import get_db
from app.schemas.admin_ops import DashboardAnalyticsOut, DashboardSummaryOut
from app.services import admin_analytics_service, admin_ops_service

router = APIRouter(tags=["admin-dashboard"])


@router.get("/dashboard", response_model=DashboardSummaryOut)
async def get_dashboard_summary(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.DASHBOARD_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DashboardSummaryOut:
    return await admin_ops_service.get_dashboard_summary(db)


@router.get("/dashboard/analytics", response_model=DashboardAnalyticsOut)
async def get_dashboard_analytics(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.DASHBOARD_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    months: int = Query(default=6, ge=1, le=24),
) -> DashboardAnalyticsOut:
    return await admin_analytics_service.get_dashboard_analytics(db, months=months)
