-- =============================================================================
-- NeuroAI Tech Solutions LLC — PostgreSQL 18 Complete Database Schema
-- =============================================================================
-- Target Engine : PostgreSQL 18+ (native uuidv7(), column-scoped ON DELETE SET NULL)
-- Scope         : 26 application tables (25 MVP tables from Backend Architecture &
--                 Database Design PDF + course_modules for module-grouped curricula)
-- Roles         : neuro_owner (DDL owner / migrations), neuro_app (least-privilege DML)
-- Execution     : Run as neuro_owner (extensions must be installed once by superuser
--                 if neuro_owner does not hold superuser privileges):
--                 psql -v ON_ERROR_STOP=1 -U neuro_owner -d neuroai_dev -f database/neuroai_schema.sql
-- =============================================================================

BEGIN;

-- -----------------------------------------------------------------------------
-- 0. Extensions & Shared Functions
-- -----------------------------------------------------------------------------

CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- Maintains updated_at automatically on every mutable table
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

-- =============================================================================
-- 1. USERS & AUTHENTICATION (5 Tables)
-- =============================================================================

-- 1.1 users: All student and staff accounts
CREATE TABLE public.users (
    id                uuid        PRIMARY KEY DEFAULT uuidv7(),
    email             citext      NOT NULL,
    full_name         text        NOT NULL,
    phone_e164        text        NULL,
    role              text        NOT NULL DEFAULT 'student',
    status            text        NOT NULL DEFAULT 'pending',
    email_verified_at timestamptz NULL,
    phone_verified_at timestamptz NULL,
    last_login_at     timestamptz NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    deleted_at        timestamptz NULL,

    CONSTRAINT users_email_key
        UNIQUE (email),
    CONSTRAINT users_full_name_length_check
        CHECK (char_length(btrim(full_name)) BETWEEN 1 AND 120),
    CONSTRAINT users_phone_e164_format_check
        CHECK (phone_e164 IS NULL OR phone_e164 ~ '^\+[1-9][0-9]{6,14}$'),
    CONSTRAINT users_role_check
        CHECK (role IN ('student', 'admin', 'super_admin')),
    CONSTRAINT users_status_check
        CHECK (status IN ('pending', 'active', 'suspended', 'deleted')),
    CONSTRAINT users_active_verified_check
        CHECK (status <> 'active' OR email_verified_at IS NOT NULL OR phone_verified_at IS NOT NULL),
    CONSTRAINT users_phone_verified_requires_phone_check
        CHECK (phone_verified_at IS NULL OR phone_e164 IS NOT NULL),
    CONSTRAINT users_deleted_at_check
        CHECK ((status = 'deleted') = (deleted_at IS NOT NULL))
);

CREATE UNIQUE INDEX users_verified_phone_key
    ON public.users (phone_e164)
    WHERE phone_verified_at IS NOT NULL AND deleted_at IS NULL;

CREATE INDEX users_role_status_idx
    ON public.users (role, status);

CREATE INDEX users_created_at_idx
    ON public.users (created_at);

CREATE TRIGGER users_set_updated_at
    BEFORE UPDATE ON public.users
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 1.2 otp_challenges: Passwordless 6-digit OTP challenges & DB rate-limit ledger
CREATE TABLE public.otp_challenges (
    id             uuid        PRIMARY KEY DEFAULT uuidv7(),
    user_id        uuid        NULL,
    channel        text        NOT NULL,
    destination    citext      NOT NULL,
    purpose        text        NOT NULL,
    code_salt      bytea       NULL,
    code_hash      bytea       NULL,
    provider_ref   text        NULL,
    attempt_count  smallint    NOT NULL DEFAULT 0,
    expires_at     timestamptz NOT NULL,
    consumed_at    timestamptz NULL,
    invalidated_at timestamptz NULL,
    request_ip     inet        NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT otp_challenges_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES public.users (id) ON DELETE CASCADE,
    CONSTRAINT otp_challenges_channel_check
        CHECK (channel IN ('email', 'sms')),
    CONSTRAINT otp_challenges_purpose_check
        CHECK (purpose IN ('sign_in', 'verify_phone')),
    CONSTRAINT otp_challenges_attempt_count_check
        CHECK (attempt_count BETWEEN 0 AND 5),
    CONSTRAINT otp_challenges_expires_after_created_check
        CHECK (expires_at > created_at),
    CONSTRAINT otp_challenges_consumed_invalidated_excl_check
        CHECK (NOT (consumed_at IS NOT NULL AND invalidated_at IS NOT NULL)),
    CONSTRAINT otp_challenges_salt_hash_pair_check
        CHECK ((code_hash IS NULL) = (code_salt IS NULL)),
    CONSTRAINT otp_challenges_channel_delivery_check
        CHECK (
            (channel = 'email' AND code_hash IS NOT NULL)
            OR (channel = 'sms' AND (provider_ref IS NOT NULL OR code_hash IS NOT NULL))
        )
);

-- At most one active (unconsumed, uninvalidated) challenge per (destination, purpose)
CREATE UNIQUE INDEX otp_challenges_open_dest_purpose_key
    ON public.otp_challenges (destination, purpose)
    WHERE consumed_at IS NULL AND invalidated_at IS NULL;

CREATE INDEX otp_challenges_destination_created_idx
    ON public.otp_challenges (destination, created_at DESC);

CREATE INDEX otp_challenges_request_ip_created_idx
    ON public.otp_challenges (request_ip, created_at DESC);

CREATE INDEX otp_challenges_expires_at_idx
    ON public.otp_challenges (expires_at);

CREATE INDEX otp_challenges_user_id_idx
    ON public.otp_challenges (user_id);

