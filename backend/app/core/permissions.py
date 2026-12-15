"""Code-defined Role-Based Access Control (RBAC) permission matrix."""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    """Fixed platform roles matching the users.role CHECK constraint."""

    STUDENT = "student"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"


STAFF_ROLES: frozenset[UserRole] = frozenset({UserRole.ADMIN, UserRole.SUPER_ADMIN})


class Permission(StrEnum):
    """Granular resource:action permissions mapped to fixed roles."""

    DASHBOARD_READ = "dashboard:read"
    CMS_READ = "cms:read"
    CMS_WRITE = "cms:write"
    SOLUTIONS_READ = "solutions:read"
    SOLUTIONS_WRITE = "solutions:write"
    INQUIRY_READ = "inquiry:read"
    INQUIRY_WRITE = "inquiry:write"
    COURSE_READ = "course:read"
    COURSE_WRITE = "course:write"
    USER_READ = "user:read"
    USER_WRITE = "user:write"
    STAFF_MANAGE = "staff:manage"
    ENROLLMENT_READ = "enrollment:read"
    ENROLLMENT_WRITE = "enrollment:write"
    PAYMENT_READ = "payment:read"
    PAYMENT_WRITE = "payment:write"
    SETTINGS_READ = "settings:read"
    SETTINGS_WRITE = "settings:write"
    AUDIT_READ = "audit:read"


_ADMIN_PERMISSIONS: frozenset[Permission] = frozenset(
    {
        Permission.DASHBOARD_READ,
        Permission.CMS_READ,
        Permission.CMS_WRITE,
        Permission.SOLUTIONS_READ,
        Permission.SOLUTIONS_WRITE,
        Permission.INQUIRY_READ,
        Permission.INQUIRY_WRITE,
        Permission.COURSE_READ,
        Permission.COURSE_WRITE,
        Permission.USER_READ,
        Permission.USER_WRITE,
        Permission.ENROLLMENT_READ,
        Permission.ENROLLMENT_WRITE,
        Permission.PAYMENT_READ,
        Permission.PAYMENT_WRITE,
        Permission.SETTINGS_READ,
    }
)

_SUPER_ADMIN_ONLY_PERMISSIONS: frozenset[Permission] = frozenset(
    {
        Permission.STAFF_MANAGE,
        Permission.SETTINGS_WRITE,
        Permission.AUDIT_READ,
    }
)

ROLE_PERMISSIONS: dict[UserRole, frozenset[Permission]] = {
    UserRole.STUDENT: frozenset(),
    UserRole.ADMIN: _ADMIN_PERMISSIONS,
    UserRole.SUPER_ADMIN: _ADMIN_PERMISSIONS | _SUPER_ADMIN_ONLY_PERMISSIONS,
}


def has_permission(role: str, permission: Permission) -> bool:
    """Return True iff the given role holds the required permission."""
    try:
        parsed_role = UserRole(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS[parsed_role]
