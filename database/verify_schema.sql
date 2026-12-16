-- =============================================================================
-- NeuroAI Tech Solutions LLC — PostgreSQL 18 Schema & Rule Verification Suite
-- =============================================================================
-- Executes 26-table inventory checks, extension/trigger checks, and 24 positive
-- & negative constraint/security rule checks inside a rolled-back transaction
-- (leaves the target database completely clean).
--
-- Usage:
--   psql -v ON_ERROR_STOP=1 -U neuro_owner -d neuroai_dev -f database/verify_schema.sql
-- =============================================================================

\set ON_ERROR_STOP on

BEGIN;

DO $$
DECLARE
    v_expected_tables text[] := ARRAY[
        'users',
        'otp_challenges',
        'sessions',
        'staff_totp_credentials',
        'staff_recovery_codes',
        'media_assets',
        'pages',
        'faqs',
        'team_members',
        'site_settings',
        'services',
        'industries',
        'portfolio_projects',
        'portfolio_project_services',
        'contact_inquiries',
        'course_categories',
        'courses',
        'course_modules',
        'lessons',
        'learning_materials',
        'payments',
        'stripe_webhook_events',
        'enrollments',
        'lesson_progress',
        'notifications',
        'audit_logs'
    ];
    v_missing_tables  text[];
    v_trigger_count   int;
    v_ext_count       int;

    -- Fixture IDs
    v_admin_id        uuid;
    v_student_a_id    uuid;
    v_student_b_id    uuid;
    v_pub_asset_id    uuid;
    v_priv_asset_id   uuid;
    v_service_id      uuid;
    v_industry_id     uuid;
    v_project_id      uuid;
    v_cat_id          uuid;
    v_course_a_id     uuid;
    v_course_b_id     uuid;
    v_mod_a_id        uuid;
    v_mod_b_id        uuid;
    v_lesson_a1_id    uuid;
    v_lesson_a2_id    uuid;
    v_lesson_b1_id    uuid;
    v_payment_a_id    uuid;
    v_payment_a2_id   uuid;
    v_enroll_a_id     uuid;
    v_audit_id        uuid;
    v_before_upd      timestamptz;
    v_after_upd       timestamptz;
    v_check_mod       uuid;
    v_check_course    uuid;
    v_sqlstate        text;
