"""Move the existing backend tables and functions into the neuroai schema."""

from alembic import op

revision = "0002_neuroai_schema"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

TABLES = (
    "users",
    "otp_challenges",
    "sessions",
    "staff_totp_credentials",
    "staff_recovery_codes",
    "media_assets",
    "pages",
    "faqs",
    "team_members",
    "site_settings",
    "services",
    "industries",
    "portfolio_projects",
    "portfolio_project_services",
    "contact_inquiries",
    "course_categories",
    "courses",
    "course_modules",
    "lessons",
    "learning_materials",
    "payments",
    "stripe_webhook_events",
    "enrollments",
    "lesson_progress",
    "notifications",
    "audit_logs",
)


def _move_objects(source: str, target: str) -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {source}.{table} SET SCHEMA {target}")

    op.execute(f"ALTER FUNCTION {source}.set_updated_at() SET SCHEMA {target}")
    op.execute(f"ALTER FUNCTION {target}.set_updated_at() SET search_path TO pg_catalog, {target}")
    op.execute(f"ALTER FUNCTION {source}.purge_audit_logs(interval) SET SCHEMA {target}")
    # Both callers pass fixed, internal schema names.
    purge_function = f"""
        CREATE OR REPLACE FUNCTION {target}.purge_audit_logs(
            p_older_than interval DEFAULT interval '12 months'
        )
        RETURNS bigint
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, {target}
        AS $$
        DECLARE
            v_deleted bigint;
        BEGIN
            IF p_older_than < interval '1 day' THEN
                RAISE EXCEPTION 'Retention window must be at least 1 day'
                    USING ERRCODE = '22023';
            END IF;

            DELETE FROM {target}.audit_logs
            WHERE created_at < now() - p_older_than;

            GET DIAGNOSTICS v_deleted = ROW_COUNT;
            RETURN v_deleted;
        END;
        $$
    """  # noqa: S608
    op.execute(purge_function)


def upgrade() -> None:
    op.execute("CREATE SCHEMA neuroai")
    _move_objects("public", "neuroai")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'neuro_app') THEN
                GRANT USAGE ON SCHEMA neuroai TO neuro_app;
            END IF;
        END;
        $$
    """)


def downgrade() -> None:
    _move_objects("neuroai", "public")
    op.execute("DROP SCHEMA neuroai")
