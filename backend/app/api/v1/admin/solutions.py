"""Admin NeuroAI Solutions router: services, industries, portfolio projects, inquiries."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AuthContext,
    PaginationParams,
    get_client_ip,
    get_pagination,
    require_permission,
)
from app.core.permissions import Permission
from app.db.session import get_db
from app.schemas.admin_solutions import (
    ContactInquiryOut,
    ContactInquiryUpdateIn,
    IndustryCreateIn,
    IndustryOut,
    IndustryUpdateIn,
    PortfolioProjectCreateIn,
    PortfolioProjectOut,
    PortfolioProjectUpdateIn,
    ServiceCreateIn,
    ServiceOut,
    ServiceUpdateIn,
)
from app.schemas.common import PaginatedResponse
from app.services import admin_solutions_service

router = APIRouter(tags=["admin-solutions"])


# --- Services ---


@router.get("/services", response_model=PaginatedResponse[ServiceOut])
async def list_services(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
) -> PaginatedResponse[ServiceOut]:
    items, total = await admin_solutions_service.list_services(
        db, page=pagination.page, page_size=pagination.page_size
    )
    return PaginatedResponse.build(
        items=[ServiceOut.model_validate(item) for item in items],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.post("/services", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
async def create_service(
    payload: ServiceCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ServiceOut:
    service = await admin_solutions_service.create_service(
        db, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return ServiceOut.model_validate(service)


@router.patch("/services/{service_id}", response_model=ServiceOut)
async def update_service(
    service_id: UUID,
    payload: ServiceUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ServiceOut:
    service = await admin_solutions_service.update_service(
        db, service_id=service_id, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return ServiceOut.model_validate(service)


@router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_service(
    service_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_solutions_service.delete_service(
        db, service_id=service_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Industries ---


@router.get("/industries", response_model=PaginatedResponse[IndustryOut])
async def list_industries(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
) -> PaginatedResponse[IndustryOut]:
    items, total = await admin_solutions_service.list_industries(
        db, page=pagination.page, page_size=pagination.page_size
    )
    return PaginatedResponse.build(
        items=[IndustryOut.model_validate(item) for item in items],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.post("/industries", response_model=IndustryOut, status_code=status.HTTP_201_CREATED)
async def create_industry(
    payload: IndustryCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> IndustryOut:
    industry = await admin_solutions_service.create_industry(
        db, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return IndustryOut.model_validate(industry)


@router.patch("/industries/{industry_id}", response_model=IndustryOut)
async def update_industry(
    industry_id: UUID,
    payload: IndustryUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> IndustryOut:
    industry = await admin_solutions_service.update_industry(
        db,
        industry_id=industry_id,
        payload=payload,
        actor_id=auth.user.id,
        ip=get_client_ip(request),
    )
    return IndustryOut.model_validate(industry)


@router.delete("/industries/{industry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_industry(
    industry_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_solutions_service.delete_industry(
        db, industry_id=industry_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Portfolio Projects ---


@router.get("/portfolio-projects", response_model=PaginatedResponse[PortfolioProjectOut])
async def list_portfolio_projects(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
) -> PaginatedResponse[PortfolioProjectOut]:
    items, total = await admin_solutions_service.list_portfolio_projects(
        db, page=pagination.page, page_size=pagination.page_size
    )
    return PaginatedResponse.build(
        items=items,
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.post(
    "/portfolio-projects",
    response_model=PortfolioProjectOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_portfolio_project(
    payload: PortfolioProjectCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PortfolioProjectOut:
    return await admin_solutions_service.create_portfolio_project(
        db, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )


@router.patch("/portfolio-projects/{project_id}", response_model=PortfolioProjectOut)
async def update_portfolio_project(
    project_id: UUID,
    payload: PortfolioProjectUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PortfolioProjectOut:
    return await admin_solutions_service.update_portfolio_project(
        db, project_id=project_id, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )


@router.delete("/portfolio-projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_portfolio_project(
    project_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.SOLUTIONS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_solutions_service.delete_portfolio_project(
        db, project_id=project_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Contact Inquiries ---


@router.get("/inquiries", response_model=PaginatedResponse[ContactInquiryOut])
async def list_inquiries(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.INQUIRY_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    status_filter: Literal["new", "in_progress", "closed", "spam"] | None = Query(
        default=None, alias="status"
    ),
    source: Literal["main", "solutions", "institute"] | None = Query(default=None),
) -> PaginatedResponse[ContactInquiryOut]:
    items, total = await admin_solutions_service.list_inquiries(
        db,
        status_filter=status_filter,
        source_filter=source,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse.build(
        items=[ContactInquiryOut.model_validate(item) for item in items],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.get("/inquiries/{inquiry_id}", response_model=ContactInquiryOut)
async def get_inquiry(
    inquiry_id: UUID,
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.INQUIRY_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ContactInquiryOut:
    return ContactInquiryOut.model_validate(
        await admin_solutions_service.get_inquiry(db, inquiry_id=inquiry_id)
    )


@router.patch("/inquiries/{inquiry_id}", response_model=ContactInquiryOut)
async def update_inquiry(
    inquiry_id: UUID,
    payload: ContactInquiryUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.INQUIRY_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ContactInquiryOut:
    inquiry = await admin_solutions_service.update_inquiry(
        db,
        inquiry_id=inquiry_id,
        payload=payload,
        actor_id=auth.user.id,
        ip=get_client_ip(request),
    )
    return ContactInquiryOut.model_validate(inquiry)
