"""Admin NeuroAI Solutions service: services, industries, portfolio projects, inquiries."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.sanitizer import sanitize_rich_text
from app.models.solutions import (
    ContactInquiry,
    Industry,
    PortfolioProject,
    PortfolioProjectService,
    Service,
)
from app.schemas.admin_solutions import (
    ContactInquiryUpdateIn,
    IndustryCreateIn,
    IndustryUpdateIn,
    PortfolioProjectCreateIn,
    PortfolioProjectOut,
    PortfolioProjectUpdateIn,
    ServiceCreateIn,
    ServiceUpdateIn,
)
from app.services.audit_service import record_audit_log


def _serialize_project(project: PortfolioProject) -> PortfolioProjectOut:
    return PortfolioProjectOut(
        id=project.id,
        slug=project.slug,
        title=project.title,
        client_name=project.client_name,
        summary=project.summary,
        description=project.description,
        project_url=project.project_url,
        image_asset_id=project.image_asset_id,
        industry_id=project.industry_id,
        service_ids=[link.service_id for link in project.service_links],
        position=project.position,
        is_published=project.is_published,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


# ---------------------------------------------------------------------------
# Services
# ---------------------------------------------------------------------------


async def list_services(
    db: AsyncSession, *, page: int, page_size: int
) -> tuple[list[Service], int]:
    total = (await db.execute(select(func.count(Service.id)))).scalar_one()
    rows = (
        await db.execute(
            select(Service)
            .order_by(Service.position.asc(), Service.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return list(rows), int(total)


async def create_service(
    db: AsyncSession,
    *,
    payload: ServiceCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> Service:
    record = Service(
        slug=payload.slug,
        name=payload.name,
        summary=payload.summary,
        description=sanitize_rich_text(payload.description),
        image_asset_id=payload.image_asset_id,
        position=payload.position,
        is_published=payload.is_published,
    )
    db.add(record)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="service.create",
        entity_type="service",
        entity_id=record.id,
        metadata={"slug": record.slug},
        ip=ip,
    )
    await db.commit()
    await db.refresh(record)
    return record


async def update_service(
    db: AsyncSession,
    *,
    service_id: UUID,
    payload: ServiceUpdateIn,
    actor_id: UUID,
    ip: str | None,
) -> Service:
    record = await db.get(Service, service_id)
    if record is None:
        raise NotFoundError("Service not found.")
    updates = payload.model_dump(exclude_unset=True)
    if "description" in updates:
        updates["description"] = sanitize_rich_text(updates["description"])
    for key, val in updates.items():
        setattr(record, key, val)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="service.update",
        entity_type="service",
        entity_id=record.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(record)
    return record


async def delete_service(
    db: AsyncSession,
    *,
    service_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    record = await db.get(Service, service_id)
    if record is None:
        raise NotFoundError("Service not found.")
    await db.delete(record)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="service.delete",
        entity_type="service",
        entity_id=service_id,
        ip=ip,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# Industries
# ---------------------------------------------------------------------------


async def list_industries(
    db: AsyncSession, *, page: int, page_size: int
) -> tuple[list[Industry], int]:
    total = (await db.execute(select(func.count(Industry.id)))).scalar_one()
    rows = (
        await db.execute(
            select(Industry)
            .order_by(Industry.position.asc(), Industry.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return list(rows), int(total)


async def create_industry(
    db: AsyncSession,
    *,
    payload: IndustryCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> Industry:
    record = Industry(
        slug=payload.slug,
        name=payload.name,
        description=sanitize_rich_text(payload.description),
        position=payload.position,
        is_published=payload.is_published,
    )
    db.add(record)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="industry.create",
        entity_type="industry",
        entity_id=record.id,
        metadata={"slug": record.slug},
        ip=ip,
    )
    await db.commit()
    await db.refresh(record)
    return record


async def update_industry(
    db: AsyncSession,
    *,
    industry_id: UUID,
    payload: IndustryUpdateIn,
    actor_id: UUID,
    ip: str | None,
) -> Industry:
    record = await db.get(Industry, industry_id)
    if record is None:
        raise NotFoundError("Industry not found.")
    updates = payload.model_dump(exclude_unset=True)
    if "description" in updates:
        updates["description"] = sanitize_rich_text(updates["description"])
    for key, val in updates.items():
        setattr(record, key, val)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="industry.update",
        entity_type="industry",
        entity_id=record.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(record)
    return record


async def delete_industry(
    db: AsyncSession,
    *,
    industry_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    record = await db.get(Industry, industry_id)
    if record is None:
        raise NotFoundError("Industry not found.")
    await db.delete(record)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="industry.delete",
        entity_type="industry",
        entity_id=industry_id,
        ip=ip,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# Portfolio Projects (with M2M service links)
# ---------------------------------------------------------------------------


async def list_portfolio_projects(
    db: AsyncSession, *, page: int, page_size: int
) -> tuple[list[PortfolioProjectOut], int]:
    total = (await db.execute(select(func.count(PortfolioProject.id)))).scalar_one()
    rows = (
        await db.execute(
            select(PortfolioProject)
            .order_by(PortfolioProject.position.asc(), PortfolioProject.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return [_serialize_project(p) for p in rows], int(total)


async def create_portfolio_project(
    db: AsyncSession,
    *,
    payload: PortfolioProjectCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> PortfolioProjectOut:
    project = PortfolioProject(
        slug=payload.slug,
        title=payload.title,
        client_name=payload.client_name,
        summary=payload.summary,
        description=sanitize_rich_text(payload.description),
        project_url=payload.project_url,
        image_asset_id=payload.image_asset_id,
        industry_id=payload.industry_id,
        position=payload.position,
        is_published=payload.is_published,
    )
    db.add(project)
    await db.flush()

    for service_id in dict.fromkeys(payload.service_ids):
        db.add(PortfolioProjectService(project_id=project.id, service_id=service_id))

    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="portfolio_project.create",
        entity_type="portfolio_project",
        entity_id=project.id,
        metadata={"slug": project.slug},
        ip=ip,
    )
    await db.commit()
    await db.refresh(project, attribute_names=["service_links"])
    return _serialize_project(project)


async def update_portfolio_project(
    db: AsyncSession,
    *,
    project_id: UUID,
    payload: PortfolioProjectUpdateIn,
    actor_id: UUID,
    ip: str | None,
) -> PortfolioProjectOut:
    project = await db.get(PortfolioProject, project_id)
    if project is None:
        raise NotFoundError("Portfolio project not found.")

    updates = payload.model_dump(exclude_unset=True)
    service_ids = updates.pop("service_ids", None)
    if "description" in updates:
        updates["description"] = sanitize_rich_text(updates["description"])
    for key, val in updates.items():
        setattr(project, key, val)

    if service_ids is not None:
        await db.execute(
            delete(PortfolioProjectService).where(
                PortfolioProjectService.project_id == project.id
            )
        )
        for sid in dict.fromkeys(service_ids):
            db.add(PortfolioProjectService(project_id=project.id, service_id=sid))

    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="portfolio_project.update",
        entity_type="portfolio_project",
        entity_id=project.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(project, attribute_names=["service_links"])
    return _serialize_project(project)


async def delete_portfolio_project(
    db: AsyncSession,
    *,
    project_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    project = await db.get(PortfolioProject, project_id)
    if project is None:
        raise NotFoundError("Portfolio project not found.")
    await db.delete(project)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="portfolio_project.delete",
        entity_type="portfolio_project",
        entity_id=project_id,
        ip=ip,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# Contact Inquiries (Admin Triage)
# ---------------------------------------------------------------------------


async def list_inquiries(
    db: AsyncSession,
    *,
    status_filter: str | None,
    source_filter: str | None,
    page: int,
    page_size: int,
) -> tuple[list[ContactInquiry], int]:
    filters = []
    if status_filter is not None:
        filters.append(ContactInquiry.status == status_filter)
    if source_filter is not None:
        filters.append(ContactInquiry.source == source_filter)

    total = (
        await db.execute(select(func.count(ContactInquiry.id)).where(*filters))
    ).scalar_one()
    rows = (
        await db.execute(
            select(ContactInquiry)
            .where(*filters)
            .order_by(ContactInquiry.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return list(rows), int(total)


async def get_inquiry(db: AsyncSession, *, inquiry_id: UUID) -> ContactInquiry:
    inquiry = await db.get(ContactInquiry, inquiry_id)
    if inquiry is None:
        raise NotFoundError("Contact inquiry not found.")
    return inquiry


async def update_inquiry(
    db: AsyncSession,
    *,
    inquiry_id: UUID,
    payload: ContactInquiryUpdateIn,
    actor_id: UUID,
    ip: str | None,
) -> ContactInquiry:
    inquiry = await get_inquiry(db, inquiry_id=inquiry_id)
    updates = payload.model_dump(exclude_unset=True)

    if "status" in updates and updates["status"] is not None:
        new_status = updates["status"]
        inquiry.status = new_status
        # Maintain contact_inquiries_closed_at_check: (status = 'closed') = (closed_at IS NOT NULL)
        if new_status == "closed":
            inquiry.closed_at = inquiry.closed_at or datetime.now(UTC)
        else:
            inquiry.closed_at = None

    if "staff_notes" in updates:
        inquiry.staff_notes = updates["staff_notes"]

    inquiry.handled_by = actor_id
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="inquiry.update",
        entity_type="contact_inquiry",
        entity_id=inquiry.id,
        metadata={"status": inquiry.status},
        ip=ip,
    )
    await db.commit()
    await db.refresh(inquiry)
    return inquiry