BEGIN
    -- =========================================================================
    -- CHECK 0: Extensions, Tables, Triggers & Native uuidv7()
    -- =========================================================================
    SELECT count(*) INTO v_ext_count
    FROM pg_extension
    WHERE extname IN ('citext', 'btree_gist');

    IF v_ext_count <> 2 THEN
        RAISE EXCEPTION 'FAIL [0a]: Expected citext and btree_gist extensions (found %)', v_ext_count;
    END IF;

    PERFORM uuidv7();

    SELECT array_agg(t) INTO v_missing_tables
    FROM unnest(v_expected_tables) AS t
    WHERE NOT EXISTS (
        SELECT 1
        FROM information_schema.tables
        WHERE table_schema = 'neuroai'
          AND table_type = 'BASE TABLE'
          AND table_name = t
    );

    IF v_missing_tables IS NOT NULL THEN
        RAISE EXCEPTION 'FAIL [0b]: Missing tables: %', v_missing_tables;
    END IF;

    SELECT count(*) INTO v_trigger_count
    FROM pg_trigger tg
    JOIN pg_proc p ON p.oid = tg.tgfoid
    WHERE p.proname = 'set_updated_at'
      AND p.pronamespace = 'neuroai'::regnamespace
      AND NOT tg.tgisinternal;

    IF v_trigger_count <> 20 THEN
        RAISE EXCEPTION 'FAIL [0c]: Expected 20 set_updated_at triggers, found %', v_trigger_count;
    END IF;

    RAISE NOTICE 'PASS [0]: Extensions (citext, btree_gist), uuidv7(), all 26 tables, and 20 triggers verified.';

    -- =========================================================================
    -- SEED VALID FIXTURES ACROSS ALL 26 TABLES
    -- =========================================================================
    INSERT INTO neuroai.users (email, first_name, last_name, phone_e164, role, status, email_verified_at, phone_verified_at)
    VALUES ('owner@neuroai.example', 'Imran', 'Siddiqui', '+14155550101', 'super_admin', 'active', now(), now())
    RETURNING id INTO v_admin_id;

    INSERT INTO neuroai.users (email, first_name, last_name, role, status, email_verified_at)
    VALUES ('ayesha@student.example', 'Ayesha', 'Khan', 'student', 'active', now())
    RETURNING id INTO v_student_a_id;

    INSERT INTO neuroai.users (email, first_name, last_name, role, status, email_verified_at)
    VALUES ('daniel@student.example', 'Daniel', 'Brooks', 'student', 'active', now())
    RETURNING id INTO v_student_b_id;

    INSERT INTO neuroai.staff_totp_credentials (user_id, secret_encrypted, confirmed_at, last_used_step)
    VALUES (v_admin_id, '\xdeadbeef'::bytea, now(), 58000000);

    INSERT INTO neuroai.staff_recovery_codes (user_id, code_hash)
    VALUES (v_admin_id, '\x01020304'::bytea);

    INSERT INTO neuroai.sessions (user_id, token_hash, mfa_verified_at, idle_expires_at, absolute_expires_at)
    VALUES (v_admin_id, '\xaaaa0001'::bytea, now(), now() + interval '30 minutes', now() + interval '12 hours');

    INSERT INTO neuroai.otp_challenges (user_id, channel, destination, purpose, code_salt, code_hash, expires_at)
    VALUES (
        v_student_a_id,
        'email',
        'ayesha@student.example',
        'sign_in',
        '\x11112222333344445555666677778888'::bytea,
        '\x9999aaaabbbbccccddddeeeeffff0000'::bytea,
        now() + interval '10 minutes'
    );

    INSERT INTO neuroai.media_assets (visibility, storage_key, original_filename, mime_type, size_bytes, status, uploaded_by)
    VALUES ('public', 'pub/hero-verify.png', 'hero.png', 'image/png', 102400, 'ready', v_admin_id)
    RETURNING id INTO v_pub_asset_id;

    INSERT INTO neuroai.media_assets (visibility, storage_key, original_filename, mime_type, size_bytes, status, uploaded_by)
    VALUES ('private', 'priv/week1-slides.pdf', 'week1.pdf', 'application/pdf', 204800, 'ready', v_admin_id)
    RETURNING id INTO v_priv_asset_id;

    INSERT INTO neuroai.pages (slug, title, draft_content, published_content, published_at, published_by, updated_by)
    VALUES ('about', 'About NeuroAI', '{"sections":[{"type":"hero"}]}'::jsonb, '{"sections":[{"type":"hero"}]}'::jsonb, now(), v_admin_id, v_admin_id);

    INSERT INTO neuroai.faqs (topic, question, answer, position, is_published)
    VALUES ('general', 'What is NeuroAI?', '<p>AI Solutions & Institute.</p>', 1, true);

    INSERT INTO neuroai.team_members (full_name, role_title, bio, photo_asset_id, position, is_published)
    VALUES ('Imran Siddiqui', 'Founder & CEO', 'AI Architect', v_pub_asset_id, 1, true);

    INSERT INTO neuroai.site_settings (key, value, is_public, updated_by)
    VALUES ('contact.email', '"hello@neuroai.example"'::jsonb, true, v_admin_id);

    INSERT INTO neuroai.services (slug, name, summary, image_asset_id, position, is_published)
    VALUES ('ai-consulting', 'AI Consulting', 'Enterprise AI systems.', v_pub_asset_id, 1, true)
    RETURNING id INTO v_service_id;

    INSERT INTO neuroai.industries (slug, name, position, is_published)
    VALUES ('healthcare', 'Healthcare', 1, true)
    RETURNING id INTO v_industry_id;

    INSERT INTO neuroai.portfolio_projects (slug, title, summary, project_url, image_asset_id, industry_id, position, is_published)
    VALUES ('clinical-copilot', 'Clinical Copilot', 'Diagnostic triage assistant.', 'https://neuroai.example/cases/copilot', v_pub_asset_id, v_industry_id, 1, true)
    RETURNING id INTO v_project_id;

    INSERT INTO neuroai.portfolio_project_services (project_id, service_id)
    VALUES (v_project_id, v_service_id);

    INSERT INTO neuroai.contact_inquiries (full_name, email, service_id, source, message, status)
    VALUES ('Lead Client', 'client@acme.example', v_service_id, 'solutions', 'Interested in AI consulting.', 'new');

    INSERT INTO neuroai.course_categories (slug, name, position, is_published)
    VALUES ('applied-ai', 'Applied AI', 1, true)
    RETURNING id INTO v_cat_id;

    INSERT INTO neuroai.courses (
        category_id, slug, title, summary, description, format,
        duration_text, price_cents, currency, thumbnail_asset_id,
        status, published_at, created_by
    )
    VALUES (
        v_cat_id, 'applied-ai-foundations', 'Applied AI Foundations',
        'Hands-on foundations.', '<p>Complete curriculum.</p>', 'recorded',
        '6 weeks', 29900, 'USD', v_pub_asset_id,
        'published', now(), v_admin_id
    )
    RETURNING id INTO v_course_a_id;

    INSERT INTO neuroai.courses (
        category_id, slug, title, summary, description, format,
        duration_text, price_cents, currency, status,
        live_schedule, live_join_url, published_at, created_by
    )
    VALUES (
        v_cat_id, 'prompt-engineering-hybrid', 'Prompt Engineering Hybrid',
        'Live + recorded cohort.', '<p>Cohort syllabus.</p>', 'hybrid',
        '4 weeks', 39900, 'USD', 'published',
        'Saturdays 10:00 UTC', 'https://meet.neuroai.example/cohort-1', now(), v_admin_id
    )
    RETURNING id INTO v_course_b_id;

    INSERT INTO neuroai.course_modules (course_id, title, position, is_published)
    VALUES (v_course_a_id, 'Module 1: Fundamentals', 1, true)
    RETURNING id INTO v_mod_a_id;

    INSERT INTO neuroai.course_modules (course_id, title, position, is_published)
    VALUES (v_course_b_id, 'Module 1: Live Kickoff', 1, true)
    RETURNING id INTO v_mod_b_id;

    INSERT INTO neuroai.lessons (course_id, module_id, title, lesson_type, position, video_provider_id, video_status, duration_seconds, is_published)
    VALUES (v_course_a_id, v_mod_a_id, 'Welcome', 'video', 1, 'bunny_vid_001', 'ready', 420, true)
    RETURNING id INTO v_lesson_a1_id;

    INSERT INTO neuroai.lessons (course_id, module_id, title, lesson_type, position, body, is_published)
    VALUES (v_course_a_id, v_mod_a_id, 'Reading List', 'text', 2, '<p>Papers</p>', true)
    RETURNING id INTO v_lesson_a2_id;

    INSERT INTO neuroai.lessons (course_id, module_id, title, lesson_type, position, body, is_published)
    VALUES (v_course_b_id, v_mod_b_id, 'Cohort Prep', 'text', 1, '<p>Setup</p>', true)
    RETURNING id INTO v_lesson_b1_id;

    INSERT INTO neuroai.learning_materials (lesson_id, asset_id, title, position)
    VALUES (v_lesson_a1_id, v_priv_asset_id, 'Week 1 Slides', 1);

    INSERT INTO neuroai.payments (
        user_id, course_id, status, amount_cents, currency, course_title,
        stripe_checkout_session_id, stripe_payment_intent_id, paid_at
    )
    VALUES (
        v_student_a_id, v_course_a_id, 'paid', 29900, 'USD', 'Applied AI Foundations',
        'cs_test_verify_001', 'pi_test_verify_001', now()
    )
    RETURNING id INTO v_payment_a_id;

    INSERT INTO neuroai.stripe_webhook_events (stripe_event_id, event_type, object_id, status, processed_at)
    VALUES ('evt_verify_001', 'checkout.session.completed', 'cs_test_verify_001', 'processed', now());

    INSERT INTO neuroai.enrollments (user_id, course_id, source, payment_id, status)
    VALUES (v_student_a_id, v_course_a_id, 'purchase', v_payment_a_id, 'active')
    RETURNING id INTO v_enroll_a_id;

    INSERT INTO neuroai.lesson_progress (
        enrollment_id, lesson_id, course_id,
        last_position_seconds, watched_seconds, watched_percent,
        completed_at, completion_source
    )
    VALUES (v_enroll_a_id, v_lesson_a1_id, v_course_a_id, 400, 400, 95, now(), 'auto');

    INSERT INTO neuroai.notifications (user_id, channel, template, recipient, payload, status, dedupe_key, sent_at)
    VALUES (v_student_a_id, 'email', 'enrollment_confirmed', 'ayesha@student.example', '{"courseTitle":"Applied AI Foundations"}'::jsonb, 'sent', 'verify:enroll:1', now());

    INSERT INTO neuroai.audit_logs (actor_user_id, action, entity_type, entity_id, metadata)
    VALUES (v_admin_id, 'course.publish', 'course', v_course_a_id::text, '{"slug":"applied-ai-foundations"}'::jsonb)
    RETURNING id INTO v_audit_id;

    RAISE NOTICE 'PASS [1]: Valid rows inserted cleanly across all 26 tables.';

    -- =========================================================================
    -- NEGATIVE & BEHAVIORAL RULE CHECKS (24 Assertions)
    -- =========================================================================

    -- Rule 1: Case-insensitive duplicate email rejected (23505)
    BEGIN
        INSERT INTO neuroai.users (email, first_name, last_name) VALUES ('AYESHA@STUDENT.EXAMPLE', 'Duplicate', '');
        RAISE EXCEPTION 'FAIL [R1]: Case-insensitive duplicate email should fail';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    -- Rule 2: Active user without email_verified_at or phone_verified_at rejected (23514)
    BEGIN
        INSERT INTO neuroai.users (email, first_name, last_name, status) VALUES ('unverified@student.example', 'No', 'Proof', 'active');
        RAISE EXCEPTION 'FAIL [R2]: Active user without verification should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 3: Duplicate verified phone rejected (23505)
    BEGIN
        INSERT INTO neuroai.users (email, first_name, last_name, phone_e164, status, phone_verified_at)
        VALUES ('dupphone@student.example', 'Dup', 'Phone', '+14155550101', 'active', now());
        RAISE EXCEPTION 'FAIL [R3]: Duplicate verified phone should fail';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    -- Rule 4: status='deleted' without deleted_at rejected (23514)
    BEGIN
        INSERT INTO neuroai.users (email, first_name, last_name, status) VALUES ('ghost@student.example', 'Ghost', '', 'deleted');
        RAISE EXCEPTION 'FAIL [R4]: Deleted status without deleted_at should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 5: Second open OTP challenge for same (destination, purpose) rejected (23505)
    BEGIN
        INSERT INTO neuroai.otp_challenges (user_id, channel, destination, purpose, code_salt, code_hash, expires_at)
        VALUES (v_student_a_id, 'email', 'AYESHA@student.example', 'sign_in', '\x01'::bytea, '\x02'::bytea, now() + interval '10 minutes');
        RAISE EXCEPTION 'FAIL [R5]: Second open OTP challenge for same destination/purpose should fail';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    -- Rule 6: OTP challenge with both consumed_at and invalidated_at rejected (23514)
    BEGIN
        INSERT INTO neuroai.otp_challenges (channel, destination, purpose, code_salt, code_hash, expires_at, consumed_at, invalidated_at)
        VALUES ('email', 'both@student.example', 'sign_in', '\x01'::bytea, '\x02'::bytea, now() + interval '10 minutes', now(), now());
        RAISE EXCEPTION 'FAIL [R6]: Both consumed_at and invalidated_at should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 7: OTP attempt_count > 5 rejected (23514)
    BEGIN
        INSERT INTO neuroai.otp_challenges (channel, destination, purpose, code_salt, code_hash, attempt_count, expires_at)
        VALUES ('email', 'attempts@student.example', 'sign_in', '\x01'::bytea, '\x02'::bytea, 6, now() + interval '10 minutes');
        RAISE EXCEPTION 'FAIL [R7]: OTP attempt_count=6 should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 8: Session idle_expires_at > absolute_expires_at rejected (23514)
    BEGIN
        INSERT INTO neuroai.sessions (user_id, token_hash, idle_expires_at, absolute_expires_at)
        VALUES (v_student_a_id, '\xbbbb0001'::bytea, now() + interval '40 days', now() + interval '30 days');
        RAISE EXCEPTION 'FAIL [R8]: idle_expires_at > absolute_expires_at should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 9: Session revoked_at without revoke_reason rejected (23514)
    BEGIN
        INSERT INTO neuroai.sessions (user_id, token_hash, idle_expires_at, absolute_expires_at, revoked_at)
        VALUES (v_student_a_id, '\xbbbb0002'::bytea, now() + interval '1 day', now() + interval '7 days', now());
        RAISE EXCEPTION 'FAIL [R9]: revoked_at without revoke_reason should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 10: Page published_content without published_at rejected (23514)
    BEGIN
        INSERT INTO neuroai.pages (slug, title, published_content)
        VALUES ('bad-page', 'Bad Page', '{"sections":[]}'::jsonb);
        RAISE EXCEPTION 'FAIL [R10]: published_content without published_at should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 11: Contact inquiry status='closed' without closed_at rejected (23514)
    BEGIN
        INSERT INTO neuroai.contact_inquiries (full_name, email, message, status)
        VALUES ('Lead', 'lead2@acme.example', 'Hello', 'closed');
        RAISE EXCEPTION 'FAIL [R11]: closed inquiry without closed_at should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 12: Publishing incomplete course rejected (23514)
    BEGIN
        INSERT INTO neuroai.courses (slug, title, status, published_at, created_by)
        VALUES ('incomplete-course', 'Incomplete', 'published', now(), v_admin_id);
        RAISE EXCEPTION 'FAIL [R12]: Publishing course without category/description/price should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 13: Publishing live/hybrid course without schedule & https join URL rejected (23514)
    BEGIN
        INSERT INTO neuroai.courses (category_id, slug, title, description, format, price_cents, status, published_at, created_by)
        VALUES (v_cat_id, 'bad-live', 'Bad Live', 'Desc', 'live', 9900, 'published', now(), v_admin_id);
        RAISE EXCEPTION 'FAIL [R13]: Publishing live course without schedule/join URL should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 14: Publishing video lesson before video_status='ready' rejected (23514)
    BEGIN
        INSERT INTO neuroai.lessons (course_id, title, lesson_type, position, video_status, is_published)
        VALUES (v_course_a_id, 'Unready Video', 'video', 99, 'processing', true);
        RAISE EXCEPTION 'FAIL [R14]: Publishing unready video lesson should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 15: Cross-course lesson->module composite FK rejected (23503)
    BEGIN
        INSERT INTO neuroai.lessons (course_id, module_id, title, lesson_type, position)
        VALUES (v_course_a_id, v_mod_b_id, 'Wrong Module Course', 'text', 98);
        RAISE EXCEPTION 'FAIL [R15]: Assigning module from Course B to lesson in Course A should fail';
    EXCEPTION WHEN foreign_key_violation THEN
        NULL;
    END;

    -- Rule 16: Deferrable exclusion allows swapping positions 1 <-> 2 atomically, then rejects duplicate at immediate check (23P01)
    UPDATE neuroai.lessons SET position = 2 WHERE id = v_lesson_a1_id;
    UPDATE neuroai.lessons SET position = 1 WHERE id = v_lesson_a2_id;
    SET CONSTRAINTS neuroai.lessons_course_position_excl IMMEDIATE;

    BEGIN
        INSERT INTO neuroai.lessons (course_id, title, lesson_type, position)
        VALUES (v_course_a_id, 'Duplicate Pos', 'text', 1);
        RAISE EXCEPTION 'FAIL [R16]: Duplicate live lesson position should fail';
    EXCEPTION WHEN exclusion_violation THEN
        NULL;
    END;
    SET CONSTRAINTS neuroai.lessons_course_position_excl DEFERRED;

    -- Rule 17: Deleting a course_module sets ONLY lessons.module_id = NULL and keeps lessons.course_id intact
    DELETE FROM neuroai.course_modules WHERE id = v_mod_a_id;
    SELECT module_id, course_id INTO v_check_mod, v_check_course
    FROM neuroai.lessons WHERE id = v_lesson_a1_id;
    IF v_check_mod IS NOT NULL OR v_check_course <> v_course_a_id THEN
        RAISE EXCEPTION 'FAIL [R17]: Expected module_id=NULL and course_id preserved after module delete';
    END IF;

    -- Rule 18: Two simultaneous pending payments for same (user, course) rejected (23505)
    INSERT INTO neuroai.payments (user_id, course_id, status, amount_cents, course_title)
    VALUES (v_student_b_id, v_course_a_id, 'pending', 29900, 'Applied AI Foundations');
    BEGIN
        INSERT INTO neuroai.payments (user_id, course_id, status, amount_cents, course_title)
        VALUES (v_student_b_id, v_course_a_id, 'pending', 29900, 'Applied AI Foundations');
        RAISE EXCEPTION 'FAIL [R18]: Second pending payment for same user & course should fail';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    -- Rule 19: Payment paid without stripe_payment_intent_id/paid_at or mismatched refund rejected (23514)
    BEGIN
        INSERT INTO neuroai.payments (user_id, course_id, status, amount_cents, course_title)
        VALUES (v_student_b_id, v_course_b_id, 'paid', 39900, 'Prompt Engineering Hybrid');
        RAISE EXCEPTION 'FAIL [R19a]: Paid payment without paid_at/intent should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    BEGIN
        UPDATE neuroai.payments
        SET status = 'refunded', amount_refunded_cents = 1000, refunded_at = now()
        WHERE id = v_payment_a_id;
        RAISE EXCEPTION 'FAIL [R19b]: Full refund with partial amount_refunded_cents should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 20: Duplicate stripe_event_id rejected (23505)
    BEGIN
        INSERT INTO neuroai.stripe_webhook_events (stripe_event_id, event_type)
        VALUES ('evt_verify_001', 'checkout.session.completed');
        RAISE EXCEPTION 'FAIL [R20]: Duplicate stripe_event_id should fail';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    -- Rule 21a: Enrollment using another student's unused payment rejected by composite FK (23503)
    INSERT INTO neuroai.payments (
        user_id, course_id, status, amount_cents, currency, course_title,
        stripe_checkout_session_id, stripe_payment_intent_id, paid_at
    )
    VALUES (
        v_student_a_id, v_course_b_id, 'paid', 39900, 'USD', 'Prompt Engineering Hybrid',
        'cs_test_verify_002', 'pi_test_verify_002', now()
    )
    RETURNING id INTO v_payment_a2_id;

    BEGIN
        INSERT INTO neuroai.enrollments (user_id, course_id, source, payment_id)
        VALUES (v_student_b_id, v_course_b_id, 'purchase', v_payment_a2_id);
        RAISE EXCEPTION 'FAIL [R21a]: Enrollment bound to another user payment should fail composite FK';
    EXCEPTION WHEN foreign_key_violation THEN
        NULL;
    END;

    -- Rule 21b: Reusing an already-consumed payment_id on a second enrollment rejected (23505)
    BEGIN
        INSERT INTO neuroai.enrollments (user_id, course_id, source, payment_id)
        VALUES (v_student_b_id, v_course_a_id, 'purchase', v_payment_a_id);
        RAISE EXCEPTION 'FAIL [R21b]: Reusing payment_id across two enrollments should fail';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    -- Rule 22: lesson_progress for lesson from Course B on Course A enrollment rejected by composite FK (23503)
    BEGIN
        INSERT INTO neuroai.lesson_progress (enrollment_id, lesson_id, course_id, watched_percent)
        VALUES (v_enroll_a_id, v_lesson_b1_id, v_course_a_id, 50);
        RAISE EXCEPTION 'FAIL [R22]: Cross-course lesson_progress should fail';
    EXCEPTION WHEN foreign_key_violation THEN
        NULL;
    END;

    -- Rule 23: notifications.payload containing plaintext "code" key rejected (23514)
    BEGIN
        INSERT INTO neuroai.notifications (channel, template, recipient, payload)
        VALUES ('email', 'otp', 'ayesha@student.example', '{"code":"123456"}'::jsonb);
        RAISE EXCEPTION 'FAIL [R23]: Notification payload with "code" key should fail';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;

    -- Rule 24: ON DELETE RESTRICT blocks hard-deleting user with payments / course with enrollments (23001)
    BEGIN
        DELETE FROM neuroai.users WHERE id = v_student_a_id;
        RAISE EXCEPTION 'FAIL [R24a]: Hard-deleting user with payments/enrollments should fail';
    EXCEPTION WHEN restrict_violation THEN
        NULL;
    END;

    BEGIN
        DELETE FROM neuroai.courses WHERE id = v_course_a_id;
        RAISE EXCEPTION 'FAIL [R24b]: Hard-deleting course with enrollments/lessons should fail';
    EXCEPTION WHEN restrict_violation THEN
        NULL;
    END;

    -- Verify set_updated_at() trigger overrides backdated updated_at with now()
    SELECT updated_at INTO v_before_upd FROM neuroai.faqs WHERE question = 'What is NeuroAI?';
    UPDATE neuroai.faqs SET updated_at = v_before_upd - interval '1 hour' WHERE question = 'What is NeuroAI?';
    SELECT updated_at INTO v_after_upd FROM neuroai.faqs WHERE question = 'What is NeuroAI?';
    IF v_after_upd <> v_before_upd THEN
        RAISE EXCEPTION 'FAIL [Trigger]: set_updated_at() did not restore updated_at to transaction now()';
    END IF;

    -- Verify neuro_app least-privilege grants (append-only audit_logs & no DDL)
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'neuro_app') THEN
        IF pg_has_role(current_user, 'neuro_app', 'MEMBER') THEN
            EXECUTE 'SET LOCAL ROLE neuro_app';

            -- DDL must fail with insufficient_privilege (42501)
            BEGIN
                EXECUTE 'CREATE TABLE neuroai._unauthorized_ddl_test (id int)';
                RAISE EXCEPTION 'FAIL [Grants]: neuro_app must NOT be able to CREATE TABLE in neuroai';
            EXCEPTION WHEN insufficient_privilege THEN
                NULL;
            END;

            -- INSERT & SELECT on audit_logs must succeed
            INSERT INTO neuroai.audit_logs (actor_user_id, action, entity_type, entity_id)
            VALUES (v_admin_id, 'verify.append_only', 'audit_log', v_audit_id::text);

            PERFORM 1 FROM neuroai.audit_logs WHERE id = v_audit_id;

            -- UPDATE on audit_logs must fail with insufficient_privilege (42501)
            BEGIN
                UPDATE neuroai.audit_logs SET action = 'tampered' WHERE id = v_audit_id;
                RAISE EXCEPTION 'FAIL [Grants]: neuro_app must NOT be able to UPDATE audit_logs';
            EXCEPTION WHEN insufficient_privilege THEN
                NULL;
            END;

            -- DELETE on audit_logs must fail with insufficient_privilege (42501)
            BEGIN
                DELETE FROM neuroai.audit_logs WHERE id = v_audit_id;
                RAISE EXCEPTION 'FAIL [Grants]: neuro_app must NOT be able to DELETE audit_logs';
            EXCEPTION WHEN insufficient_privilege THEN
                NULL;
            END;

            -- purge_audit_logs() must be callable via SECURITY DEFINER
            PERFORM neuroai.purge_audit_logs(interval '12 months');

            EXECUTE 'RESET ROLE';
            RAISE NOTICE 'PASS [Grants]: neuro_app no-DDL, append-only audit_logs & purge_audit_logs() verified.';
        ELSE
            RAISE NOTICE 'INFO [Grants]: Skipping live SET ROLE neuro_app test (run as superuser or test directly as neuro_app).';
        END IF;
    END IF;

    RAISE NOTICE 'PASS [2]: All 24 database rule checks, triggers, composite FKs, and exclusion constraints passed!';
END
$$;

ROLLBACK;