-- 1.3 sessions: Revocable server-side session state backing JWT refresh/session tokens
CREATE TABLE public.sessions (
    id                  uuid        PRIMARY KEY DEFAULT uuidv7(),
    user_id             uuid        NOT NULL,
    token_hash          bytea       NOT NULL,
    mfa_verified_at     timestamptz NULL,
    last_seen_at        timestamptz NOT NULL DEFAULT now(),
    idle_expires_at     timestamptz NOT NULL,
    absolute_expires_at timestamptz NOT NULL,
    revoked_at          timestamptz NULL,
    revoke_reason       text        NULL,
    ip                  inet        NULL,
    user_agent          text        NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT sessions_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES public.users (id) ON DELETE CASCADE,
    CONSTRAINT sessions_token_hash_key
        UNIQUE (token_hash),
    CONSTRAINT sessions_expiry_order_check
        CHECK (idle_expires_at <= absolute_expires_at),
    CONSTRAINT sessions_revoke_reason_check
        CHECK (
            revoke_reason IS NULL
            OR revoke_reason IN (
                'logout',
                'suspended',
                'role_changed',
                'contact_changed',
                'mfa_reset',
                'admin',
                'rotated'
            )
        ),
    CONSTRAINT sessions_revoked_pair_check
        CHECK ((revoked_at IS NULL) = (revoke_reason IS NULL))
);

CREATE INDEX sessions_active_user_idx
    ON public.sessions (user_id)
    WHERE revoked_at IS NULL;

CREATE INDEX sessions_absolute_expires_idx
    ON public.sessions (absolute_expires_at);

-- 1.4 staff_totp_credentials: 1:1 encrypted TOTP authenticator secret for staff
CREATE TABLE public.staff_totp_credentials (
    user_id          uuid        PRIMARY KEY,
    secret_encrypted bytea       NOT NULL,
    confirmed_at     timestamptz NULL,
    last_used_step   bigint      NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT staff_totp_credentials_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES public.users (id) ON DELETE CASCADE,
    CONSTRAINT staff_totp_credentials_last_used_step_check
        CHECK (last_used_step IS NULL OR last_used_step >= 0)
);

CREATE TRIGGER staff_totp_credentials_set_updated_at
    BEFORE UPDATE ON public.staff_totp_credentials
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 1.5 staff_recovery_codes: Single-use hashed fallback codes for staff MFA
CREATE TABLE public.staff_recovery_codes (
    id         uuid        PRIMARY KEY DEFAULT uuidv7(),
    user_id    uuid        NOT NULL,
    code_hash  bytea       NOT NULL,
    used_at    timestamptz NULL,
    created_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT staff_recovery_codes_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES public.users (id) ON DELETE CASCADE,
    CONSTRAINT staff_recovery_codes_user_hash_key
        UNIQUE (user_id, code_hash)
);

-- =============================================================================
-- 2. MEDIA, WEBSITE CMS & SITE SETTINGS (5 Tables)
-- =============================================================================

