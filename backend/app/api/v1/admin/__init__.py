"""Aggregated /admin router protected closed-by-default by require_staff."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import require_staff
from app.api.v1.admin import cms, dashboard, lms, ops, solutions

admin_router = APIRouter(
    prefix="/admin",
    dependencies=[Depends(require_staff)],
)

admin_router.include_router(dashboard.router)
admin_router.include_router(cms.router)
admin_router.include_router(solutions.router)
admin_router.include_router(lms.router)
admin_router.include_router(ops.router)