-- 2.1 media_assets: Uploaded images & private downloadable course documents (Cloudflare R2)
CREATE TABLE public.media_assets (
    id                uuid        PRIMARY KEY DEFAULT uuidv7(),
    visibility        text        NOT NULL,
    storage_key       text        NOT NULL,
    original_filename text        NOT NULL,
    mime_type         text        NOT NULL,
    size_bytes        bigint      NOT NULL,
    alt_text          text        NULL,
    status            text        NOT NULL DEFAULT 'pending',
    uploaded_by       uuid        NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT media_assets_storage_key_key
        UNIQUE (storage_key),
    CONSTRAINT media_assets_uploaded_by_fkey
        FOREIGN KEY (uploaded_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT media_assets_visibility_check
        CHECK (visibility IN ('public', 'private')),
    CONSTRAINT media_assets_size_bytes_check
        CHECK (size_bytes > 0 AND size_bytes <= 104857600),
    CONSTRAINT media_assets_status_check
        CHECK (status IN ('pending', 'ready'))
);

CREATE INDEX media_assets_pending_created_idx
    ON public.media_assets (created_at)
    WHERE status = 'pending';

CREATE TRIGGER media_assets_set_updated_at
    BEFORE UPDATE ON public.media_assets
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 2.2 pages: Editable CMS pages (company story, founder bio, policies) with draft/publish copies
CREATE TABLE public.pages (
    id                uuid        PRIMARY KEY DEFAULT uuidv7(),
    slug              text        NOT NULL,
    title             text        NOT NULL,
    draft_content     jsonb       NOT NULL DEFAULT '{"sections": []}'::jsonb,
    published_content jsonb       NULL,
    published_at      timestamptz NULL,
    published_by      uuid        NULL,
    updated_by        uuid        NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT pages_slug_key
        UNIQUE (slug),
    CONSTRAINT pages_published_by_fkey
        FOREIGN KEY (published_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT pages_updated_by_fkey
        FOREIGN KEY (updated_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT pages_slug_format_check
        CHECK (slug ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'),
    CONSTRAINT pages_title_length_check
        CHECK (char_length(btrim(title)) BETWEEN 1 AND 160),
    CONSTRAINT pages_draft_content_object_check
        CHECK (jsonb_typeof(draft_content) = 'object'),
    CONSTRAINT pages_published_content_object_check
        CHECK (published_content IS NULL OR jsonb_typeof(published_content) = 'object'),
    CONSTRAINT pages_published_pair_check
        CHECK ((published_content IS NULL) = (published_at IS NULL))
);

CREATE TRIGGER pages_set_updated_at
    BEFORE UPDATE ON public.pages
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 2.3 faqs: Questions & sanitized answers segmented by site area
CREATE TABLE public.faqs (
    id           uuid        PRIMARY KEY DEFAULT uuidv7(),
    topic        text        NOT NULL,
    question     text        NOT NULL,
    answer       text        NOT NULL,
    position     int         NOT NULL DEFAULT 0,
    is_published boolean     NOT NULL DEFAULT false,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT faqs_topic_check
        CHECK (topic IN ('general', 'solutions', 'institute')),
    CONSTRAINT faqs_position_check
        CHECK (position >= 0)
);

CREATE INDEX faqs_topic_position_pub_idx
    ON public.faqs (topic, position)
    WHERE is_published;

CREATE TRIGGER faqs_set_updated_at
    BEFORE UPDATE ON public.faqs
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 2.4 team_members: Founder and team profiles
CREATE TABLE public.team_members (
    id             uuid        PRIMARY KEY DEFAULT uuidv7(),
    full_name      text        NOT NULL,
    role_title     text        NOT NULL,
    bio            text        NULL,
    photo_asset_id uuid        NULL,
    position       int         NOT NULL DEFAULT 0,
    is_published   boolean     NOT NULL DEFAULT false,
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT team_members_photo_asset_id_fkey
        FOREIGN KEY (photo_asset_id) REFERENCES public.media_assets (id) ON DELETE SET NULL,
    CONSTRAINT team_members_full_name_length_check
        CHECK (char_length(btrim(full_name)) BETWEEN 1 AND 120),
    CONSTRAINT team_members_role_title_length_check
        CHECK (char_length(btrim(role_title)) BETWEEN 1 AND 120),
    CONSTRAINT team_members_position_check
        CHECK (position >= 0)
);

CREATE INDEX team_members_position_pub_idx
    ON public.team_members (position)
    WHERE is_published;

CREATE TRIGGER team_members_set_updated_at
    BEFORE UPDATE ON public.team_members
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 2.5 site_settings: Non-secret editable site configuration (contacts, social links, SMS toggle)
CREATE TABLE public.site_settings (
    key        text        PRIMARY KEY,
    value      jsonb       NOT NULL,
    is_public  boolean     NOT NULL DEFAULT false,
    updated_by uuid        NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT site_settings_updated_by_fkey
        FOREIGN KEY (updated_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT site_settings_key_format_check
        CHECK (key ~ '^[a-z0-9]+(?:\.[a-z0-9_]+)*$')
);

CREATE TRIGGER site_settings_set_updated_at
    BEFORE UPDATE ON public.site_settings
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- =============================================================================
-- 3. NEUROAI SOLUTIONS: SERVICES, INDUSTRIES, PORTFOLIO & INQUIRIES (5 Tables)
-- =============================================================================

-- 3.1 services: Services offered by NeuroAI Solutions
CREATE TABLE public.services (
    id             uuid        PRIMARY KEY DEFAULT uuidv7(),
    slug           text        NOT NULL,
    name           text        NOT NULL,
    summary        text        NOT NULL,
    description    text        NULL,
    image_asset_id uuid        NULL,
    position       int         NOT NULL DEFAULT 0,
    is_published   boolean     NOT NULL DEFAULT false,
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT services_slug_key
        UNIQUE (slug),
    CONSTRAINT services_image_asset_id_fkey
        FOREIGN KEY (image_asset_id) REFERENCES public.media_assets (id) ON DELETE SET NULL,
    CONSTRAINT services_slug_format_check
        CHECK (slug ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'),
    CONSTRAINT services_name_length_check
        CHECK (char_length(btrim(name)) BETWEEN 1 AND 120),
    CONSTRAINT services_summary_length_check
        CHECK (char_length(summary) <= 300),
    CONSTRAINT services_position_check
        CHECK (position >= 0)
);

CREATE INDEX services_position_pub_idx
    ON public.services (position)
    WHERE is_published;

CREATE TRIGGER services_set_updated_at
    BEFORE UPDATE ON public.services
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 3.2 industries: Industries served by NeuroAI Solutions
CREATE TABLE public.industries (
    id           uuid        PRIMARY KEY DEFAULT uuidv7(),
    slug         text        NOT NULL,
    name         text        NOT NULL,
    description  text        NULL,
    position     int         NOT NULL DEFAULT 0,
    is_published boolean     NOT NULL DEFAULT false,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT industries_slug_key
        UNIQUE (slug),
    CONSTRAINT industries_slug_format_check
        CHECK (slug ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'),
    CONSTRAINT industries_name_length_check
        CHECK (char_length(btrim(name)) BETWEEN 1 AND 120),
    CONSTRAINT industries_position_check
        CHECK (position >= 0)
);

CREATE INDEX industries_position_pub_idx
    ON public.industries (position)
    WHERE is_published;

CREATE TRIGGER industries_set_updated_at
    BEFORE UPDATE ON public.industries
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 3.3 portfolio_projects: Past client projects showcased on NeuroAI Solutions
CREATE TABLE public.portfolio_projects (
    id             uuid        PRIMARY KEY DEFAULT uuidv7(),
    slug           text        NOT NULL,
    title          text        NOT NULL,
    client_name    text        NULL,
    summary        text        NOT NULL,
    description    text        NULL,
    project_url    text        NULL,
    image_asset_id uuid        NULL,
    industry_id    uuid        NULL,
    position       int         NOT NULL DEFAULT 0,
    is_published   boolean     NOT NULL DEFAULT false,
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT portfolio_projects_slug_key
        UNIQUE (slug),
    CONSTRAINT portfolio_projects_image_asset_id_fkey
        FOREIGN KEY (image_asset_id) REFERENCES public.media_assets (id) ON DELETE SET NULL,
    CONSTRAINT portfolio_projects_industry_id_fkey
        FOREIGN KEY (industry_id) REFERENCES public.industries (id) ON DELETE SET NULL,
    CONSTRAINT portfolio_projects_slug_format_check
        CHECK (slug ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'),
    CONSTRAINT portfolio_projects_title_length_check
        CHECK (char_length(btrim(title)) BETWEEN 1 AND 160),
    CONSTRAINT portfolio_projects_summary_length_check
        CHECK (char_length(summary) <= 300),
    CONSTRAINT portfolio_projects_url_check
        CHECK (project_url IS NULL OR project_url ~ '^https?://'),
    CONSTRAINT portfolio_projects_position_check
        CHECK (position >= 0)
);

CREATE INDEX portfolio_projects_position_pub_idx
    ON public.portfolio_projects (position)
    WHERE is_published;

CREATE INDEX portfolio_projects_industry_id_idx
    ON public.portfolio_projects (industry_id);

CREATE TRIGGER portfolio_projects_set_updated_at
    BEFORE UPDATE ON public.portfolio_projects
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 3.4 portfolio_project_services: Many-to-many join linking projects and services
CREATE TABLE public.portfolio_project_services (
    project_id uuid        NOT NULL,
    service_id uuid        NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT portfolio_project_services_pkey
        PRIMARY KEY (project_id, service_id),
    CONSTRAINT portfolio_project_services_project_id_fkey
        FOREIGN KEY (project_id) REFERENCES public.portfolio_projects (id) ON DELETE CASCADE,
    CONSTRAINT portfolio_project_services_service_id_fkey
        FOREIGN KEY (service_id) REFERENCES public.services (id) ON DELETE CASCADE
);

CREATE INDEX portfolio_project_services_service_id_idx
    ON public.portfolio_project_services (service_id);

-- 3.5 contact_inquiries: Public lead capture & staff triage queue
CREATE TABLE public.contact_inquiries (
    id          uuid        PRIMARY KEY DEFAULT uuidv7(),
    full_name   text        NOT NULL,
    email       citext      NOT NULL,
    phone       text        NULL,
    company     text        NULL,
    service_id  uuid        NULL,
    source      text        NOT NULL DEFAULT 'main',
    message     text        NOT NULL,
    status      text        NOT NULL DEFAULT 'new',
    staff_notes text        NULL,
    handled_by  uuid        NULL,
    request_ip  inet        NULL,
    closed_at   timestamptz NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT contact_inquiries_service_id_fkey
        FOREIGN KEY (service_id) REFERENCES public.services (id) ON DELETE SET NULL,
    CONSTRAINT contact_inquiries_handled_by_fkey
        FOREIGN KEY (handled_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT contact_inquiries_full_name_length_check
        CHECK (char_length(btrim(full_name)) BETWEEN 1 AND 120),
    CONSTRAINT contact_inquiries_source_check
        CHECK (source IN ('main', 'solutions', 'institute')),
    CONSTRAINT contact_inquiries_message_length_check
        CHECK (char_length(btrim(message)) BETWEEN 1 AND 5000),
    CONSTRAINT contact_inquiries_status_check
        CHECK (status IN ('new', 'in_progress', 'closed', 'spam')),
    CONSTRAINT contact_inquiries_closed_at_check
        CHECK ((status = 'closed') = (closed_at IS NOT NULL))
);

CREATE INDEX contact_inquiries_status_created_idx
    ON public.contact_inquiries (status, created_at DESC);

CREATE INDEX contact_inquiries_email_idx
    ON public.contact_inquiries (email);

CREATE TRIGGER contact_inquiries_set_updated_at
    BEFORE UPDATE ON public.contact_inquiries
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- =============================================================================
-- 4. NEUROAI INSTITUTE: COURSES, MODULES, LESSONS & MATERIALS (5 Tables)
-- =============================================================================

-- 4.1 course_categories: Course catalog taxonomy
CREATE TABLE public.course_categories (
    id           uuid        PRIMARY KEY DEFAULT uuidv7(),
    slug         text        NOT NULL,
    name         citext      NOT NULL,
    description  text        NULL,
    position     int         NOT NULL DEFAULT 0,
    is_published boolean     NOT NULL DEFAULT false,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT course_categories_slug_key
        UNIQUE (slug),
    CONSTRAINT course_categories_name_key
        UNIQUE (name),
    CONSTRAINT course_categories_slug_format_check
        CHECK (slug ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'),
    CONSTRAINT course_categories_position_check
        CHECK (position >= 0)
);

CREATE TRIGGER course_categories_set_updated_at
    BEFORE UPDATE ON public.course_categories
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 4.2 courses: Courses sold by NeuroAI Institute of Technology
CREATE TABLE public.courses (
    id                 uuid        PRIMARY KEY DEFAULT uuidv7(),
    category_id        uuid        NULL,
    slug               text        NOT NULL,
    title              text        NOT NULL,
    summary            text        NULL,
    description        text        NULL,
    format             text        NOT NULL DEFAULT 'recorded',
    duration_text      text        NULL,
    price_cents        int         NULL,
    currency           char(3)     NOT NULL DEFAULT 'USD',
    thumbnail_asset_id uuid        NULL,
    status             text        NOT NULL DEFAULT 'draft',
    live_schedule      text        NULL,
    live_join_url      text        NULL,
    published_at       timestamptz NULL,
    archived_at        timestamptz NULL,
    created_by         uuid        NOT NULL,
    updated_by         uuid        NULL,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    deleted_at         timestamptz NULL,

    CONSTRAINT courses_slug_key
        UNIQUE (slug),
    CONSTRAINT courses_category_id_fkey
        FOREIGN KEY (category_id) REFERENCES public.course_categories (id) ON DELETE RESTRICT,
    CONSTRAINT courses_thumbnail_asset_id_fkey
        FOREIGN KEY (thumbnail_asset_id) REFERENCES public.media_assets (id) ON DELETE SET NULL,
    CONSTRAINT courses_created_by_fkey
        FOREIGN KEY (created_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT courses_updated_by_fkey
        FOREIGN KEY (updated_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT courses_slug_format_check
        CHECK (slug ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'),
    CONSTRAINT courses_title_length_check
        CHECK (char_length(btrim(title)) BETWEEN 1 AND 160),
    CONSTRAINT courses_summary_length_check
        CHECK (summary IS NULL OR char_length(summary) <= 300),
    CONSTRAINT courses_format_check
        CHECK (format IN ('recorded', 'live', 'hybrid')),
    CONSTRAINT courses_price_cents_check
        CHECK (price_cents IS NULL OR price_cents >= 50),
    CONSTRAINT courses_currency_check
        CHECK (currency = 'USD'),
    CONSTRAINT courses_status_check
        CHECK (status IN ('draft', 'published', 'archived')),
    CONSTRAINT courses_live_join_url_check
        CHECK (live_join_url IS NULL OR live_join_url ~ '^https://'),
    CONSTRAINT courses_publish_completeness_check
        CHECK (
            status <> 'published'
            OR (
                category_id IS NOT NULL
                AND description IS NOT NULL
                AND price_cents IS NOT NULL
                AND published_at IS NOT NULL
                AND deleted_at IS NULL
            )
        ),
    CONSTRAINT courses_live_publish_check
        CHECK (
            status <> 'published'
            OR format = 'recorded'
            OR (live_schedule IS NOT NULL AND live_join_url IS NOT NULL)
        ),
    CONSTRAINT courses_archived_at_check
        CHECK (status <> 'archived' OR archived_at IS NOT NULL),
    CONSTRAINT courses_deleted_not_published_check
        CHECK (deleted_at IS NULL OR status <> 'published')
);

CREATE INDEX courses_category_published_idx
    ON public.courses (category_id, published_at DESC)
    WHERE status = 'published' AND deleted_at IS NULL;

CREATE INDEX courses_status_idx
    ON public.courses (status);

CREATE INDEX courses_category_id_idx
    ON public.courses (category_id);

CREATE TRIGGER courses_set_updated_at
    BEFORE UPDATE ON public.courses
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 4.3 course_modules: Optional ordered modules grouping lessons within a course
CREATE TABLE public.course_modules (
    id           uuid        PRIMARY KEY DEFAULT uuidv7(),
    course_id    uuid        NOT NULL,
    title        text        NOT NULL,
    description  text        NULL,
    position     int         NOT NULL,
    is_published boolean     NOT NULL DEFAULT false,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    deleted_at   timestamptz NULL,

    CONSTRAINT course_modules_id_course_key
        UNIQUE (id, course_id),
    CONSTRAINT course_modules_course_id_fkey
        FOREIGN KEY (course_id) REFERENCES public.courses (id) ON DELETE RESTRICT,
    CONSTRAINT course_modules_title_length_check
        CHECK (char_length(btrim(title)) BETWEEN 1 AND 160),
    CONSTRAINT course_modules_position_check
        CHECK (position >= 1),
    CONSTRAINT course_modules_publish_not_deleted_check
        CHECK (NOT is_published OR deleted_at IS NULL),
    CONSTRAINT course_modules_course_position_excl
        EXCLUDE USING gist (course_id WITH =, position WITH =)
        WHERE (deleted_at IS NULL)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE INDEX course_modules_course_position_idx
    ON public.course_modules (course_id, position);

CREATE TRIGGER course_modules_set_updated_at
    BEFORE UPDATE ON public.course_modules
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 4.4 lessons: Ordered course lessons (video via Bunny Stream or rich text)
CREATE TABLE public.lessons (
    id                uuid        PRIMARY KEY DEFAULT uuidv7(),
    course_id         uuid        NOT NULL,
    module_id         uuid        NULL,
    title             text        NOT NULL,
    description       text        NULL,
    lesson_type       text        NOT NULL,
    position          int         NOT NULL,
    body              text        NULL,
    video_provider_id text        NULL,
    video_status      text        NOT NULL DEFAULT 'none',
    duration_seconds  int         NULL,
    is_published      boolean     NOT NULL DEFAULT false,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    deleted_at        timestamptz NULL,

    CONSTRAINT lessons_id_course_key
        UNIQUE (id, course_id),
    CONSTRAINT lessons_video_provider_id_key
        UNIQUE (video_provider_id),
    CONSTRAINT lessons_course_id_fkey
        FOREIGN KEY (course_id) REFERENCES public.courses (id) ON DELETE RESTRICT,
    -- Guarantees a lesson can only reference a module belonging to the same course
    CONSTRAINT lessons_module_course_fkey
        FOREIGN KEY (module_id, course_id)
        REFERENCES public.course_modules (id, course_id)
        ON DELETE SET NULL (module_id),
    CONSTRAINT lessons_title_length_check
        CHECK (char_length(btrim(title)) BETWEEN 1 AND 160),
    CONSTRAINT lessons_type_check
        CHECK (lesson_type IN ('video', 'text')),
    CONSTRAINT lessons_position_check
        CHECK (position >= 1),
    CONSTRAINT lessons_video_status_check
        CHECK (video_status IN ('none', 'uploading', 'processing', 'ready', 'failed')),
    CONSTRAINT lessons_duration_seconds_check
        CHECK (duration_seconds IS NULL OR duration_seconds > 0),
    CONSTRAINT lessons_video_fields_check
        CHECK (
            lesson_type = 'video'
            OR (video_provider_id IS NULL AND video_status = 'none')
        ),
    CONSTRAINT lessons_publish_check
        CHECK (
            NOT is_published
            OR (deleted_at IS NULL AND (lesson_type <> 'video' OR video_status = 'ready'))
        ),
    -- Deferrable exclusion allows atomic position swaps inside one transaction
    CONSTRAINT lessons_course_position_excl
        EXCLUDE USING gist (course_id WITH =, position WITH =)
        WHERE (deleted_at IS NULL)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE INDEX lessons_course_position_idx
    ON public.lessons (course_id, position);

CREATE INDEX lessons_module_id_idx
    ON public.lessons (module_id);

CREATE TRIGGER lessons_set_updated_at
    BEFORE UPDATE ON public.lessons
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 4.5 learning_materials: Slides and downloadable private files attached to lessons
CREATE TABLE public.learning_materials (
    id         uuid        PRIMARY KEY DEFAULT uuidv7(),
    lesson_id  uuid        NOT NULL,
    asset_id   uuid        NOT NULL,
    title      text        NOT NULL,
    position   int         NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT learning_materials_lesson_asset_key
        UNIQUE (lesson_id, asset_id),
    CONSTRAINT learning_materials_lesson_id_fkey
        FOREIGN KEY (lesson_id) REFERENCES public.lessons (id) ON DELETE CASCADE,
    CONSTRAINT learning_materials_asset_id_fkey
        FOREIGN KEY (asset_id) REFERENCES public.media_assets (id) ON DELETE RESTRICT,
    CONSTRAINT learning_materials_title_length_check
        CHECK (char_length(btrim(title)) BETWEEN 1 AND 160),
    CONSTRAINT learning_materials_position_check
        CHECK (position >= 1)
);

CREATE INDEX learning_materials_lesson_position_idx
    ON public.learning_materials (lesson_id, position);

CREATE INDEX learning_materials_asset_id_idx
    ON public.learning_materials (asset_id);

CREATE TRIGGER learning_materials_set_updated_at
    BEFORE UPDATE ON public.learning_materials
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- =============================================================================
-- 5. STRIPE PAYMENTS & WEBHOOK IDEMPOTENCY (2 Tables)
-- =============================================================================

-- 5.1 payments: Immutable checkout & payment ledger (never hard-deleted)
CREATE TABLE public.payments (
    id                         uuid        PRIMARY KEY DEFAULT uuidv7(),
    user_id                    uuid        NOT NULL,
    course_id                  uuid        NOT NULL,
    status                     text        NOT NULL DEFAULT 'pending',
    amount_cents               int         NOT NULL,
    currency                   char(3)     NOT NULL DEFAULT 'USD',
    course_title               text        NOT NULL,
    amount_refunded_cents      int         NOT NULL DEFAULT 0,
    stripe_checkout_session_id text        NULL,
    stripe_payment_intent_id   text        NULL,
    checkout_expires_at        timestamptz NULL,
    dispute_status             text        NULL,
    needs_review               boolean     NOT NULL DEFAULT false,
    review_reason              text        NULL,
    paid_at                    timestamptz NULL,
    refunded_at                timestamptz NULL,
    created_at                 timestamptz NOT NULL DEFAULT now(),
    updated_at                 timestamptz NOT NULL DEFAULT now(),

    -- Composite key referenced by enrollments so a payment cannot be bound to another user/course
    CONSTRAINT payments_id_user_course_key
        UNIQUE (id, user_id, course_id),
    CONSTRAINT payments_stripe_checkout_session_id_key
        UNIQUE (stripe_checkout_session_id),
    CONSTRAINT payments_stripe_payment_intent_id_key
        UNIQUE (stripe_payment_intent_id),
    CONSTRAINT payments_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT payments_course_id_fkey
        FOREIGN KEY (course_id) REFERENCES public.courses (id) ON DELETE RESTRICT,
    CONSTRAINT payments_status_check
        CHECK (status IN ('pending', 'paid', 'failed', 'expired', 'partially_refunded', 'refunded')),
    CONSTRAINT payments_amount_cents_check
        CHECK (amount_cents > 0),
    CONSTRAINT payments_currency_check
        CHECK (currency = 'USD'),
    CONSTRAINT payments_amount_refunded_range_check
        CHECK (amount_refunded_cents >= 0 AND amount_refunded_cents <= amount_cents),
    CONSTRAINT payments_dispute_status_check
        CHECK (dispute_status IS NULL OR dispute_status IN ('open', 'won', 'lost')),
    CONSTRAINT payments_review_reason_value_check
        CHECK (
            review_reason IS NULL
            OR review_reason IN (
                'duplicate_purchase',
                'amount_mismatch',
                'partial_refund',
                'dispute',
                'course_unavailable'
            )
        ),
    CONSTRAINT payments_review_reason_pair_check
        CHECK ((NOT needs_review AND review_reason IS NULL) OR (needs_review AND review_reason IS NOT NULL)),
    CONSTRAINT payments_paid_fields_check
        CHECK (
            status NOT IN ('paid', 'partially_refunded', 'refunded')
            OR (paid_at IS NOT NULL AND stripe_payment_intent_id IS NOT NULL)
        ),
    CONSTRAINT payments_refund_status_check
        CHECK (
            (status = 'refunded' AND amount_refunded_cents = amount_cents AND refunded_at IS NOT NULL)
            OR (
                status = 'partially_refunded'
                AND amount_refunded_cents > 0
                AND amount_refunded_cents < amount_cents
                AND refunded_at IS NOT NULL
            )
            OR (status NOT IN ('refunded', 'partially_refunded') AND amount_refunded_cents = 0)
        )
);

-- At most one active pending checkout per student and course
CREATE UNIQUE INDEX payments_pending_user_course_key
    ON public.payments (user_id, course_id)
    WHERE status = 'pending';

CREATE INDEX payments_user_created_idx
    ON public.payments (user_id, created_at DESC);

CREATE INDEX payments_course_id_idx
    ON public.payments (course_id);

CREATE INDEX payments_status_created_idx
    ON public.payments (status, created_at DESC);

CREATE INDEX payments_needs_review_created_idx
    ON public.payments (created_at)
    WHERE needs_review;

CREATE TRIGGER payments_set_updated_at
    BEFORE UPDATE ON public.payments
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 5.2 stripe_webhook_events: Event de-duplication & idempotency ledger
CREATE TABLE public.stripe_webhook_events (
    id              uuid        PRIMARY KEY DEFAULT uuidv7(),
    stripe_event_id text        NOT NULL,
    event_type      text        NOT NULL,
    object_id       text        NULL,
    api_version     text        NULL,
    payload         jsonb       NULL,
    status          text        NOT NULL DEFAULT 'received',
    attempt_count   int         NOT NULL DEFAULT 0,
    last_error      text        NULL,
    received_at     timestamptz NOT NULL DEFAULT now(),
    processed_at    timestamptz NULL,

    CONSTRAINT stripe_webhook_events_stripe_event_id_key
        UNIQUE (stripe_event_id),
    CONSTRAINT stripe_webhook_events_status_check
        CHECK (status IN ('received', 'processed', 'ignored', 'failed')),
    CONSTRAINT stripe_webhook_events_attempt_count_check
        CHECK (attempt_count >= 0),
    CONSTRAINT stripe_webhook_events_processed_at_check
        CHECK ((status IN ('processed', 'ignored')) = (processed_at IS NOT NULL))
);

CREATE INDEX stripe_webhook_events_unprocessed_idx
    ON public.stripe_webhook_events (received_at)
    WHERE status IN ('received', 'failed');

CREATE INDEX stripe_webhook_events_object_id_idx
    ON public.stripe_webhook_events (object_id);

-- =============================================================================
-- 6. ENROLLMENTS & LEARNING PROGRESS (2 Tables)
-- =============================================================================

-- 6.1 enrollments: Single authority on student course access
CREATE TABLE public.enrollments (
    id            uuid        PRIMARY KEY DEFAULT uuidv7(),
    user_id       uuid        NOT NULL,
    course_id     uuid        NOT NULL,
    source        text        NOT NULL,
    payment_id    uuid        NULL,
    status        text        NOT NULL DEFAULT 'active',
    enrolled_at   timestamptz NOT NULL DEFAULT now(),
    completed_at  timestamptz NULL,
    revoked_at    timestamptz NULL,
    revoke_reason text        NULL,
    granted_by    uuid        NULL,
    grant_note    text        NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT enrollments_user_course_key
        UNIQUE (user_id, course_id),
    CONSTRAINT enrollments_id_course_key
        UNIQUE (id, course_id),
    CONSTRAINT enrollments_payment_id_key
        UNIQUE (payment_id),
    CONSTRAINT enrollments_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT enrollments_course_id_fkey
        FOREIGN KEY (course_id) REFERENCES public.courses (id) ON DELETE RESTRICT,
    CONSTRAINT enrollments_granted_by_fkey
        FOREIGN KEY (granted_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    -- Proves a purchase enrollment uses a payment made by this exact user for this exact course
    CONSTRAINT enrollments_payment_user_course_fkey
        FOREIGN KEY (payment_id, user_id, course_id)
        REFERENCES public.payments (id, user_id, course_id)
        ON DELETE RESTRICT,
    CONSTRAINT enrollments_source_check
        CHECK (source IN ('purchase', 'manual')),
    CONSTRAINT enrollments_status_check
        CHECK (status IN ('active', 'revoked')),
    CONSTRAINT enrollments_revoke_reason_check
        CHECK (revoke_reason IS NULL OR revoke_reason IN ('refund', 'dispute', 'admin')),
    CONSTRAINT enrollments_source_fields_check
        CHECK (
            (source = 'purchase' AND payment_id IS NOT NULL AND granted_by IS NULL)
            OR (source = 'manual' AND payment_id IS NULL AND granted_by IS NOT NULL)
        ),
    CONSTRAINT enrollments_revoked_fields_check
        CHECK (
            (status = 'revoked' AND revoked_at IS NOT NULL AND revoke_reason IS NOT NULL)
            OR (status = 'active' AND revoked_at IS NULL AND revoke_reason IS NULL)
        )
);

CREATE INDEX enrollments_course_status_idx
    ON public.enrollments (course_id, status);

CREATE TRIGGER enrollments_set_updated_at
    BEFORE UPDATE ON public.enrollments
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 6.2 lesson_progress: Per-enrollment, per-lesson watch position & completion
CREATE TABLE public.lesson_progress (
    enrollment_id         uuid        NOT NULL,
    lesson_id             uuid        NOT NULL,
    course_id             uuid        NOT NULL,
    last_position_seconds int         NOT NULL DEFAULT 0,
    watched_seconds       int         NOT NULL DEFAULT 0,
    watched_percent       smallint    NOT NULL DEFAULT 0,
    completed_at          timestamptz NULL,
    completion_source     text        NULL,
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT lesson_progress_pkey
        PRIMARY KEY (enrollment_id, lesson_id),
    -- Dual composite FKs make cross-course progress rows structurally impossible
    CONSTRAINT lesson_progress_enrollment_course_fkey
        FOREIGN KEY (enrollment_id, course_id)
        REFERENCES public.enrollments (id, course_id)
        ON DELETE CASCADE,
    CONSTRAINT lesson_progress_lesson_course_fkey
        FOREIGN KEY (lesson_id, course_id)
        REFERENCES public.lessons (id, course_id)
        ON DELETE RESTRICT,
    CONSTRAINT lesson_progress_last_position_seconds_check
        CHECK (last_position_seconds >= 0),
    CONSTRAINT lesson_progress_watched_seconds_check
        CHECK (watched_seconds >= 0),
    CONSTRAINT lesson_progress_watched_percent_check
        CHECK (watched_percent BETWEEN 0 AND 100),
    CONSTRAINT lesson_progress_completion_source_check
        CHECK (completion_source IS NULL OR completion_source IN ('auto', 'manual')),
    CONSTRAINT lesson_progress_completed_pair_check
        CHECK ((completed_at IS NULL) = (completion_source IS NULL))
);

CREATE INDEX lesson_progress_lesson_id_idx
    ON public.lesson_progress (lesson_id);

CREATE TRIGGER lesson_progress_set_updated_at
    BEFORE UPDATE ON public.lesson_progress
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- =============================================================================
-- 7. NOTIFICATIONS & APPEND-ONLY AUDIT LOGS (2 Tables)
-- =============================================================================

-- 7.1 notifications: Transactional email/SMS delivery record & retry queue
CREATE TABLE public.notifications (
    id                  uuid        PRIMARY KEY DEFAULT uuidv7(),
    user_id             uuid        NULL,
    channel             text        NOT NULL,
    template            text        NOT NULL,
    recipient           citext      NOT NULL,
    payload             jsonb       NOT NULL DEFAULT '{}'::jsonb,
    status              text        NOT NULL DEFAULT 'queued',
    attempt_count       int         NOT NULL DEFAULT 0,
    provider_message_id text        NULL,
    last_error          text        NULL,
    dedupe_key          text        NULL,
    sent_at             timestamptz NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT notifications_dedupe_key_key
        UNIQUE (dedupe_key),
    CONSTRAINT notifications_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES public.users (id) ON DELETE SET NULL,
    CONSTRAINT notifications_channel_check
        CHECK (channel IN ('email', 'sms')),
    -- Structural guard: plaintext OTP codes can never be stored in notification payloads
    CONSTRAINT notifications_payload_no_code_check
        CHECK (jsonb_typeof(payload) = 'object' AND NOT (payload ? 'code')),
    CONSTRAINT notifications_status_check
        CHECK (status IN ('queued', 'sent', 'failed', 'bounced', 'complained')),
    CONSTRAINT notifications_attempt_count_check
        CHECK (attempt_count >= 0)
);

CREATE INDEX notifications_retry_idx
    ON public.notifications (created_at)
    WHERE status IN ('queued', 'failed');

CREATE INDEX notifications_user_created_idx
    ON public.notifications (user_id, created_at DESC);

CREATE INDEX notifications_provider_message_id_idx
    ON public.notifications (provider_message_id)
    WHERE provider_message_id IS NOT NULL;

CREATE TRIGGER notifications_set_updated_at
    BEFORE UPDATE ON public.notifications
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 7.2 audit_logs: Append-only staff & security event ledger
CREATE TABLE public.audit_logs (
    id            uuid        PRIMARY KEY DEFAULT uuidv7(),
    actor_user_id uuid        NULL,
    action        text        NOT NULL,
    entity_type   text        NOT NULL,
    entity_id     text        NULL,
    metadata      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    ip            inet        NULL,
    request_id    text        NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT audit_logs_actor_user_id_fkey
        FOREIGN KEY (actor_user_id) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT audit_logs_metadata_object_check
        CHECK (jsonb_typeof(metadata) = 'object')
);

CREATE INDEX audit_logs_actor_created_idx
    ON public.audit_logs (actor_user_id, created_at DESC);

CREATE INDEX audit_logs_entity_created_idx
    ON public.audit_logs (entity_type, entity_id, created_at DESC);

CREATE INDEX audit_logs_action_created_idx
    ON public.audit_logs (action, created_at DESC);

-- Retention helper: sole authorized mechanism to purge expired audit_logs rows
CREATE OR REPLACE FUNCTION public.purge_audit_logs(
    p_older_than interval DEFAULT interval '12 months'
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    v_deleted bigint;
BEGIN
    IF p_older_than < interval '1 day' THEN
        RAISE EXCEPTION 'Retention window must be at least 1 day'
            USING ERRCODE = '22023';
    END IF;

    DELETE FROM public.audit_logs
    WHERE created_at < now() - p_older_than;

    GET DIAGNOSTICS v_deleted = ROW_COUNT;
    RETURN v_deleted;
END;
$$;

-- =============================================================================
-- 8. LEAST-PRIVILEGE GRANTS (neuro_app vs. neuro_owner)
-- =============================================================================

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON FUNCTION public.purge_audit_logs(interval) FROM PUBLIC;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'neuro_app') THEN
        GRANT USAGE ON SCHEMA public TO neuro_app;

        -- Standard DML on all 25 operational tables
        GRANT SELECT, INSERT, UPDATE, DELETE ON
            public.users,
            public.otp_challenges,
            public.sessions,
            public.staff_totp_credentials,
            public.staff_recovery_codes,
            public.media_assets,
            public.pages,
            public.faqs,
            public.team_members,
            public.site_settings,
            public.services,
            public.industries,
            public.portfolio_projects,
            public.portfolio_project_services,
            public.contact_inquiries,
            public.course_categories,
            public.courses,
            public.course_modules,
            public.lessons,
            public.learning_materials,
            public.payments,
            public.stripe_webhook_events,
            public.enrollments,
            public.lesson_progress,
            public.notifications
        TO neuro_app;

        -- Append-only access on audit_logs (UPDATE, DELETE, TRUNCATE explicitly withheld)
        REVOKE ALL ON public.audit_logs FROM neuro_app;
        GRANT SELECT, INSERT ON public.audit_logs TO neuro_app;

        -- Allow scheduled cleanup job under neuro_app to call retention function
        GRANT EXECUTE ON FUNCTION public.purge_audit_logs(interval) TO neuro_app;
    END IF;
END
$$;

COMMIT;
