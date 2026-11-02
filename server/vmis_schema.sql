--
-- PostgreSQL database dump
--

\restrict e6M3F0r8hlO1yxIeAQRCYo2kOkYYHSEGfgryngBeB2uYYN95j77a9o4Pbivvb2K

-- Dumped from database version 18.6
-- Dumped by pg_dump version 18.6

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: gender_code; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.gender_code AS ENUM (
    'MALE',
    'FEMALE',
    'OTHER',
    'PREFER_NOT_TO_SAY'
);


--
-- Name: marital_status_code; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.marital_status_code AS ENUM (
    'SINGLE',
    'MARRIED',
    'DIVORCED',
    'WIDOWED',
    'SEPARATED',
    'PREFER_NOT_TO_SAY'
);


--
-- Name: user_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.user_status AS ENUM (
    'PENDING',
    'ACTIVE',
    'SUSPENDED',
    'DEACTIVATED'
);


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: account_action_tokens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.account_action_tokens (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    token_hash character varying(64) NOT NULL,
    purpose character varying(20) NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    used_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_account_action_tokens_purpose CHECK (((purpose)::text = ANY ((ARRAY['INVITATION'::character varying, 'RECOVERY'::character varying])::text[])))
);


--
-- Name: administrative_area_coordinator_assignments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.administrative_area_coordinator_assignments (
    user_id uuid,
    administrative_area_id uuid CONSTRAINT administrative_area_coordinator_administrative_area_id_not_null NOT NULL,
    started_at timestamp with time zone NOT NULL,
    ended_at timestamp with time zone,
    is_primary boolean DEFAULT true NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    assigned_by_user_id uuid,
    source_application_id uuid,
    source character varying(20) DEFAULT 'APPLICATION'::character varying NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_area_assignment_dates CHECK (((ended_at IS NULL) OR (ended_at >= started_at))),
    CONSTRAINT ck_area_assignment_source CHECK (((source)::text = ANY ((ARRAY['APPLICATION'::character varying, 'ADMIN_MANUAL'::character varying])::text[])))
);


--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: announcement_attachments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.announcement_attachments (
    id uuid NOT NULL,
    announcement_id uuid NOT NULL,
    file_id uuid NOT NULL,
    file_name character varying(500) NOT NULL,
    file_size bigint NOT NULL,
    mime_type character varying(150) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_announcement_attachments_size CHECK ((file_size > 0))
);


--
-- Name: announcement_locations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.announcement_locations (
    announcement_id uuid NOT NULL,
    location_id uuid NOT NULL
);


--
-- Name: announcement_organizations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.announcement_organizations (
    announcement_id uuid NOT NULL,
    organization_id uuid NOT NULL
);


--
-- Name: announcement_roles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.announcement_roles (
    announcement_id uuid NOT NULL,
    role_id uuid NOT NULL
);


--
-- Name: announcements; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.announcements (
    id uuid NOT NULL,
    title character varying(200) DEFAULT ''::character varying NOT NULL,
    content text DEFAULT ''::text NOT NULL,
    status character varying(20) DEFAULT 'DRAFT'::character varying NOT NULL,
    publish_method character varying(20),
    target_all boolean DEFAULT true NOT NULL,
    scheduled_at timestamp with time zone,
    published_at timestamp with time zone,
    archived_at timestamp with time zone,
    created_by_user_id uuid,
    updated_by_user_id uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_announcements_publish_method CHECK (((publish_method IS NULL) OR ((publish_method)::text = ANY ((ARRAY['NOW'::character varying, 'SCHEDULED'::character varying])::text[])))),
    CONSTRAINT ck_announcements_status CHECK (((status)::text = ANY ((ARRAY['DRAFT'::character varying, 'SCHEDULED'::character varying, 'PUBLISHED'::character varying, 'ARCHIVED'::character varying])::text[]))),
    CONSTRAINT ck_announcements_status_dates CHECK (((((status)::text <> 'SCHEDULED'::text) OR (scheduled_at IS NOT NULL)) AND (((status)::text <> 'PUBLISHED'::text) OR (published_at IS NOT NULL)) AND (((status)::text <> 'ARCHIVED'::text) OR (archived_at IS NOT NULL)))),
    CONSTRAINT ck_announcements_title CHECK ((length((title)::text) <= 200))
);


--
-- Name: audit_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.audit_logs (
    id uuid CONSTRAINT audit_logs_id_not_null1 NOT NULL,
    actor_user_id uuid,
    action character varying(100) CONSTRAINT audit_logs_action_not_null1 NOT NULL,
    entity_type character varying(100) NOT NULL,
    entity_id uuid NOT NULL,
    changes jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: auth_sessions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.auth_sessions (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    token_hash character varying(64) NOT NULL,
    ip_address inet,
    user_agent character varying(255),
    expires_at timestamp with time zone NOT NULL,
    revoked_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: coordinator_application_actions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.coordinator_application_actions (
    id uuid NOT NULL,
    application_id uuid NOT NULL,
    actor_user_id uuid,
    action character varying(30) NOT NULL,
    comment character varying(2000),
    snapshot jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: coordinator_applications; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.coordinator_applications (
    applicant_user_id uuid,
    application_type character varying(30) NOT NULL,
    organization_id uuid,
    administrative_area_id uuid,
    organization_registration_request_id uuid,
    designation character varying(255),
    reason text NOT NULL,
    experience text,
    supporting_file_id uuid,
    status character varying(30) DEFAULT 'PENDING'::character varying NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    submitted_at timestamp with time zone DEFAULT now() NOT NULL,
    reviewed_by_user_id uuid,
    reviewed_at timestamp with time zone,
    review_comment character varying(2000),
    psea_certificate_file_id uuid,
    CONSTRAINT ck_coordinator_application_target CHECK (((((application_type)::text = 'ORGANIZATION'::text) AND (administrative_area_id IS NULL) AND ((organization_id IS NOT NULL) OR (organization_registration_request_id IS NOT NULL))) OR (((application_type)::text = 'ADMINISTRATIVE_AREA'::text) AND (administrative_area_id IS NOT NULL) AND (organization_id IS NULL) AND (organization_registration_request_id IS NULL)))),
    CONSTRAINT ck_coordinator_applications_status CHECK (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'REVISION_REQUIRED'::character varying, 'REJECTED'::character varying, 'CANCELLED'::character varying])::text[])))
);


--
-- Name: countries; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.countries (
    id uuid CONSTRAINT countries_id_not_null1 NOT NULL,
    iso2 character varying(2) NOT NULL,
    iso3 character varying(3) NOT NULL,
    numeric_code character varying(3),
    name character varying(255) CONSTRAINT countries_name_not_null1 NOT NULL,
    official_name character varying(255),
    is_active boolean DEFAULT true CONSTRAINT countries_is_active_not_null1 NOT NULL,
    structured_locations_enabled boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT now() CONSTRAINT countries_created_at_not_null1 NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_countries_iso2 CHECK (((iso2)::text ~ '^[A-Z]{2}$'::text)),
    CONSTRAINT ck_countries_iso3 CHECK (((iso3)::text ~ '^[A-Z]{3}$'::text)),
    CONSTRAINT ck_countries_name CHECK ((length(btrim((name)::text)) > 0)),
    CONSTRAINT ck_countries_numeric CHECK (((numeric_code IS NULL) OR ((numeric_code)::text ~ '^[0-9]{3}$'::text)))
);


--
-- Name: email_jobs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.email_jobs (
    idempotency_key character varying(200) NOT NULL,
    recipient_email character varying(255) NOT NULL,
    recipient_user_id uuid,
    workflow_event_id uuid,
    template_name character varying(50) NOT NULL,
    context jsonb NOT NULL,
    status character varying(20) DEFAULT 'PENDING'::character varying NOT NULL,
    attempts integer DEFAULT 0 NOT NULL,
    available_at timestamp with time zone DEFAULT now() NOT NULL,
    lease_owner uuid,
    lease_expires_at timestamp with time zone,
    sent_at timestamp with time zone,
    last_error_code character varying(50),
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    priority integer DEFAULT 1 NOT NULL,
    broker_token uuid,
    broker_lease_until timestamp with time zone,
    CONSTRAINT ck_email_job_attempts CHECK ((attempts >= 0)),
    CONSTRAINT ck_email_job_lease CHECK ((((status)::text = 'PROCESSING'::text) = ((lease_owner IS NOT NULL) AND (lease_expires_at IS NOT NULL)))),
    CONSTRAINT ck_email_job_sent CHECK ((((status)::text = 'SENT'::text) = (sent_at IS NOT NULL))),
    CONSTRAINT ck_email_job_status CHECK (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'PROCESSING'::character varying, 'SENT'::character varying, 'FAILED'::character varying, 'CANCELLED'::character varying])::text[])))
);


--
-- Name: email_send_reservations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.email_send_reservations (
    id uuid NOT NULL,
    sender_scope character varying(64) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: email_verifications; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.email_verifications (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    email character varying(255) NOT NULL,
    token_hash character varying(64) NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    consumed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    failed_attempts integer DEFAULT 0 NOT NULL,
    CONSTRAINT ck_email_verification_attempts CHECK (((failed_attempts >= 0) AND (failed_attempts <= 5))),
    CONSTRAINT ck_email_verification_expiry CHECK ((expires_at > created_at))
);


--
-- Name: event_approval_actions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_approval_actions (
    id uuid NOT NULL,
    approval_request_id uuid NOT NULL,
    actor_user_id uuid NOT NULL,
    action character varying(20) NOT NULL,
    comment character varying(2000),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_event_approval_action CHECK (((action)::text = ANY ((ARRAY['APPROVED'::character varying, 'REJECTED'::character varying])::text[])))
);


--
-- Name: event_approval_requests; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_approval_requests (
    id uuid NOT NULL,
    event_id uuid NOT NULL,
    submitted_by_user_id uuid NOT NULL,
    reviewed_by_user_id uuid,
    status character varying(20) DEFAULT 'PENDING'::character varying NOT NULL,
    comment character varying(2000),
    submitted_at timestamp with time zone DEFAULT now() NOT NULL,
    resolved_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_event_approval_request_status CHECK (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying])::text[])))
);


--
-- Name: event_dzongkhags; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_dzongkhags (
    event_id uuid NOT NULL,
    dzongkhag_id uuid NOT NULL
);


--
-- Name: event_feedback; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_feedback (
    id uuid NOT NULL,
    event_id uuid NOT NULL,
    volunteer_user_id uuid NOT NULL,
    content character varying(2000) NOT NULL,
    submitted_at timestamp with time zone DEFAULT now() NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_event_feedback_content CHECK (((length(btrim((content)::text)) >= 1) AND (length(btrim((content)::text)) <= 2000)))
);


--
-- Name: event_files; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_files (
    event_id uuid NOT NULL,
    file_id uuid NOT NULL,
    uploaded_by_user_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: event_focus_areas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_focus_areas (
    event_id uuid NOT NULL,
    focus_area_id uuid NOT NULL
);


--
-- Name: event_gnh_pillars; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_gnh_pillars (
    event_id uuid NOT NULL,
    gnh_pillar_id uuid NOT NULL
);


--
-- Name: event_organizations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_organizations (
    event_id uuid NOT NULL,
    organization_id uuid NOT NULL
);


--
-- Name: event_registrations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_registrations (
    id uuid NOT NULL,
    event_id uuid NOT NULL,
    volunteer_user_id uuid NOT NULL,
    status character varying(20) DEFAULT 'REGISTERED'::character varying NOT NULL,
    attendance_status character varying(20) DEFAULT 'NOT_MARKED'::character varying NOT NULL,
    registered_at timestamp with time zone DEFAULT now() NOT NULL,
    cancelled_at timestamp with time zone,
    check_in_at timestamp with time zone,
    check_out_at timestamp with time zone,
    attendance_updated_by_user_id uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    cancellation_reason character varying(2000),
    attendance_review_required boolean DEFAULT false NOT NULL,
    CONSTRAINT ck_event_registrations_attendance_status CHECK (((attendance_status)::text = ANY ((ARRAY['NOT_MARKED'::character varying, 'PRESENT'::character varying, 'ABSENT'::character varying])::text[]))),
    CONSTRAINT ck_event_registrations_cancellation_reason_length CHECK (((cancellation_reason IS NULL) OR ((length(btrim((cancellation_reason)::text)) >= 3) AND (length(btrim((cancellation_reason)::text)) <= 2000)))),
    CONSTRAINT ck_event_registrations_checkout_requires_checkin CHECK (((check_out_at IS NULL) OR (check_in_at IS NOT NULL))),
    CONSTRAINT ck_event_registrations_status CHECK (((status)::text = ANY ((ARRAY['REGISTERED'::character varying, 'CANCELLED'::character varying])::text[])))
);


--
-- Name: event_report_files; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_report_files (
    report_id uuid NOT NULL,
    file_id uuid NOT NULL,
    uploaded_by_user_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: event_reports; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_reports (
    id uuid NOT NULL,
    event_id uuid NOT NULL,
    submitted_by_user_id uuid NOT NULL,
    event_summary text NOT NULL,
    results_challenges text NOT NULL,
    submitted_at timestamp with time zone DEFAULT now() NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    partners_stakeholders text DEFAULT ''::text NOT NULL,
    CONSTRAINT ck_event_reports_results CHECK (((length(btrim(results_challenges)) >= 1) AND (length(btrim(results_challenges)) <= 500000))),
    CONSTRAINT ck_event_reports_summary CHECK (((length(btrim(event_summary)) >= 1) AND (length(btrim(event_summary)) <= 500000)))
);


--
-- Name: event_required_skills; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_required_skills (
    event_id uuid NOT NULL,
    skill_id uuid NOT NULL,
    is_required boolean DEFAULT true NOT NULL
);


--
-- Name: event_saved_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_saved_events (
    id uuid NOT NULL,
    event_id uuid NOT NULL,
    volunteer_user_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: event_sdgs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_sdgs (
    event_id uuid NOT NULL,
    sdg_id uuid NOT NULL
);


--
-- Name: event_types; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_types (
    id uuid NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_event_types_description CHECK (((description IS NULL) OR (length(description) <= 10000))),
    CONSTRAINT ck_event_types_name CHECK ((length(btrim((name)::text)) > 0))
);


--
-- Name: events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.events (
    id uuid NOT NULL,
    title character varying(255) NOT NULL,
    description text,
    event_type_id uuid NOT NULL,
    created_by_user_id uuid NOT NULL,
    start_at timestamp with time zone,
    end_at timestamp with time zone,
    registration_closes_at timestamp with time zone,
    participation_format character varying(20) DEFAULT 'IN_PERSON'::character varying NOT NULL,
    venue_name text,
    address text,
    capacity integer,
    min_age integer,
    max_age integer,
    allowed_gender character varying(20) DEFAULT 'ALL'::character varying NOT NULL,
    allowance_provided boolean DEFAULT false NOT NULL,
    visibility_scope character varying(30) DEFAULT 'ALL_VOLUNTEERS'::character varying NOT NULL,
    status character varying(30) DEFAULT 'DRAFT'::character varying NOT NULL,
    approval_status character varying(20) DEFAULT 'NOT_SUBMITTED'::character varying NOT NULL,
    published_at timestamp with time zone,
    completed_at timestamp with time zone,
    cancelled_at timestamp with time zone,
    cancellation_reason text,
    archived_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    allowance_amount numeric(10,2),
    allowance_payment_basis character varying(20),
    banner_file_id uuid,
    certificate_release_enabled boolean DEFAULT true NOT NULL,
    timezone_name character varying(64) DEFAULT 'Asia/Thimphu'::character varying NOT NULL,
    CONSTRAINT ck_events_allowance_amount_positive CHECK (((allowance_amount IS NULL) OR (allowance_amount > (0)::numeric))),
    CONSTRAINT ck_events_allowance_disabled_details CHECK ((allowance_provided OR ((allowance_amount IS NULL) AND (allowance_payment_basis IS NULL)))),
    CONSTRAINT ck_events_allowance_payment_basis CHECK (((allowance_payment_basis IS NULL) OR ((allowance_payment_basis)::text = ANY ((ARRAY['FIXED_AMOUNT'::character varying, 'PER_DAY'::character varying, 'PER_HOUR'::character varying])::text[])))),
    CONSTRAINT ck_events_allowed_gender CHECK (((allowed_gender)::text = ANY ((ARRAY['ALL'::character varying, 'FEMALE'::character varying, 'MALE'::character varying, 'OTHER'::character varying])::text[]))),
    CONSTRAINT ck_events_approval_status CHECK (((approval_status)::text = ANY ((ARRAY['NOT_SUBMITTED'::character varying, 'PENDING'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying])::text[]))),
    CONSTRAINT ck_events_capacity CHECK (((capacity IS NULL) OR ((capacity >= 1) AND (capacity <= 50000)))),
    CONSTRAINT ck_events_description CHECK (((description IS NULL) OR (length(description) <= 500000))),
    CONSTRAINT ck_events_format CHECK (((participation_format)::text = ANY ((ARRAY['IN_PERSON'::character varying, 'VIRTUAL'::character varying, 'HYBRID'::character varying])::text[]))),
    CONSTRAINT ck_events_max_age CHECK (((max_age IS NULL) OR ((max_age >= 0) AND (max_age <= 120)))),
    CONSTRAINT ck_events_min_age CHECK (((min_age IS NULL) OR ((min_age >= 0) AND (min_age <= 120)))),
    CONSTRAINT ck_events_status CHECK (((status)::text = ANY ((ARRAY['DRAFT'::character varying, 'PENDING_APPROVAL'::character varying, 'OPEN'::character varying, 'REJECTED'::character varying, 'COMPLETED'::character varying, 'CANCELLED'::character varying, 'ARCHIVED'::character varying])::text[]))),
    CONSTRAINT ck_events_time_order CHECK (((start_at IS NULL) OR (end_at IS NULL) OR (end_at > start_at))),
    CONSTRAINT ck_events_title CHECK (((length(btrim((title)::text)) >= 1) AND (length(btrim((title)::text)) <= 255))),
    CONSTRAINT ck_events_visibility CHECK (((visibility_scope)::text = ANY ((ARRAY['ALL_VOLUNTEERS'::character varying, 'RESTRICTED'::character varying])::text[])))
);


--
-- Name: file_upload_sessions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.file_upload_sessions (
    id uuid NOT NULL,
    file_id uuid NOT NULL,
    upload_type character varying(9) NOT NULL,
    status character varying(9) DEFAULT 'INITIATED'::character varying NOT NULL,
    upload_object_key character varying(1024) NOT NULL,
    multipart_upload_id character varying(1024),
    expected_size_bytes bigint NOT NULL,
    expected_mime_type character varying(150) NOT NULL,
    expected_checksum_sha256 character varying(64),
    part_size_bytes bigint,
    expected_parts integer,
    expires_at timestamp with time zone NOT NULL,
    last_presigned_expires_at timestamp with time zone,
    created_by_user_id uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    completed_at timestamp with time zone,
    aborted_at timestamp with time zone,
    staging_cleaned_at timestamp with time zone,
    CONSTRAINT ck_upload_sessions_aborted_timestamp CHECK ((((status)::text <> 'ABORTED'::text) OR (aborted_at IS NOT NULL))),
    CONSTRAINT ck_upload_sessions_checksum CHECK (((expected_checksum_sha256 IS NULL) OR ((expected_checksum_sha256)::text ~ '^[a-f0-9]{64}$'::text))),
    CONSTRAINT ck_upload_sessions_completed_timestamp CHECK ((((status)::text <> 'COMPLETED'::text) OR (completed_at IS NOT NULL))),
    CONSTRAINT ck_upload_sessions_expiry CHECK ((expires_at > created_at)),
    CONSTRAINT ck_upload_sessions_multipart_parts CHECK ((((upload_type)::text <> 'MULTIPART'::text) OR ((part_size_bytes IS NOT NULL) AND (expected_parts IS NOT NULL) AND (part_size_bytes >= 5242880) AND ((expected_parts >= 1) AND (expected_parts <= 10000))))),
    CONSTRAINT ck_upload_sessions_size CHECK ((expected_size_bytes > 0)),
    CONSTRAINT file_upload_status CHECK (((status)::text = ANY ((ARRAY['INITIATED'::character varying, 'UPLOADING'::character varying, 'COMPLETED'::character varying, 'ABORTED'::character varying, 'EXPIRED'::character varying, 'FAILED'::character varying])::text[]))),
    CONSTRAINT file_upload_type CHECK (((upload_type)::text = ANY ((ARRAY['SINGLE'::character varying, 'MULTIPART'::character varying])::text[])))
);


--
-- Name: files; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.files (
    id uuid NOT NULL,
    storage_provider character varying(50) DEFAULT 's3'::character varying NOT NULL,
    bucket character varying(255) NOT NULL,
    object_key character varying(1024) NOT NULL,
    original_filename character varying(500) NOT NULL,
    mime_type character varying(150) NOT NULL,
    detected_mime_type character varying(150),
    extension character varying(30),
    size_bytes bigint,
    checksum_sha256 character varying(64),
    etag character varying(255),
    version_id character varying(255),
    visibility character varying(8) DEFAULT 'PRIVATE'::character varying NOT NULL,
    status character varying(14) DEFAULT 'PENDING_UPLOAD'::character varying NOT NULL,
    scan_status character varying(14) DEFAULT 'NOT_CONFIGURED'::character varying NOT NULL,
    purpose character varying(100) NOT NULL,
    uploaded_by_user_id uuid,
    is_temporary boolean DEFAULT true NOT NULL,
    expires_at timestamp with time zone,
    verified_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    purged_at timestamp with time zone,
    metadata jsonb,
    CONSTRAINT ck_files_checksum CHECK (((checksum_sha256 IS NULL) OR ((checksum_sha256)::text ~ '^[a-f0-9]{64}$'::text))),
    CONSTRAINT ck_files_deleted_timestamp CHECK ((((status)::text <> 'DELETED'::text) OR (deleted_at IS NOT NULL))),
    CONSTRAINT ck_files_purged_deleted CHECK (((purged_at IS NULL) OR (((status)::text = 'DELETED'::text) AND (deleted_at IS NOT NULL)))),
    CONSTRAINT ck_files_ready_verified CHECK ((((status)::text <> 'READY'::text) OR ((verified_at IS NOT NULL) AND (size_bytes IS NOT NULL) AND (size_bytes > 0) AND (detected_mime_type IS NOT NULL) AND ((scan_status)::text = ANY ((ARRAY['NOT_CONFIGURED'::character varying, 'CLEAN'::character varying])::text[]))))),
    CONSTRAINT ck_files_size CHECK (((size_bytes IS NULL) OR (size_bytes >= 0))),
    CONSTRAINT ck_files_temporary_expiry CHECK (((NOT is_temporary) OR (expires_at IS NOT NULL))),
    CONSTRAINT file_scan_status CHECK (((scan_status)::text = ANY ((ARRAY['NOT_CONFIGURED'::character varying, 'PENDING'::character varying, 'CLEAN'::character varying, 'INFECTED'::character varying, 'ERROR'::character varying])::text[]))),
    CONSTRAINT file_status CHECK (((status)::text = ANY ((ARRAY['PENDING_UPLOAD'::character varying, 'UPLOADED'::character varying, 'VALIDATING'::character varying, 'READY'::character varying, 'REJECTED'::character varying, 'FAILED'::character varying, 'DELETED'::character varying])::text[]))),
    CONSTRAINT file_visibility CHECK (((visibility)::text = ANY ((ARRAY['PRIVATE'::character varying, 'INTERNAL'::character varying, 'PUBLIC'::character varying])::text[])))
);


--
-- Name: focus_areas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.focus_areas (
    id uuid CONSTRAINT focus_areas_id_not_null1 NOT NULL,
    code character varying(50) NOT NULL,
    name character varying(255) CONSTRAINT focus_areas_name_not_null1 NOT NULL,
    description text,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() CONSTRAINT focus_areas_created_at_not_null1 NOT NULL,
    updated_at timestamp with time zone DEFAULT now() CONSTRAINT focus_areas_updated_at_not_null1 NOT NULL,
    CONSTRAINT ck_focus_areas_code CHECK (((code)::text ~ '^[A-Z][A-Z0-9_]*$'::text)),
    CONSTRAINT ck_focus_areas_description CHECK (((description IS NULL) OR (length(description) <= 10000))),
    CONSTRAINT ck_focus_areas_name CHECK ((length(btrim((name)::text)) > 0))
);


--
-- Name: gnh_pillars; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gnh_pillars (
    id uuid CONSTRAINT gnh_pillars_id_not_null1 NOT NULL,
    code character varying(50) NOT NULL,
    name character varying(255) CONSTRAINT gnh_pillars_name_not_null1 NOT NULL,
    description text,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_gnh_pillars_code CHECK (((code)::text ~ '^[A-Z][A-Z0-9_]*$'::text)),
    CONSTRAINT ck_gnh_pillars_description CHECK (((description IS NULL) OR (length(description) <= 10000))),
    CONSTRAINT ck_gnh_pillars_name CHECK ((length(btrim((name)::text)) > 0))
);


--
-- Name: legacy_audit_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.legacy_audit_logs (
    id uuid CONSTRAINT audit_logs_id_not_null NOT NULL,
    actor_user_id uuid,
    action character varying(100) CONSTRAINT audit_logs_action_not_null NOT NULL,
    module character varying(100) CONSTRAINT audit_logs_module_not_null NOT NULL,
    target_type character varying(100),
    target_id character varying(255),
    status character varying(50) CONSTRAINT audit_logs_status_not_null NOT NULL,
    before_data jsonb,
    after_data jsonb,
    metadata jsonb,
    occurred_at timestamp with time zone DEFAULT now() CONSTRAINT audit_logs_occurred_at_not_null NOT NULL
);


--
-- Name: legacy_countries; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.legacy_countries (
    id uuid CONSTRAINT countries_id_not_null NOT NULL,
    name character varying(150) CONSTRAINT countries_name_not_null NOT NULL,
    is_active boolean DEFAULT true CONSTRAINT countries_is_active_not_null NOT NULL,
    created_at timestamp with time zone DEFAULT now() CONSTRAINT countries_created_at_not_null NOT NULL
);


--
-- Name: legacy_dzongkhags; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.legacy_dzongkhags (
    id uuid CONSTRAINT dzongkhags_id_not_null NOT NULL,
    name character varying(150) CONSTRAINT dzongkhags_name_not_null NOT NULL,
    is_active boolean DEFAULT true CONSTRAINT dzongkhags_is_active_not_null NOT NULL,
    created_at timestamp with time zone DEFAULT now() CONSTRAINT dzongkhags_created_at_not_null NOT NULL
);


--
-- Name: legacy_focus_areas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.legacy_focus_areas (
    id uuid CONSTRAINT focus_areas_id_not_null NOT NULL,
    name character varying(150) CONSTRAINT focus_areas_name_not_null NOT NULL,
    description text,
    created_at timestamp with time zone DEFAULT now() CONSTRAINT focus_areas_created_at_not_null NOT NULL,
    updated_at timestamp with time zone DEFAULT now() CONSTRAINT focus_areas_updated_at_not_null NOT NULL
);


--
-- Name: legacy_gewogs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.legacy_gewogs (
    id uuid CONSTRAINT gewogs_id_not_null NOT NULL,
    name character varying(150) CONSTRAINT gewogs_name_not_null NOT NULL,
    is_active boolean DEFAULT true CONSTRAINT gewogs_is_active_not_null NOT NULL,
    created_at timestamp with time zone DEFAULT now() CONSTRAINT gewogs_created_at_not_null NOT NULL,
    dzongkhag_id uuid CONSTRAINT gewogs_dzongkhag_id_not_null NOT NULL
);


--
-- Name: legacy_gnh_pillars; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.legacy_gnh_pillars (
    id uuid CONSTRAINT gnh_pillars_id_not_null NOT NULL,
    pillar_no integer CONSTRAINT gnh_pillars_pillar_no_not_null NOT NULL,
    name character varying(150) CONSTRAINT gnh_pillars_name_not_null NOT NULL,
    description text,
    created_at timestamp with time zone DEFAULT now() CONSTRAINT gnh_pillars_created_at_not_null NOT NULL,
    updated_at timestamp with time zone DEFAULT now() CONSTRAINT gnh_pillars_updated_at_not_null NOT NULL
);


--
-- Name: legacy_organizations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.legacy_organizations (
    id uuid CONSTRAINT organizations_id_not_null NOT NULL,
    name character varying(150) CONSTRAINT organizations_name_not_null NOT NULL,
    is_active boolean DEFAULT true CONSTRAINT organizations_is_active_not_null NOT NULL,
    created_at timestamp with time zone DEFAULT now() CONSTRAINT organizations_created_at_not_null NOT NULL
);


--
-- Name: legacy_villages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.legacy_villages (
    id uuid CONSTRAINT villages_id_not_null NOT NULL,
    name character varying(150) CONSTRAINT villages_name_not_null NOT NULL,
    is_active boolean DEFAULT true CONSTRAINT villages_is_active_not_null NOT NULL,
    created_at timestamp with time zone DEFAULT now() CONSTRAINT villages_created_at_not_null NOT NULL,
    gewog_id uuid CONSTRAINT villages_gewog_id_not_null NOT NULL
);


--
-- Name: location_type_parent_rules; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.location_type_parent_rules (
    parent_type_id uuid NOT NULL,
    child_type_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_location_rules_distinct CHECK ((parent_type_id <> child_type_id))
);


--
-- Name: location_types; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.location_types (
    id uuid NOT NULL,
    country_id uuid NOT NULL,
    code character varying(50) NOT NULL,
    name character varying(255) NOT NULL,
    category character varying(30) NOT NULL,
    level_order smallint NOT NULL,
    is_required boolean DEFAULT false NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    sort_order integer DEFAULT 0 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_location_types_category CHECK (((category)::text = ANY ((ARRAY['ADMINISTRATIVE'::character varying, 'ELECTORAL'::character varying, 'URBAN'::character varying, 'LOCALITY'::character varying, 'OTHER'::character varying])::text[]))),
    CONSTRAINT ck_location_types_code CHECK (((code)::text ~ '^[A-Z][A-Z0-9_]*$'::text)),
    CONSTRAINT ck_location_types_level CHECK ((level_order > 0)),
    CONSTRAINT ck_location_types_name CHECK ((length(btrim((name)::text)) > 0))
);


--
-- Name: locations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.locations (
    id uuid NOT NULL,
    country_id uuid NOT NULL,
    location_type_id uuid NOT NULL,
    parent_id uuid,
    name character varying(255) NOT NULL,
    local_name character varying(255),
    latitude numeric(9,6),
    longitude numeric(10,6),
    sort_order integer DEFAULT 0 NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_locations_latitude CHECK (((latitude >= ('-90'::integer)::numeric) AND (latitude <= (90)::numeric))),
    CONSTRAINT ck_locations_longitude CHECK (((longitude >= ('-180'::integer)::numeric) AND (longitude <= (180)::numeric))),
    CONSTRAINT ck_locations_name CHECK ((length(btrim((name)::text)) > 0)),
    CONSTRAINT ck_locations_not_self CHECK (((parent_id IS NULL) OR (parent_id <> id)))
);


--
-- Name: notification_messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notification_messages (
    idempotency_key character varying(200) NOT NULL,
    fingerprint character varying(64) NOT NULL,
    type character varying(100) NOT NULL,
    category character varying(30) NOT NULL,
    title character varying(200) NOT NULL,
    body text NOT NULL,
    action_path character varying(1000),
    email_subject character varying(200),
    email_body text,
    channels jsonb NOT NULL,
    expires_at timestamp with time zone,
    workflow_event_id uuid,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_notification_category CHECK (((category)::text = ANY ((ARRAY['SYSTEM'::character varying, 'WORKFLOW'::character varying, 'EVENT'::character varying, 'RECOGNITION'::character varying])::text[])))
);


--
-- Name: notification_preferences; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notification_preferences (
    user_id uuid NOT NULL,
    category character varying(30) NOT NULL,
    in_app boolean DEFAULT true NOT NULL,
    email boolean DEFAULT true NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_notification_preference_category CHECK (((category)::text = ANY ((ARRAY['WORKFLOW'::character varying, 'EVENT'::character varying, 'RECOGNITION'::character varying])::text[])))
);


--
-- Name: notification_receipts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notification_receipts (
    message_id uuid NOT NULL,
    user_id uuid NOT NULL,
    in_app boolean DEFAULT true NOT NULL,
    read_at timestamp with time zone,
    dismissed_at timestamp with time zone,
    signaled_at timestamp with time zone,
    email_job_id uuid,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: occupations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.occupations (
    id uuid NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_occupations_description CHECK (((description IS NULL) OR (length(description) <= 10000))),
    CONSTRAINT ck_occupations_name CHECK ((length(btrim((name)::text)) > 0))
);


--
-- Name: organization_coordinator_assignments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.organization_coordinator_assignments (
    user_id uuid,
    organization_id uuid NOT NULL,
    assignment_type character varying(100) DEFAULT 'CLUSTER_COORDINATOR'::character varying NOT NULL,
    started_at timestamp with time zone NOT NULL,
    ended_at timestamp with time zone,
    is_primary boolean DEFAULT true NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    assigned_by_user_id uuid,
    source_application_id uuid,
    source character varying(20) DEFAULT 'APPLICATION'::character varying NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_org_assignment_dates CHECK (((ended_at IS NULL) OR (ended_at >= started_at))),
    CONSTRAINT ck_org_assignment_source CHECK (((source)::text = ANY ((ARRAY['APPLICATION'::character varying, 'ADMIN_MANUAL'::character varying])::text[])))
);


--
-- Name: organization_memberships; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.organization_memberships (
    user_id uuid,
    organization_id uuid NOT NULL,
    membership_type character varying(50) DEFAULT 'AFFILIATION'::character varying NOT NULL,
    status character varying(20) DEFAULT 'PENDING'::character varying NOT NULL,
    is_primary boolean DEFAULT true NOT NULL,
    joined_at timestamp with time zone,
    left_at timestamp with time zone,
    approved_by_user_id uuid,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_org_memberships_status CHECK (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'ACTIVE'::character varying, 'INACTIVE'::character varying, 'LEFT'::character varying, 'REMOVED'::character varying])::text[])))
);


--
-- Name: organization_registration_request_actions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.organization_registration_request_actions (
    id uuid NOT NULL,
    request_id uuid NOT NULL,
    actor_user_id uuid,
    action character varying(30) NOT NULL,
    comment character varying(2000),
    snapshot jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: organization_registration_requests; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.organization_registration_requests (
    applicant_user_id uuid,
    organization_name character varying(255) NOT NULL,
    organization_type_id uuid CONSTRAINT organization_registration_request_organization_type_id_not_null NOT NULL,
    registration_number character varying(100),
    email character varying(255),
    phone character varying(30),
    location_id uuid,
    address_text text,
    supporting_file_id uuid,
    status character varying(30) DEFAULT 'PENDING'::character varying NOT NULL,
    approved_organization_id uuid,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    submitted_at timestamp with time zone DEFAULT now() NOT NULL,
    reviewed_by_user_id uuid,
    reviewed_at timestamp with time zone,
    review_comment character varying(2000),
    country_id uuid,
    CONSTRAINT ck_org_requests_approved_target CHECK ((((status)::text <> 'APPROVED'::text) OR (approved_organization_id IS NOT NULL))),
    CONSTRAINT ck_org_requests_status CHECK (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying, 'REVISION_REQUIRED'::character varying, 'CANCELLED'::character varying])::text[])))
);


--
-- Name: organization_types; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.organization_types (
    code character varying(50) NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    is_active boolean DEFAULT true NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_organization_types_code CHECK (((code)::text ~ '^[A-Z][A-Z0-9_]*$'::text)),
    CONSTRAINT ck_organization_types_description CHECK (((description IS NULL) OR (length(description) <= 10000)))
);


--
-- Name: organizations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.organizations (
    organization_type_id uuid NOT NULL,
    name character varying(255) CONSTRAINT organizations_name_not_null1 NOT NULL,
    registration_number character varying(100),
    email character varying(255),
    phone character varying(30),
    location_id uuid,
    address_text text,
    latitude numeric(9,6),
    longitude numeric(10,6),
    status character varying(20) DEFAULT 'ACTIVE'::character varying NOT NULL,
    created_by_user_id uuid,
    approved_by_user_id uuid,
    approved_at timestamp with time zone,
    archived_at timestamp with time zone,
    id uuid CONSTRAINT organizations_id_not_null1 NOT NULL,
    created_at timestamp with time zone DEFAULT now() CONSTRAINT organizations_created_at_not_null1 NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    country_id uuid,
    CONSTRAINT ck_organizations_latitude CHECK (((latitude >= ('-90'::integer)::numeric) AND (latitude <= (90)::numeric))),
    CONSTRAINT ck_organizations_longitude CHECK (((longitude >= ('-180'::integer)::numeric) AND (longitude <= (180)::numeric))),
    CONSTRAINT ck_organizations_name CHECK ((length(btrim((name)::text)) > 0)),
    CONSTRAINT ck_organizations_status CHECK (((status)::text = ANY ((ARRAY['ACTIVE'::character varying, 'SUSPENDED'::character varying, 'ARCHIVED'::character varying])::text[])))
);


--
-- Name: permissions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.permissions (
    id uuid NOT NULL,
    code character varying(150) NOT NULL,
    name character varying(150) NOT NULL,
    description text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    category character varying(100) NOT NULL,
    module character varying(100) DEFAULT 'system'::character varying NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: program_progress_report_files; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.program_progress_report_files (
    report_id uuid NOT NULL,
    file_id uuid NOT NULL,
    uploaded_by_user_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: program_progress_reports; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.program_progress_reports (
    organization_id uuid NOT NULL,
    template_id uuid NOT NULL,
    period_start date NOT NULL,
    period_end date NOT NULL,
    status character varying(20) DEFAULT 'DRAFT'::character varying NOT NULL,
    template_snapshot jsonb NOT NULL,
    responses jsonb NOT NULL,
    metrics_snapshot jsonb,
    created_by_user_id uuid NOT NULL,
    submitted_by_user_id uuid,
    submitted_at timestamp with time zone,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_program_report_period CHECK ((period_end >= period_start)),
    CONSTRAINT ck_program_report_status CHECK (((status)::text = ANY ((ARRAY['DRAFT'::character varying, 'SUBMITTED'::character varying])::text[]))),
    CONSTRAINT ck_program_report_submission_state CHECK (((((status)::text = 'DRAFT'::text) AND (submitted_at IS NULL) AND (submitted_by_user_id IS NULL)) OR (((status)::text = 'SUBMITTED'::text) AND (submitted_at IS NOT NULL) AND (submitted_by_user_id IS NOT NULL))))
);


--
-- Name: program_report_templates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.program_report_templates (
    name character varying(255) NOT NULL,
    scope_type character varying(20) NOT NULL,
    organization_id uuid,
    version integer NOT NULL,
    status character varying(20) DEFAULT 'DRAFT'::character varying NOT NULL,
    form_schema jsonb NOT NULL,
    docx_file_id uuid,
    created_by_user_id uuid NOT NULL,
    published_by_user_id uuid,
    published_at timestamp with time zone,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_program_report_templates_scope CHECK (((scope_type)::text = ANY ((ARRAY['NATIONAL'::character varying, 'ORGANIZATION'::character varying])::text[]))),
    CONSTRAINT ck_program_report_templates_scope_target CHECK (((((scope_type)::text = 'NATIONAL'::text) AND (organization_id IS NULL)) OR (((scope_type)::text = 'ORGANIZATION'::text) AND (organization_id IS NOT NULL)))),
    CONSTRAINT ck_program_report_templates_status CHECK (((status)::text = ANY ((ARRAY['DRAFT'::character varying, 'PUBLISHED'::character varying, 'RETIRED'::character varying])::text[]))),
    CONSTRAINT ck_program_report_templates_version CHECK ((version >= 1))
);


--
-- Name: qualifications; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.qualifications (
    id uuid NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_qualifications_description CHECK (((description IS NULL) OR (length(description) <= 10000))),
    CONSTRAINT ck_qualifications_name CHECK ((length(btrim((name)::text)) > 0))
);


--
-- Name: recognition_levels; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.recognition_levels (
    id uuid NOT NULL,
    code character varying(80) NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    badge_file_id uuid,
    display_order integer DEFAULT 0 NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_recognition_levels_description CHECK (((description IS NULL) OR (length(description) <= 10000))),
    CONSTRAINT ck_recognition_levels_name CHECK ((length(btrim((name)::text)) > 0)),
    CONSTRAINT ck_recognition_levels_order CHECK ((display_order >= 0))
);


--
-- Name: recognition_rules; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.recognition_rules (
    id uuid NOT NULL,
    recognition_level_id uuid NOT NULL,
    eligible_user_type character varying(20) NOT NULL,
    measurement_type character varying(50) NOT NULL,
    threshold_value numeric(12,2),
    award_method character varying(20) NOT NULL,
    effective_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_recognition_rules_award CHECK (((award_method)::text = ANY ((ARRAY['AUTOMATIC'::character varying, 'MANUAL'::character varying])::text[]))),
    CONSTRAINT ck_recognition_rules_compatibility CHECK (((((measurement_type)::text <> 'COORDINATOR_SERVICE_YEARS'::text) OR ((eligible_user_type)::text = ANY ((ARRAY['COORDINATOR'::character varying, 'BOTH'::character varying])::text[]))) AND (((measurement_type)::text <> 'VERIFIED_VOLUNTEER_HOURS'::text) OR ((eligible_user_type)::text = ANY ((ARRAY['VOLUNTEER'::character varying, 'BOTH'::character varying])::text[]))))),
    CONSTRAINT ck_recognition_rules_dates CHECK (((expires_at IS NULL) OR (expires_at > effective_at))),
    CONSTRAINT ck_recognition_rules_measurement CHECK (((measurement_type)::text = ANY ((ARRAY['VERIFIED_VOLUNTEER_HOURS'::character varying, 'COORDINATOR_SERVICE_YEARS'::character varying, 'VERIFIED_ACHIEVEMENT'::character varying])::text[]))),
    CONSTRAINT ck_recognition_rules_recipient CHECK (((eligible_user_type)::text = ANY ((ARRAY['VOLUNTEER'::character varying, 'COORDINATOR'::character varying, 'BOTH'::character varying])::text[]))),
    CONSTRAINT ck_recognition_rules_threshold CHECK (((((measurement_type)::text = 'VERIFIED_ACHIEVEMENT'::text) AND (threshold_value IS NULL) AND ((award_method)::text = 'MANUAL'::text)) OR (((measurement_type)::text <> 'VERIFIED_ACHIEVEMENT'::text) AND (threshold_value > (0)::numeric) AND (threshold_value IS NOT NULL))))
);


--
-- Name: resource_attachments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.resource_attachments (
    id uuid NOT NULL,
    resource_id uuid NOT NULL,
    file_id uuid NOT NULL,
    file_name character varying(500) NOT NULL,
    file_size bigint NOT NULL,
    mime_type character varying(150) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_resource_attachments_size CHECK ((file_size > 0))
);


--
-- Name: resource_categories; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.resource_categories (
    id uuid NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_resource_categories_description CHECK (((description IS NULL) OR (length(description) <= 10000)))
);


--
-- Name: resource_roles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.resource_roles (
    resource_id uuid NOT NULL,
    role_id uuid NOT NULL
);


--
-- Name: resources; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.resources (
    id uuid NOT NULL,
    name character varying(200) NOT NULL,
    resource_category_id uuid NOT NULL,
    resource_date date NOT NULL,
    description text DEFAULT ''::text NOT NULL,
    status character varying(20) DEFAULT 'DRAFT'::character varying NOT NULL,
    archived_from_status character varying(20),
    access_all boolean DEFAULT true NOT NULL,
    created_by_user_id uuid,
    updated_by_user_id uuid,
    archived_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_resources_archive_state CHECK (((((status)::text = 'ARCHIVED'::text) AND (archived_at IS NOT NULL) AND (archived_from_status IS NOT NULL)) OR (((status)::text <> 'ARCHIVED'::text) AND (archived_at IS NULL) AND (archived_from_status IS NULL)))),
    CONSTRAINT ck_resources_archived_from_status CHECK (((archived_from_status IS NULL) OR ((archived_from_status)::text = ANY ((ARRAY['DRAFT'::character varying, 'ACTIVE'::character varying])::text[])))),
    CONSTRAINT ck_resources_status CHECK (((status)::text = ANY ((ARRAY['DRAFT'::character varying, 'ACTIVE'::character varying, 'ARCHIVED'::character varying])::text[])))
);


--
-- Name: role_permissions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.role_permissions (
    role_id uuid NOT NULL,
    permission_id uuid NOT NULL,
    assigned_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: roles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.roles (
    id uuid NOT NULL,
    code character varying(100) NOT NULL,
    name character varying(150) NOT NULL,
    description text,
    is_system_role boolean NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: sdgs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sdgs (
    id uuid NOT NULL,
    goal_number integer NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_sdgs_description CHECK (((description IS NULL) OR (length(description) <= 10000))),
    CONSTRAINT ck_sdgs_goal_number CHECK ((goal_number > 0)),
    CONSTRAINT ck_sdgs_name CHECK ((length(btrim((name)::text)) > 0))
);


--
-- Name: sdgs_goal_number_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.sdgs ALTER COLUMN goal_number ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.sdgs_goal_number_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: skills; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.skills (
    id uuid NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_skills_description CHECK (((description IS NULL) OR (length(description) <= 10000))),
    CONSTRAINT ck_skills_name CHECK ((length(btrim((name)::text)) > 0))
);


--
-- Name: testimonial_status_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.testimonial_status_events (
    id uuid NOT NULL,
    testimonial_id uuid NOT NULL,
    actor_user_id uuid,
    from_status character varying(20),
    to_status character varying(20) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_testimonial_events_from_status CHECK (((from_status IS NULL) OR ((from_status)::text = ANY ((ARRAY['PENDING'::character varying, 'PUBLISHED'::character varying, 'REJECTED'::character varying, 'UNPUBLISHED'::character varying])::text[])))),
    CONSTRAINT ck_testimonial_events_to_status CHECK (((to_status)::text = ANY ((ARRAY['PENDING'::character varying, 'PUBLISHED'::character varying, 'REJECTED'::character varying, 'UNPUBLISHED'::character varying])::text[])))
);


--
-- Name: testimonials; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.testimonials (
    id uuid NOT NULL,
    submitter_user_id uuid NOT NULL,
    title character varying(200) NOT NULL,
    related_activity character varying(200),
    experience_description text NOT NULL,
    lessons_learned text NOT NULL,
    status character varying(20) DEFAULT 'PENDING'::character varying NOT NULL,
    status_changed_by_user_id uuid,
    status_changed_at timestamp with time zone,
    published_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_testimonials_experience CHECK (((length(btrim(experience_description)) >= 1) AND (length(btrim(experience_description)) <= 10000))),
    CONSTRAINT ck_testimonials_lessons CHECK (((length(btrim(lessons_learned)) >= 1) AND (length(btrim(lessons_learned)) <= 10000))),
    CONSTRAINT ck_testimonials_related_activity CHECK (((related_activity IS NULL) OR ((length(btrim((related_activity)::text)) >= 1) AND (length(btrim((related_activity)::text)) <= 200)))),
    CONSTRAINT ck_testimonials_status CHECK (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'PUBLISHED'::character varying, 'REJECTED'::character varying, 'UNPUBLISHED'::character varying])::text[]))),
    CONSTRAINT ck_testimonials_title CHECK (((length(btrim((title)::text)) >= 1) AND (length(btrim((title)::text)) <= 200)))
);


--
-- Name: user_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_profiles (
    user_id uuid NOT NULL,
    first_name character varying(100),
    middle_name character varying(100),
    last_name character varying(100),
    date_of_birth date,
    gender public.gender_code,
    phone character varying(30),
    bio text,
    profile_image_file_id uuid,
    emergency_contact_name character varying(150),
    emergency_contact_phone character varying(30),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    marital_status character varying(30),
    qualification character varying(255),
    country character varying(100),
    volunteer_term character varying(100),
    organization character varying(200),
    dzongkhag character varying(100),
    gewog character varying(100),
    village character varying(150),
    full_name character varying(200),
    cid character varying(11),
    location_id uuid,
    address_text text,
    country_id uuid,
    qualification_id uuid
);


--
-- Name: user_roles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_roles (
    user_id uuid NOT NULL,
    role_id uuid NOT NULL,
    assigned_by_user_id uuid,
    assigned_at timestamp with time zone DEFAULT now() NOT NULL,
    expires_at timestamp with time zone
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id uuid NOT NULL,
    email character varying(255) NOT NULL,
    username character varying(100) NOT NULL,
    password_hash character varying(255) NOT NULL,
    status public.user_status NOT NULL,
    email_verified_at timestamp with time zone,
    last_login_at timestamp with time zone,
    failed_login_attempts integer DEFAULT 0 NOT NULL,
    locked_until timestamp with time zone,
    password_changed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    deleted_by_user_id uuid,
    deletion_reason text,
    auth_version integer DEFAULT 0 NOT NULL,
    CONSTRAINT ck_users_auth_version CHECK ((auth_version >= 0)),
    CONSTRAINT ck_users_deleted_status CHECK (((deleted_at IS NULL) OR (status = 'DEACTIVATED'::public.user_status))),
    CONSTRAINT ck_users_deletion_metadata CHECK ((((deleted_at IS NULL) AND (deleted_by_user_id IS NULL) AND (deletion_reason IS NULL)) OR ((deleted_at IS NOT NULL) AND (deleted_by_user_id IS NOT NULL) AND (deletion_reason IS NOT NULL) AND ((length(btrim(deletion_reason)) >= 3) AND (length(btrim(deletion_reason)) <= 1000))))),
    CONSTRAINT ck_users_failed_attempts CHECK ((failed_login_attempts >= 0))
);


--
-- Name: volunteer_consent_actions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.volunteer_consent_actions (
    id uuid NOT NULL,
    consent_id uuid NOT NULL,
    actor_user_id uuid,
    action character varying(30) NOT NULL,
    comment character varying(2000),
    document_file_id uuid NOT NULL,
    snapshot jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: volunteer_consents; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.volunteer_consents (
    volunteer_user_id uuid,
    organization_id uuid,
    guardian_name character varying(150) NOT NULL,
    guardian_relationship character varying(100) NOT NULL,
    guardian_phone character varying(30) NOT NULL,
    guardian_email character varying(255),
    document_file_id uuid NOT NULL,
    status character varying(30) DEFAULT 'PENDING'::character varying NOT NULL,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    submitted_at timestamp with time zone DEFAULT now() NOT NULL,
    reviewed_by_user_id uuid,
    reviewed_at timestamp with time zone,
    review_comment character varying(2000),
    CONSTRAINT ck_volunteer_consents_status CHECK (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'VERIFIED'::character varying, 'REVISION_REQUIRED'::character varying, 'REJECTED'::character varying])::text[])))
);


--
-- Name: volunteer_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.volunteer_profiles (
    user_id uuid NOT NULL,
    skills jsonb NOT NULL,
    interests jsonb NOT NULL,
    education_details text,
    motivation text,
    id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    volunteer_term character varying(150),
    volunteer_term_id uuid
);


--
-- Name: volunteer_terms; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.volunteer_terms (
    id uuid NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    duration_years integer NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_volunteer_terms_description CHECK (((description IS NULL) OR (length(description) <= 10000))),
    CONSTRAINT ck_volunteer_terms_duration_years CHECK (((duration_years >= 1) AND (duration_years <= 100)))
);


--
-- Name: workflow_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.workflow_events (
    id uuid NOT NULL,
    topic character varying(100) NOT NULL,
    recipient_user_id uuid,
    payload jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    delivered_at timestamp with time zone,
    processed_at timestamp with time zone,
    dispatch_status character varying(20) DEFAULT 'PENDING'::character varying NOT NULL,
    dispatch_error_code character varying(50),
    notification_cursor uuid,
    notification_recipient_count integer DEFAULT 0 NOT NULL
);


--
-- Name: account_action_tokens account_action_tokens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account_action_tokens
    ADD CONSTRAINT account_action_tokens_pkey PRIMARY KEY (id);


--
-- Name: account_action_tokens account_action_tokens_token_hash_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account_action_tokens
    ADD CONSTRAINT account_action_tokens_token_hash_key UNIQUE (token_hash);


--
-- Name: administrative_area_coordinator_assignments administrative_area_coordinator_assig_source_application_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.administrative_area_coordinator_assignments
    ADD CONSTRAINT administrative_area_coordinator_assig_source_application_id_key UNIQUE (source_application_id);


--
-- Name: administrative_area_coordinator_assignments administrative_area_coordinator_assignments_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.administrative_area_coordinator_assignments
    ADD CONSTRAINT administrative_area_coordinator_assignments_pkey PRIMARY KEY (id);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: announcement_attachments announcement_attachments_file_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_attachments
    ADD CONSTRAINT announcement_attachments_file_id_key UNIQUE (file_id);


--
-- Name: announcement_attachments announcement_attachments_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_attachments
    ADD CONSTRAINT announcement_attachments_pkey PRIMARY KEY (id);


--
-- Name: announcement_locations announcement_locations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_locations
    ADD CONSTRAINT announcement_locations_pkey PRIMARY KEY (announcement_id, location_id);


--
-- Name: announcement_organizations announcement_organizations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_organizations
    ADD CONSTRAINT announcement_organizations_pkey PRIMARY KEY (announcement_id, organization_id);


--
-- Name: announcement_roles announcement_roles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_roles
    ADD CONSTRAINT announcement_roles_pkey PRIMARY KEY (announcement_id, role_id);


--
-- Name: announcements announcements_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcements
    ADD CONSTRAINT announcements_pkey PRIMARY KEY (id);


--
-- Name: audit_logs audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (id);


--
-- Name: auth_sessions auth_sessions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_sessions
    ADD CONSTRAINT auth_sessions_pkey PRIMARY KEY (id);


--
-- Name: auth_sessions auth_sessions_token_hash_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_sessions
    ADD CONSTRAINT auth_sessions_token_hash_key UNIQUE (token_hash);


--
-- Name: coordinator_application_actions coordinator_application_actions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coordinator_application_actions
    ADD CONSTRAINT coordinator_application_actions_pkey PRIMARY KEY (id);


--
-- Name: coordinator_applications coordinator_applications_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coordinator_applications
    ADD CONSTRAINT coordinator_applications_pkey PRIMARY KEY (id);


--
-- Name: countries countries_iso2_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT countries_iso2_key UNIQUE (iso2);


--
-- Name: countries countries_iso3_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT countries_iso3_key UNIQUE (iso3);


--
-- Name: legacy_countries countries_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_countries
    ADD CONSTRAINT countries_pkey PRIMARY KEY (id);


--
-- Name: countries countries_pkey1; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT countries_pkey1 PRIMARY KEY (id);


--
-- Name: legacy_dzongkhags dzongkhags_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_dzongkhags
    ADD CONSTRAINT dzongkhags_pkey PRIMARY KEY (id);


--
-- Name: email_jobs email_jobs_idempotency_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_jobs
    ADD CONSTRAINT email_jobs_idempotency_key_key UNIQUE (idempotency_key);


--
-- Name: email_jobs email_jobs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_jobs
    ADD CONSTRAINT email_jobs_pkey PRIMARY KEY (id);


--
-- Name: email_send_reservations email_send_reservations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_send_reservations
    ADD CONSTRAINT email_send_reservations_pkey PRIMARY KEY (id);


--
-- Name: email_verifications email_verifications_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_verifications
    ADD CONSTRAINT email_verifications_pkey PRIMARY KEY (id);


--
-- Name: email_verifications email_verifications_token_hash_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_verifications
    ADD CONSTRAINT email_verifications_token_hash_key UNIQUE (token_hash);


--
-- Name: event_approval_actions event_approval_actions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_approval_actions
    ADD CONSTRAINT event_approval_actions_pkey PRIMARY KEY (id);


--
-- Name: event_approval_requests event_approval_requests_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_approval_requests
    ADD CONSTRAINT event_approval_requests_pkey PRIMARY KEY (id);


--
-- Name: event_dzongkhags event_dzongkhags_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_dzongkhags
    ADD CONSTRAINT event_dzongkhags_pkey PRIMARY KEY (event_id, dzongkhag_id);


--
-- Name: event_feedback event_feedback_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_feedback
    ADD CONSTRAINT event_feedback_pkey PRIMARY KEY (id);


--
-- Name: event_files event_files_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_files
    ADD CONSTRAINT event_files_pkey PRIMARY KEY (event_id, file_id);


--
-- Name: event_focus_areas event_focus_areas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_focus_areas
    ADD CONSTRAINT event_focus_areas_pkey PRIMARY KEY (event_id, focus_area_id);


--
-- Name: event_gnh_pillars event_gnh_pillars_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_gnh_pillars
    ADD CONSTRAINT event_gnh_pillars_pkey PRIMARY KEY (event_id, gnh_pillar_id);


--
-- Name: event_organizations event_organizations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_organizations
    ADD CONSTRAINT event_organizations_pkey PRIMARY KEY (event_id, organization_id);


--
-- Name: event_registrations event_registrations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_registrations
    ADD CONSTRAINT event_registrations_pkey PRIMARY KEY (id);


--
-- Name: event_report_files event_report_files_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_report_files
    ADD CONSTRAINT event_report_files_pkey PRIMARY KEY (report_id, file_id);


--
-- Name: event_reports event_reports_event_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_reports
    ADD CONSTRAINT event_reports_event_id_key UNIQUE (event_id);


--
-- Name: event_reports event_reports_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_reports
    ADD CONSTRAINT event_reports_pkey PRIMARY KEY (id);


--
-- Name: event_required_skills event_required_skills_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_required_skills
    ADD CONSTRAINT event_required_skills_pkey PRIMARY KEY (event_id, skill_id);


--
-- Name: event_saved_events event_saved_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_saved_events
    ADD CONSTRAINT event_saved_events_pkey PRIMARY KEY (id);


--
-- Name: event_sdgs event_sdgs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_sdgs
    ADD CONSTRAINT event_sdgs_pkey PRIMARY KEY (event_id, sdg_id);


--
-- Name: event_types event_types_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_types
    ADD CONSTRAINT event_types_pkey PRIMARY KEY (id);


--
-- Name: events events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.events
    ADD CONSTRAINT events_pkey PRIMARY KEY (id);


--
-- Name: file_upload_sessions file_upload_sessions_file_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.file_upload_sessions
    ADD CONSTRAINT file_upload_sessions_file_id_key UNIQUE (file_id);


--
-- Name: file_upload_sessions file_upload_sessions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.file_upload_sessions
    ADD CONSTRAINT file_upload_sessions_pkey PRIMARY KEY (id);


--
-- Name: file_upload_sessions file_upload_sessions_upload_object_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.file_upload_sessions
    ADD CONSTRAINT file_upload_sessions_upload_object_key_key UNIQUE (upload_object_key);


--
-- Name: files files_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.files
    ADD CONSTRAINT files_pkey PRIMARY KEY (id);


--
-- Name: focus_areas focus_areas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.focus_areas
    ADD CONSTRAINT focus_areas_pkey PRIMARY KEY (id);


--
-- Name: legacy_gewogs gewogs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_gewogs
    ADD CONSTRAINT gewogs_pkey PRIMARY KEY (id);


--
-- Name: gnh_pillars gnh_pillars_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gnh_pillars
    ADD CONSTRAINT gnh_pillars_pkey PRIMARY KEY (id);


--
-- Name: legacy_audit_logs legacy_audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_audit_logs
    ADD CONSTRAINT legacy_audit_logs_pkey PRIMARY KEY (id);


--
-- Name: legacy_focus_areas legacy_focus_areas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_focus_areas
    ADD CONSTRAINT legacy_focus_areas_pkey PRIMARY KEY (id);


--
-- Name: legacy_gnh_pillars legacy_gnh_pillars_pillar_no_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_gnh_pillars
    ADD CONSTRAINT legacy_gnh_pillars_pillar_no_key UNIQUE (pillar_no);


--
-- Name: legacy_gnh_pillars legacy_gnh_pillars_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_gnh_pillars
    ADD CONSTRAINT legacy_gnh_pillars_pkey PRIMARY KEY (id);


--
-- Name: location_type_parent_rules location_type_parent_rules_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.location_type_parent_rules
    ADD CONSTRAINT location_type_parent_rules_pkey PRIMARY KEY (parent_type_id, child_type_id);


--
-- Name: location_types location_types_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.location_types
    ADD CONSTRAINT location_types_pkey PRIMARY KEY (id);


--
-- Name: locations locations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT locations_pkey PRIMARY KEY (id);


--
-- Name: notification_messages notification_messages_idempotency_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_messages
    ADD CONSTRAINT notification_messages_idempotency_key_key UNIQUE (idempotency_key);


--
-- Name: notification_messages notification_messages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_messages
    ADD CONSTRAINT notification_messages_pkey PRIMARY KEY (id);


--
-- Name: notification_preferences notification_preferences_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_preferences
    ADD CONSTRAINT notification_preferences_pkey PRIMARY KEY (id);


--
-- Name: notification_receipts notification_receipts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_receipts
    ADD CONSTRAINT notification_receipts_pkey PRIMARY KEY (id);


--
-- Name: occupations occupations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.occupations
    ADD CONSTRAINT occupations_pkey PRIMARY KEY (id);


--
-- Name: organization_coordinator_assignments organization_coordinator_assignments_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_coordinator_assignments
    ADD CONSTRAINT organization_coordinator_assignments_pkey PRIMARY KEY (id);


--
-- Name: organization_coordinator_assignments organization_coordinator_assignments_source_application_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_coordinator_assignments
    ADD CONSTRAINT organization_coordinator_assignments_source_application_id_key UNIQUE (source_application_id);


--
-- Name: organization_memberships organization_memberships_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_memberships
    ADD CONSTRAINT organization_memberships_pkey PRIMARY KEY (id);


--
-- Name: organization_registration_request_actions organization_registration_request_actions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_request_actions
    ADD CONSTRAINT organization_registration_request_actions_pkey PRIMARY KEY (id);


--
-- Name: organization_registration_requests organization_registration_requests_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_requests
    ADD CONSTRAINT organization_registration_requests_pkey PRIMARY KEY (id);


--
-- Name: organization_types organization_types_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_types
    ADD CONSTRAINT organization_types_code_key UNIQUE (code);


--
-- Name: organization_types organization_types_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_types
    ADD CONSTRAINT organization_types_pkey PRIMARY KEY (id);


--
-- Name: legacy_organizations organizations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_organizations
    ADD CONSTRAINT organizations_pkey PRIMARY KEY (id);


--
-- Name: organizations organizations_pkey1; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organizations
    ADD CONSTRAINT organizations_pkey1 PRIMARY KEY (id);


--
-- Name: permissions permissions_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.permissions
    ADD CONSTRAINT permissions_code_key UNIQUE (code);


--
-- Name: permissions permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.permissions
    ADD CONSTRAINT permissions_pkey PRIMARY KEY (id);


--
-- Name: program_progress_report_files program_progress_report_files_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_progress_report_files
    ADD CONSTRAINT program_progress_report_files_pkey PRIMARY KEY (report_id, file_id);


--
-- Name: program_progress_reports program_progress_reports_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_progress_reports
    ADD CONSTRAINT program_progress_reports_pkey PRIMARY KEY (id);


--
-- Name: program_report_templates program_report_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_report_templates
    ADD CONSTRAINT program_report_templates_pkey PRIMARY KEY (id);


--
-- Name: qualifications qualifications_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.qualifications
    ADD CONSTRAINT qualifications_pkey PRIMARY KEY (id);


--
-- Name: recognition_levels recognition_levels_badge_file_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.recognition_levels
    ADD CONSTRAINT recognition_levels_badge_file_id_key UNIQUE (badge_file_id);


--
-- Name: recognition_levels recognition_levels_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.recognition_levels
    ADD CONSTRAINT recognition_levels_code_key UNIQUE (code);


--
-- Name: recognition_levels recognition_levels_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.recognition_levels
    ADD CONSTRAINT recognition_levels_pkey PRIMARY KEY (id);


--
-- Name: recognition_rules recognition_rules_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.recognition_rules
    ADD CONSTRAINT recognition_rules_pkey PRIMARY KEY (id);


--
-- Name: recognition_rules recognition_rules_recognition_level_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.recognition_rules
    ADD CONSTRAINT recognition_rules_recognition_level_id_key UNIQUE (recognition_level_id);


--
-- Name: resource_attachments resource_attachments_file_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_attachments
    ADD CONSTRAINT resource_attachments_file_id_key UNIQUE (file_id);


--
-- Name: resource_attachments resource_attachments_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_attachments
    ADD CONSTRAINT resource_attachments_pkey PRIMARY KEY (id);


--
-- Name: resource_categories resource_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_categories
    ADD CONSTRAINT resource_categories_pkey PRIMARY KEY (id);


--
-- Name: resource_roles resource_roles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_roles
    ADD CONSTRAINT resource_roles_pkey PRIMARY KEY (resource_id, role_id);


--
-- Name: resources resources_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resources
    ADD CONSTRAINT resources_pkey PRIMARY KEY (id);


--
-- Name: role_permissions role_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_pkey PRIMARY KEY (role_id, permission_id);


--
-- Name: roles roles_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_code_key UNIQUE (code);


--
-- Name: roles roles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_pkey PRIMARY KEY (id);


--
-- Name: sdgs sdgs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sdgs
    ADD CONSTRAINT sdgs_pkey PRIMARY KEY (id);


--
-- Name: skills skills_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.skills
    ADD CONSTRAINT skills_pkey PRIMARY KEY (id);


--
-- Name: testimonial_status_events testimonial_status_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.testimonial_status_events
    ADD CONSTRAINT testimonial_status_events_pkey PRIMARY KEY (id);


--
-- Name: testimonials testimonials_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.testimonials
    ADD CONSTRAINT testimonials_pkey PRIMARY KEY (id);


--
-- Name: announcement_attachments uq_announcement_attachment; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_attachments
    ADD CONSTRAINT uq_announcement_attachment UNIQUE (announcement_id, file_id);


--
-- Name: event_feedback uq_event_feedback_event_volunteer; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_feedback
    ADD CONSTRAINT uq_event_feedback_event_volunteer UNIQUE (event_id, volunteer_user_id);


--
-- Name: event_registrations uq_event_registrations_event_volunteer; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_registrations
    ADD CONSTRAINT uq_event_registrations_event_volunteer UNIQUE (event_id, volunteer_user_id);


--
-- Name: event_saved_events uq_event_saved_event_volunteer; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_saved_events
    ADD CONSTRAINT uq_event_saved_event_volunteer UNIQUE (event_id, volunteer_user_id);


--
-- Name: files uq_files_bucket_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.files
    ADD CONSTRAINT uq_files_bucket_key UNIQUE (bucket, object_key);


--
-- Name: focus_areas uq_focus_areas_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.focus_areas
    ADD CONSTRAINT uq_focus_areas_code UNIQUE (code);


--
-- Name: gnh_pillars uq_gnh_pillars_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gnh_pillars
    ADD CONSTRAINT uq_gnh_pillars_code UNIQUE (code);


--
-- Name: location_types uq_location_types_country_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.location_types
    ADD CONSTRAINT uq_location_types_country_code UNIQUE (country_id, code);


--
-- Name: location_types uq_location_types_id_country; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.location_types
    ADD CONSTRAINT uq_location_types_id_country UNIQUE (id, country_id);


--
-- Name: locations uq_locations_id_country; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT uq_locations_id_country UNIQUE (id, country_id);


--
-- Name: notification_preferences uq_notification_preference; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_preferences
    ADD CONSTRAINT uq_notification_preference UNIQUE (user_id, category);


--
-- Name: notification_receipts uq_notification_recipient; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_receipts
    ADD CONSTRAINT uq_notification_recipient UNIQUE (message_id, user_id);


--
-- Name: program_progress_reports uq_program_report_org_period; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_progress_reports
    ADD CONSTRAINT uq_program_report_org_period UNIQUE (organization_id, period_start, period_end);


--
-- Name: program_report_templates uq_program_report_template_org_version; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_report_templates
    ADD CONSTRAINT uq_program_report_template_org_version UNIQUE (organization_id, version);


--
-- Name: resource_attachments uq_resource_attachment; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_attachments
    ADD CONSTRAINT uq_resource_attachment UNIQUE (resource_id, file_id);


--
-- Name: sdgs uq_sdgs_goal_number; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sdgs
    ADD CONSTRAINT uq_sdgs_goal_number UNIQUE (goal_number);


--
-- Name: file_upload_sessions uq_upload_sessions_provider_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.file_upload_sessions
    ADD CONSTRAINT uq_upload_sessions_provider_id UNIQUE (multipart_upload_id);


--
-- Name: user_profiles user_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_profiles
    ADD CONSTRAINT user_profiles_pkey PRIMARY KEY (user_id);


--
-- Name: user_roles user_roles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT user_roles_pkey PRIMARY KEY (user_id, role_id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: legacy_villages villages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_villages
    ADD CONSTRAINT villages_pkey PRIMARY KEY (id);


--
-- Name: volunteer_consent_actions volunteer_consent_actions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_consent_actions
    ADD CONSTRAINT volunteer_consent_actions_pkey PRIMARY KEY (id);


--
-- Name: volunteer_consents volunteer_consents_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_consents
    ADD CONSTRAINT volunteer_consents_pkey PRIMARY KEY (id);


--
-- Name: volunteer_profiles volunteer_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_profiles
    ADD CONSTRAINT volunteer_profiles_pkey PRIMARY KEY (id);


--
-- Name: volunteer_profiles volunteer_profiles_user_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_profiles
    ADD CONSTRAINT volunteer_profiles_user_id_key UNIQUE (user_id);


--
-- Name: volunteer_terms volunteer_terms_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_terms
    ADD CONSTRAINT volunteer_terms_pkey PRIMARY KEY (id);


--
-- Name: workflow_events workflow_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workflow_events
    ADD CONSTRAINT workflow_events_pkey PRIMARY KEY (id);


--
-- Name: ix_account_action_tokens_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_account_action_tokens_user_id ON public.account_action_tokens USING btree (user_id);


--
-- Name: ix_account_action_tokens_user_purpose; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_account_action_tokens_user_purpose ON public.account_action_tokens USING btree (user_id, purpose);


--
-- Name: ix_announcement_attachments_announcement_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_announcement_attachments_announcement_id ON public.announcement_attachments USING btree (announcement_id);


--
-- Name: ix_announcements_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_announcements_created ON public.announcements USING btree (created_at);


--
-- Name: ix_announcements_created_by_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_announcements_created_by_user_id ON public.announcements USING btree (created_by_user_id);


--
-- Name: ix_announcements_status_publish; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_announcements_status_publish ON public.announcements USING btree (status, published_at);


--
-- Name: ix_announcements_status_schedule; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_announcements_status_schedule ON public.announcements USING btree (status, scheduled_at);


--
-- Name: ix_area_assignment_scope; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_area_assignment_scope ON public.administrative_area_coordinator_assignments USING btree (user_id, is_active, administrative_area_id);


--
-- Name: ix_audit_action_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_audit_action_time ON public.audit_logs USING btree (action, created_at);


--
-- Name: ix_audit_entity_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_audit_entity_time ON public.audit_logs USING btree (entity_type, entity_id, created_at);


--
-- Name: ix_audit_time_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_audit_time_id ON public.audit_logs USING btree (created_at, id);


--
-- Name: ix_auth_sessions_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_auth_sessions_user_id ON public.auth_sessions USING btree (user_id);


--
-- Name: ix_consent_actions_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_consent_actions_time ON public.volunteer_consent_actions USING btree (consent_id, created_at);


--
-- Name: ix_coordinator_app_actions_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_coordinator_app_actions_time ON public.coordinator_application_actions USING btree (application_id, created_at);


--
-- Name: ix_coordinator_apps_status_submitted; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_coordinator_apps_status_submitted ON public.coordinator_applications USING btree (status, submitted_at);


--
-- Name: ix_email_jobs_available; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_jobs_available ON public.email_jobs USING btree (available_at, id) WHERE ((status)::text = 'PENDING'::text);


--
-- Name: ix_email_jobs_broker_due; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_jobs_broker_due ON public.email_jobs USING btree (priority DESC, available_at, id) WHERE ((status)::text = 'PENDING'::text);


--
-- Name: ix_email_jobs_broker_inflight; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_jobs_broker_inflight ON public.email_jobs USING btree (broker_lease_until) WHERE (broker_lease_until IS NOT NULL);


--
-- Name: ix_email_jobs_event; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_jobs_event ON public.email_jobs USING btree (workflow_event_id);


--
-- Name: ix_email_jobs_expired_lease; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_jobs_expired_lease ON public.email_jobs USING btree (lease_expires_at) WHERE ((status)::text = 'PROCESSING'::text);


--
-- Name: ix_email_jobs_status_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_jobs_status_created ON public.email_jobs USING btree (status, created_at);


--
-- Name: ix_email_reservations_expiry; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_reservations_expiry ON public.email_send_reservations USING btree (created_at);


--
-- Name: ix_email_reservations_scope_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_reservations_scope_time ON public.email_send_reservations USING btree (sender_scope, created_at);


--
-- Name: ix_email_verifications_user_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_verifications_user_created ON public.email_verifications USING btree (user_id, created_at);


--
-- Name: ix_email_verifications_user_expiry; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_verifications_user_expiry ON public.email_verifications USING btree (user_id, expires_at);


--
-- Name: ix_event_approval_actions_approval_request_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_approval_actions_approval_request_id ON public.event_approval_actions USING btree (approval_request_id);


--
-- Name: ix_event_approval_requests_event_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_approval_requests_event_created ON public.event_approval_requests USING btree (event_id, created_at);


--
-- Name: ix_event_approval_requests_event_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_approval_requests_event_id ON public.event_approval_requests USING btree (event_id);


--
-- Name: ix_event_feedback_event_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_feedback_event_id ON public.event_feedback USING btree (event_id);


--
-- Name: ix_event_feedback_event_submitted; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_feedback_event_submitted ON public.event_feedback USING btree (event_id, submitted_at);


--
-- Name: ix_event_feedback_volunteer_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_feedback_volunteer_user_id ON public.event_feedback USING btree (volunteer_user_id);


--
-- Name: ix_event_registrations_event_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_registrations_event_id ON public.event_registrations USING btree (event_id);


--
-- Name: ix_event_registrations_event_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_registrations_event_status ON public.event_registrations USING btree (event_id, status);


--
-- Name: ix_event_registrations_volunteer_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_registrations_volunteer_user_id ON public.event_registrations USING btree (volunteer_user_id);


--
-- Name: ix_event_reports_event_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_reports_event_id ON public.event_reports USING btree (event_id);


--
-- Name: ix_event_saved_events_event_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_saved_events_event_id ON public.event_saved_events USING btree (event_id);


--
-- Name: ix_event_saved_events_volunteer_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_saved_events_volunteer_user_id ON public.event_saved_events USING btree (volunteer_user_id);


--
-- Name: ix_event_saved_volunteer_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_saved_volunteer_created ON public.event_saved_events USING btree (volunteer_user_id, created_at);


--
-- Name: ix_events_created_by_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_events_created_by_user_id ON public.events USING btree (created_by_user_id);


--
-- Name: ix_events_creator_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_events_creator_created ON public.events USING btree (created_by_user_id, created_at);


--
-- Name: ix_events_event_type_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_events_event_type_id ON public.events USING btree (event_type_id);


--
-- Name: ix_events_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_events_status ON public.events USING btree (status);


--
-- Name: ix_events_status_start; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_events_status_start ON public.events USING btree (status, start_at);


--
-- Name: ix_files_owner_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_files_owner_created ON public.files USING btree (uploaded_by_user_id, created_at);


--
-- Name: ix_files_purge_pending; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_files_purge_pending ON public.files USING btree (deleted_at) WHERE (((status)::text = 'DELETED'::text) AND (purged_at IS NULL));


--
-- Name: ix_files_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_files_status ON public.files USING btree (status);


--
-- Name: ix_files_temporary_expiry; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_files_temporary_expiry ON public.files USING btree (expires_at) WHERE (is_temporary AND (purged_at IS NULL));


--
-- Name: ix_gewogs_dzongkhag_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_gewogs_dzongkhag_id ON public.legacy_gewogs USING btree (dzongkhag_id);


--
-- Name: ix_location_type_parent_rules_child_type_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_location_type_parent_rules_child_type_id ON public.location_type_parent_rules USING btree (child_type_id);


--
-- Name: ix_location_types_country_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_location_types_country_active ON public.location_types USING btree (country_id, is_active);


--
-- Name: ix_location_types_country_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_location_types_country_id ON public.location_types USING btree (country_id);


--
-- Name: ix_location_types_country_level; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_location_types_country_level ON public.location_types USING btree (country_id, level_order);


--
-- Name: ix_locations_country_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_locations_country_active ON public.locations USING btree (country_id, is_active);


--
-- Name: ix_locations_country_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_locations_country_id ON public.locations USING btree (country_id);


--
-- Name: ix_locations_country_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_locations_country_type ON public.locations USING btree (country_id, location_type_id);


--
-- Name: ix_locations_is_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_locations_is_active ON public.locations USING btree (is_active);


--
-- Name: ix_locations_location_type_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_locations_location_type_id ON public.locations USING btree (location_type_id);


--
-- Name: ix_locations_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_locations_name_lower ON public.locations USING btree (lower((name)::text));


--
-- Name: ix_locations_parent_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_locations_parent_active ON public.locations USING btree (parent_id, is_active);


--
-- Name: ix_locations_parent_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_locations_parent_id ON public.locations USING btree (parent_id);


--
-- Name: ix_notification_inbox; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notification_inbox ON public.notification_receipts USING btree (user_id, created_at, id) WHERE (in_app AND (dismissed_at IS NULL));


--
-- Name: ix_notification_messages_retention; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notification_messages_retention ON public.notification_messages USING btree (created_at);


--
-- Name: ix_notification_receipts_retention; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notification_receipts_retention ON public.notification_receipts USING btree (created_at);


--
-- Name: ix_notification_signals; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notification_signals ON public.notification_receipts USING btree (created_at) WHERE (in_app AND (signaled_at IS NULL));


--
-- Name: ix_notification_unread; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notification_unread ON public.notification_receipts USING btree (user_id) WHERE (in_app AND (read_at IS NULL) AND (dismissed_at IS NULL));


--
-- Name: ix_org_assignment_scope; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_org_assignment_scope ON public.organization_coordinator_assignments USING btree (user_id, is_active, organization_id);


--
-- Name: ix_org_memberships_scope; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_org_memberships_scope ON public.organization_memberships USING btree (organization_id, status, user_id);


--
-- Name: ix_org_request_actions_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_org_request_actions_time ON public.organization_registration_request_actions USING btree (request_id, created_at);


--
-- Name: ix_org_requests_status_submitted; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_org_requests_status_submitted ON public.organization_registration_requests USING btree (status, submitted_at);


--
-- Name: ix_organization_registration_requests_country_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_organization_registration_requests_country_id ON public.organization_registration_requests USING btree (country_id);


--
-- Name: ix_organizations_country_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_organizations_country_id ON public.organizations USING btree (country_id);


--
-- Name: ix_organizations_status_location_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_organizations_status_location_type ON public.organizations USING btree (status, location_id, organization_type_id);


--
-- Name: ix_permissions_module; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_permissions_module ON public.permissions USING btree (module);


--
-- Name: ix_permissions_module_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_permissions_module_active ON public.permissions USING btree (module, is_active);


--
-- Name: ix_program_progress_reports_organization_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_program_progress_reports_organization_id ON public.program_progress_reports USING btree (organization_id);


--
-- Name: ix_program_progress_reports_period; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_program_progress_reports_period ON public.program_progress_reports USING btree (period_start, period_end);


--
-- Name: ix_resource_attachments_resource_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_resource_attachments_resource_id ON public.resource_attachments USING btree (resource_id);


--
-- Name: ix_resources_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_resources_created_at ON public.resources USING btree (created_at);


--
-- Name: ix_resources_created_by_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_resources_created_by_user_id ON public.resources USING btree (created_by_user_id);


--
-- Name: ix_resources_resource_category_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_resources_resource_category_id ON public.resources USING btree (resource_category_id);


--
-- Name: ix_resources_status_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_resources_status_date ON public.resources USING btree (status, resource_date);


--
-- Name: ix_role_permissions_permission_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_role_permissions_permission_id ON public.role_permissions USING btree (permission_id);


--
-- Name: ix_testimonial_status_events_testimonial_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_testimonial_status_events_testimonial_id ON public.testimonial_status_events USING btree (testimonial_id);


--
-- Name: ix_testimonials_status_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_testimonials_status_created_at ON public.testimonials USING btree (status, created_at);


--
-- Name: ix_testimonials_submitter_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_testimonials_submitter_user_id ON public.testimonials USING btree (submitter_user_id);


--
-- Name: ix_upload_sessions_active_expiry; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_upload_sessions_active_expiry ON public.file_upload_sessions USING btree (expires_at) WHERE ((status)::text = ANY ((ARRAY['INITIATED'::character varying, 'UPLOADING'::character varying])::text[]));


--
-- Name: ix_upload_sessions_owner_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_upload_sessions_owner_created ON public.file_upload_sessions USING btree (created_by_user_id, created_at);


--
-- Name: ix_upload_sessions_staging_cleanup; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_upload_sessions_staging_cleanup ON public.file_upload_sessions USING btree (last_presigned_expires_at) WHERE (staging_cleaned_at IS NULL);


--
-- Name: ix_user_profiles_country_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_profiles_country_id ON public.user_profiles USING btree (country_id);


--
-- Name: ix_user_profiles_location_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_profiles_location_id ON public.user_profiles USING btree (location_id);


--
-- Name: ix_user_profiles_profile_image_file_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_profiles_profile_image_file_id ON public.user_profiles USING btree (profile_image_file_id);


--
-- Name: ix_user_profiles_qualification_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_user_profiles_qualification_id ON public.user_profiles USING btree (qualification_id);


--
-- Name: ix_users_deleted_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_users_deleted_at ON public.users USING btree (deleted_at);


--
-- Name: ix_users_email; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_users_email ON public.users USING btree (email);


--
-- Name: ix_users_username; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_users_username ON public.users USING btree (username);


--
-- Name: ix_villages_gewog_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_villages_gewog_id ON public.legacy_villages USING btree (gewog_id);


--
-- Name: ix_volunteer_consents_scope_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_volunteer_consents_scope_status ON public.volunteer_consents USING btree (organization_id, status, submitted_at);


--
-- Name: ix_volunteer_profiles_volunteer_term_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_volunteer_profiles_volunteer_term_id ON public.volunteer_profiles USING btree (volunteer_term_id);


--
-- Name: ix_workflow_events_dispatch; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_workflow_events_dispatch ON public.workflow_events USING btree (created_at) WHERE (processed_at IS NULL);


--
-- Name: ix_workflow_events_pending; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_workflow_events_pending ON public.workflow_events USING btree (created_at) WHERE (delivered_at IS NULL);


--
-- Name: ix_workflow_events_retention; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_workflow_events_retention ON public.workflow_events USING btree (created_at) WHERE (processed_at IS NOT NULL);


--
-- Name: legacy_ix_audit_logs_action; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX legacy_ix_audit_logs_action ON public.legacy_audit_logs USING btree (action);


--
-- Name: legacy_ix_audit_logs_actor_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX legacy_ix_audit_logs_actor_user_id ON public.legacy_audit_logs USING btree (actor_user_id);


--
-- Name: legacy_ix_audit_logs_module; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX legacy_ix_audit_logs_module ON public.legacy_audit_logs USING btree (module);


--
-- Name: legacy_ix_audit_logs_module_action; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX legacy_ix_audit_logs_module_action ON public.legacy_audit_logs USING btree (module, action);


--
-- Name: legacy_ix_audit_logs_occurred_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX legacy_ix_audit_logs_occurred_at ON public.legacy_audit_logs USING btree (occurred_at);


--
-- Name: legacy_ix_audit_logs_occurred_at_desc; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX legacy_ix_audit_logs_occurred_at_desc ON public.legacy_audit_logs USING btree (occurred_at DESC);


--
-- Name: legacy_ix_audit_logs_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX legacy_ix_audit_logs_status ON public.legacy_audit_logs USING btree (status);


--
-- Name: legacy_ix_audit_logs_target_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX legacy_ix_audit_logs_target_id ON public.legacy_audit_logs USING btree (target_id);


--
-- Name: legacy_ix_audit_logs_target_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX legacy_ix_audit_logs_target_type ON public.legacy_audit_logs USING btree (target_type);


--
-- Name: legacy_uq_focus_areas_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX legacy_uq_focus_areas_name_lower ON public.legacy_focus_areas USING btree (lower((name)::text));


--
-- Name: legacy_uq_gnh_pillars_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX legacy_uq_gnh_pillars_name_lower ON public.legacy_gnh_pillars USING btree (lower((name)::text));


--
-- Name: uq_area_assignment_primary; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_area_assignment_primary ON public.administrative_area_coordinator_assignments USING btree (administrative_area_id) WHERE (is_active AND is_primary);


--
-- Name: uq_area_assignment_user; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_area_assignment_user ON public.administrative_area_coordinator_assignments USING btree (user_id, administrative_area_id) WHERE is_active;


--
-- Name: uq_coordinator_apps_area; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_coordinator_apps_area ON public.coordinator_applications USING btree (applicant_user_id, administrative_area_id) WHERE (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'REVISION_REQUIRED'::character varying])::text[])) AND (administrative_area_id IS NOT NULL));


--
-- Name: uq_coordinator_apps_org; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_coordinator_apps_org ON public.coordinator_applications USING btree (applicant_user_id, organization_id) WHERE (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'REVISION_REQUIRED'::character varying])::text[])) AND (organization_id IS NOT NULL));


--
-- Name: uq_coordinator_apps_org_request; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_coordinator_apps_org_request ON public.coordinator_applications USING btree (applicant_user_id, organization_registration_request_id) WHERE (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'REVISION_REQUIRED'::character varying])::text[])) AND (organization_registration_request_id IS NOT NULL));


--
-- Name: uq_countries_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_countries_name_lower ON public.legacy_countries USING btree (lower((name)::text));


--
-- Name: uq_dzongkhags_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_dzongkhags_name_lower ON public.legacy_dzongkhags USING btree (lower((name)::text));


--
-- Name: uq_email_verifications_open_user; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_email_verifications_open_user ON public.email_verifications USING btree (user_id) WHERE (consumed_at IS NULL);


--
-- Name: uq_event_types_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_event_types_name_lower ON public.event_types USING btree (lower(btrim((name)::text)));


--
-- Name: uq_focus_areas_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_focus_areas_name_lower ON public.focus_areas USING btree (lower(btrim((name)::text)));


--
-- Name: uq_gewogs_parent_name; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_gewogs_parent_name ON public.legacy_gewogs USING btree (dzongkhag_id, lower((name)::text));


--
-- Name: uq_gnh_pillars_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_gnh_pillars_name_lower ON public.gnh_pillars USING btree (lower(btrim((name)::text)));


--
-- Name: uq_locations_root_name; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_locations_root_name ON public.locations USING btree (country_id, location_type_id, lower(btrim((name)::text))) WHERE (parent_id IS NULL);


--
-- Name: uq_locations_sibling_name; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_locations_sibling_name ON public.locations USING btree (country_id, parent_id, location_type_id, lower(btrim((name)::text))) WHERE (parent_id IS NOT NULL);


--
-- Name: uq_occupations_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_occupations_name_lower ON public.occupations USING btree (lower(btrim((name)::text)));


--
-- Name: uq_org_assignment_primary; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_org_assignment_primary ON public.organization_coordinator_assignments USING btree (organization_id) WHERE (is_active AND is_primary);


--
-- Name: uq_org_assignment_user; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_org_assignment_user ON public.organization_coordinator_assignments USING btree (user_id, organization_id) WHERE is_active;


--
-- Name: uq_org_membership_current; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_org_membership_current ON public.organization_memberships USING btree (user_id, organization_id) WHERE ((status)::text = ANY ((ARRAY['PENDING'::character varying, 'ACTIVE'::character varying])::text[]));


--
-- Name: uq_org_membership_primary; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_org_membership_primary ON public.organization_memberships USING btree (user_id) WHERE (((status)::text = 'ACTIVE'::text) AND is_primary);


--
-- Name: uq_org_requests_active; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_org_requests_active ON public.organization_registration_requests USING btree (applicant_user_id, organization_type_id, country_id, location_id, lower(btrim((organization_name)::text))) NULLS NOT DISTINCT WHERE ((status)::text = ANY ((ARRAY['PENDING'::character varying, 'REVISION_REQUIRED'::character varying])::text[]));


--
-- Name: uq_organizations_identity; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_organizations_identity ON public.organizations USING btree (organization_type_id, country_id, location_id, lower(btrim((name)::text))) NULLS NOT DISTINCT;


--
-- Name: uq_organizations_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_organizations_name_lower ON public.legacy_organizations USING btree (lower((name)::text));


--
-- Name: uq_organizations_registration; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_organizations_registration ON public.organizations USING btree (lower(btrim((registration_number)::text))) WHERE (registration_number IS NOT NULL);


--
-- Name: uq_program_report_template_national_published; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_program_report_template_national_published ON public.program_report_templates USING btree (scope_type) WHERE (((scope_type)::text = 'NATIONAL'::text) AND ((status)::text = 'PUBLISHED'::text));


--
-- Name: uq_program_report_template_national_version; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_program_report_template_national_version ON public.program_report_templates USING btree (version) WHERE (organization_id IS NULL);


--
-- Name: uq_program_report_template_org_published; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_program_report_template_org_published ON public.program_report_templates USING btree (organization_id) WHERE (((scope_type)::text = 'ORGANIZATION'::text) AND ((status)::text = 'PUBLISHED'::text));


--
-- Name: uq_qualifications_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_qualifications_name_lower ON public.qualifications USING btree (lower(btrim((name)::text)));


--
-- Name: uq_recognition_levels_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_recognition_levels_name_lower ON public.recognition_levels USING btree (lower(btrim((name)::text)));


--
-- Name: uq_resource_categories_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_resource_categories_name_lower ON public.resource_categories USING btree (lower((name)::text));


--
-- Name: uq_roles_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_roles_name_lower ON public.roles USING btree (lower((name)::text));


--
-- Name: uq_sdgs_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_sdgs_name_lower ON public.sdgs USING btree (lower(btrim((name)::text)));


--
-- Name: uq_skills_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_skills_name_lower ON public.skills USING btree (lower(btrim((name)::text)));


--
-- Name: uq_user_profiles_cid; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_user_profiles_cid ON public.user_profiles USING btree (cid);


--
-- Name: uq_users_email_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_users_email_lower ON public.users USING btree (lower((email)::text)) WHERE (deleted_at IS NULL);


--
-- Name: uq_users_username_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_users_username_lower ON public.users USING btree (lower((username)::text)) WHERE (deleted_at IS NULL);


--
-- Name: uq_villages_parent_name; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_villages_parent_name ON public.legacy_villages USING btree (gewog_id, lower((name)::text));


--
-- Name: uq_volunteer_consent_current; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_volunteer_consent_current ON public.volunteer_consents USING btree (volunteer_user_id) WHERE ((status)::text = ANY ((ARRAY['PENDING'::character varying, 'REVISION_REQUIRED'::character varying, 'VERIFIED'::character varying])::text[]));


--
-- Name: uq_volunteer_terms_name_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_volunteer_terms_name_lower ON public.volunteer_terms USING btree (lower((name)::text));


--
-- Name: account_action_tokens account_action_tokens_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.account_action_tokens
    ADD CONSTRAINT account_action_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: administrative_area_coordinator_assignments administrative_area_coordinator_ass_administrative_area_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.administrative_area_coordinator_assignments
    ADD CONSTRAINT administrative_area_coordinator_ass_administrative_area_id_fkey FOREIGN KEY (administrative_area_id) REFERENCES public.locations(id) ON DELETE RESTRICT;


--
-- Name: administrative_area_coordinator_assignments administrative_area_coordinator_assi_source_application_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.administrative_area_coordinator_assignments
    ADD CONSTRAINT administrative_area_coordinator_assi_source_application_id_fkey FOREIGN KEY (source_application_id) REFERENCES public.coordinator_applications(id) ON DELETE RESTRICT;


--
-- Name: administrative_area_coordinator_assignments administrative_area_coordinator_assign_assigned_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.administrative_area_coordinator_assignments
    ADD CONSTRAINT administrative_area_coordinator_assign_assigned_by_user_id_fkey FOREIGN KEY (assigned_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: administrative_area_coordinator_assignments administrative_area_coordinator_assignments_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.administrative_area_coordinator_assignments
    ADD CONSTRAINT administrative_area_coordinator_assignments_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: announcement_attachments announcement_attachments_announcement_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_attachments
    ADD CONSTRAINT announcement_attachments_announcement_id_fkey FOREIGN KEY (announcement_id) REFERENCES public.announcements(id) ON DELETE CASCADE;


--
-- Name: announcement_attachments announcement_attachments_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_attachments
    ADD CONSTRAINT announcement_attachments_file_id_fkey FOREIGN KEY (file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: announcement_locations announcement_locations_announcement_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_locations
    ADD CONSTRAINT announcement_locations_announcement_id_fkey FOREIGN KEY (announcement_id) REFERENCES public.announcements(id) ON DELETE CASCADE;


--
-- Name: announcement_locations announcement_locations_location_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_locations
    ADD CONSTRAINT announcement_locations_location_id_fkey FOREIGN KEY (location_id) REFERENCES public.locations(id) ON DELETE RESTRICT;


--
-- Name: announcement_organizations announcement_organizations_announcement_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_organizations
    ADD CONSTRAINT announcement_organizations_announcement_id_fkey FOREIGN KEY (announcement_id) REFERENCES public.announcements(id) ON DELETE CASCADE;


--
-- Name: announcement_organizations announcement_organizations_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_organizations
    ADD CONSTRAINT announcement_organizations_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE RESTRICT;


--
-- Name: announcement_roles announcement_roles_announcement_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_roles
    ADD CONSTRAINT announcement_roles_announcement_id_fkey FOREIGN KEY (announcement_id) REFERENCES public.announcements(id) ON DELETE CASCADE;


--
-- Name: announcement_roles announcement_roles_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcement_roles
    ADD CONSTRAINT announcement_roles_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id) ON DELETE RESTRICT;


--
-- Name: announcements announcements_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcements
    ADD CONSTRAINT announcements_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: announcements announcements_updated_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.announcements
    ADD CONSTRAINT announcements_updated_by_user_id_fkey FOREIGN KEY (updated_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: legacy_audit_logs audit_logs_actor_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_audit_logs
    ADD CONSTRAINT audit_logs_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: audit_logs audit_logs_actor_user_id_fkey1; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_actor_user_id_fkey1 FOREIGN KEY (actor_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: auth_sessions auth_sessions_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.auth_sessions
    ADD CONSTRAINT auth_sessions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: coordinator_application_actions coordinator_application_actions_actor_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coordinator_application_actions
    ADD CONSTRAINT coordinator_application_actions_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: coordinator_application_actions coordinator_application_actions_application_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coordinator_application_actions
    ADD CONSTRAINT coordinator_application_actions_application_id_fkey FOREIGN KEY (application_id) REFERENCES public.coordinator_applications(id) ON DELETE RESTRICT;


--
-- Name: coordinator_applications coordinator_applications_administrative_area_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coordinator_applications
    ADD CONSTRAINT coordinator_applications_administrative_area_id_fkey FOREIGN KEY (administrative_area_id) REFERENCES public.locations(id) ON DELETE RESTRICT;


--
-- Name: coordinator_applications coordinator_applications_applicant_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coordinator_applications
    ADD CONSTRAINT coordinator_applications_applicant_user_id_fkey FOREIGN KEY (applicant_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: coordinator_applications coordinator_applications_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coordinator_applications
    ADD CONSTRAINT coordinator_applications_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE RESTRICT;


--
-- Name: coordinator_applications coordinator_applications_organization_registration_request_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coordinator_applications
    ADD CONSTRAINT coordinator_applications_organization_registration_request_fkey FOREIGN KEY (organization_registration_request_id) REFERENCES public.organization_registration_requests(id) ON DELETE RESTRICT;


--
-- Name: coordinator_applications coordinator_applications_psea_certificate_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coordinator_applications
    ADD CONSTRAINT coordinator_applications_psea_certificate_file_id_fkey FOREIGN KEY (psea_certificate_file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: coordinator_applications coordinator_applications_reviewed_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coordinator_applications
    ADD CONSTRAINT coordinator_applications_reviewed_by_user_id_fkey FOREIGN KEY (reviewed_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: coordinator_applications coordinator_applications_supporting_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.coordinator_applications
    ADD CONSTRAINT coordinator_applications_supporting_file_id_fkey FOREIGN KEY (supporting_file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: email_jobs email_jobs_recipient_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_jobs
    ADD CONSTRAINT email_jobs_recipient_user_id_fkey FOREIGN KEY (recipient_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: email_jobs email_jobs_workflow_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_jobs
    ADD CONSTRAINT email_jobs_workflow_event_id_fkey FOREIGN KEY (workflow_event_id) REFERENCES public.workflow_events(id) ON DELETE RESTRICT;


--
-- Name: email_verifications email_verifications_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_verifications
    ADD CONSTRAINT email_verifications_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: event_approval_actions event_approval_actions_actor_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_approval_actions
    ADD CONSTRAINT event_approval_actions_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: event_approval_actions event_approval_actions_approval_request_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_approval_actions
    ADD CONSTRAINT event_approval_actions_approval_request_id_fkey FOREIGN KEY (approval_request_id) REFERENCES public.event_approval_requests(id) ON DELETE CASCADE;


--
-- Name: event_approval_requests event_approval_requests_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_approval_requests
    ADD CONSTRAINT event_approval_requests_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_approval_requests event_approval_requests_reviewed_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_approval_requests
    ADD CONSTRAINT event_approval_requests_reviewed_by_user_id_fkey FOREIGN KEY (reviewed_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: event_approval_requests event_approval_requests_submitted_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_approval_requests
    ADD CONSTRAINT event_approval_requests_submitted_by_user_id_fkey FOREIGN KEY (submitted_by_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: event_dzongkhags event_dzongkhags_dzongkhag_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_dzongkhags
    ADD CONSTRAINT event_dzongkhags_dzongkhag_id_fkey FOREIGN KEY (dzongkhag_id) REFERENCES public.locations(id) ON DELETE RESTRICT;


--
-- Name: event_dzongkhags event_dzongkhags_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_dzongkhags
    ADD CONSTRAINT event_dzongkhags_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_feedback event_feedback_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_feedback
    ADD CONSTRAINT event_feedback_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_feedback event_feedback_volunteer_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_feedback
    ADD CONSTRAINT event_feedback_volunteer_user_id_fkey FOREIGN KEY (volunteer_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: event_files event_files_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_files
    ADD CONSTRAINT event_files_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_files event_files_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_files
    ADD CONSTRAINT event_files_file_id_fkey FOREIGN KEY (file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: event_files event_files_uploaded_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_files
    ADD CONSTRAINT event_files_uploaded_by_user_id_fkey FOREIGN KEY (uploaded_by_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: event_focus_areas event_focus_areas_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_focus_areas
    ADD CONSTRAINT event_focus_areas_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_focus_areas event_focus_areas_focus_area_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_focus_areas
    ADD CONSTRAINT event_focus_areas_focus_area_id_fkey FOREIGN KEY (focus_area_id) REFERENCES public.focus_areas(id) ON DELETE RESTRICT;


--
-- Name: event_gnh_pillars event_gnh_pillars_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_gnh_pillars
    ADD CONSTRAINT event_gnh_pillars_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_gnh_pillars event_gnh_pillars_gnh_pillar_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_gnh_pillars
    ADD CONSTRAINT event_gnh_pillars_gnh_pillar_id_fkey FOREIGN KEY (gnh_pillar_id) REFERENCES public.gnh_pillars(id) ON DELETE RESTRICT;


--
-- Name: event_organizations event_organizations_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_organizations
    ADD CONSTRAINT event_organizations_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_organizations event_organizations_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_organizations
    ADD CONSTRAINT event_organizations_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE RESTRICT;


--
-- Name: event_registrations event_registrations_attendance_updated_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_registrations
    ADD CONSTRAINT event_registrations_attendance_updated_by_user_id_fkey FOREIGN KEY (attendance_updated_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: event_registrations event_registrations_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_registrations
    ADD CONSTRAINT event_registrations_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_registrations event_registrations_volunteer_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_registrations
    ADD CONSTRAINT event_registrations_volunteer_user_id_fkey FOREIGN KEY (volunteer_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: event_report_files event_report_files_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_report_files
    ADD CONSTRAINT event_report_files_file_id_fkey FOREIGN KEY (file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: event_report_files event_report_files_report_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_report_files
    ADD CONSTRAINT event_report_files_report_id_fkey FOREIGN KEY (report_id) REFERENCES public.event_reports(id) ON DELETE CASCADE;


--
-- Name: event_report_files event_report_files_uploaded_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_report_files
    ADD CONSTRAINT event_report_files_uploaded_by_user_id_fkey FOREIGN KEY (uploaded_by_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: event_reports event_reports_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_reports
    ADD CONSTRAINT event_reports_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_reports event_reports_submitted_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_reports
    ADD CONSTRAINT event_reports_submitted_by_user_id_fkey FOREIGN KEY (submitted_by_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: event_required_skills event_required_skills_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_required_skills
    ADD CONSTRAINT event_required_skills_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_required_skills event_required_skills_skill_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_required_skills
    ADD CONSTRAINT event_required_skills_skill_id_fkey FOREIGN KEY (skill_id) REFERENCES public.skills(id) ON DELETE RESTRICT;


--
-- Name: event_saved_events event_saved_events_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_saved_events
    ADD CONSTRAINT event_saved_events_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_saved_events event_saved_events_volunteer_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_saved_events
    ADD CONSTRAINT event_saved_events_volunteer_user_id_fkey FOREIGN KEY (volunteer_user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: event_sdgs event_sdgs_event_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_sdgs
    ADD CONSTRAINT event_sdgs_event_id_fkey FOREIGN KEY (event_id) REFERENCES public.events(id) ON DELETE CASCADE;


--
-- Name: event_sdgs event_sdgs_sdg_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_sdgs
    ADD CONSTRAINT event_sdgs_sdg_id_fkey FOREIGN KEY (sdg_id) REFERENCES public.sdgs(id) ON DELETE RESTRICT;


--
-- Name: events events_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.events
    ADD CONSTRAINT events_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: events events_event_type_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.events
    ADD CONSTRAINT events_event_type_id_fkey FOREIGN KEY (event_type_id) REFERENCES public.event_types(id) ON DELETE RESTRICT;


--
-- Name: file_upload_sessions file_upload_sessions_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.file_upload_sessions
    ADD CONSTRAINT file_upload_sessions_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: file_upload_sessions file_upload_sessions_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.file_upload_sessions
    ADD CONSTRAINT file_upload_sessions_file_id_fkey FOREIGN KEY (file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: files files_uploaded_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.files
    ADD CONSTRAINT files_uploaded_by_user_id_fkey FOREIGN KEY (uploaded_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: events fk_events_banner_file_id_files; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.events
    ADD CONSTRAINT fk_events_banner_file_id_files FOREIGN KEY (banner_file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: locations fk_locations_parent_country; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT fk_locations_parent_country FOREIGN KEY (parent_id, country_id) REFERENCES public.locations(id, country_id) ON DELETE RESTRICT;


--
-- Name: locations fk_locations_type_country; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT fk_locations_type_country FOREIGN KEY (location_type_id, country_id) REFERENCES public.location_types(id, country_id) ON DELETE RESTRICT;


--
-- Name: organization_registration_requests fk_org_requests_location_country; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_requests
    ADD CONSTRAINT fk_org_requests_location_country FOREIGN KEY (location_id, country_id) REFERENCES public.locations(id, country_id) ON DELETE RESTRICT;


--
-- Name: organization_registration_requests fk_organization_registration_requests_country; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_requests
    ADD CONSTRAINT fk_organization_registration_requests_country FOREIGN KEY (country_id) REFERENCES public.countries(id) ON DELETE RESTRICT;


--
-- Name: organizations fk_organizations_country; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organizations
    ADD CONSTRAINT fk_organizations_country FOREIGN KEY (country_id) REFERENCES public.countries(id) ON DELETE RESTRICT;


--
-- Name: organizations fk_organizations_location_country; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organizations
    ADD CONSTRAINT fk_organizations_location_country FOREIGN KEY (location_id, country_id) REFERENCES public.locations(id, country_id) ON DELETE RESTRICT;


--
-- Name: user_profiles fk_user_profiles_avatar_file; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_profiles
    ADD CONSTRAINT fk_user_profiles_avatar_file FOREIGN KEY (profile_image_file_id) REFERENCES public.files(id) ON DELETE SET NULL;


--
-- Name: user_profiles fk_user_profiles_country; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_profiles
    ADD CONSTRAINT fk_user_profiles_country FOREIGN KEY (country_id) REFERENCES public.countries(id) ON DELETE RESTRICT;


--
-- Name: user_profiles fk_user_profiles_location_country; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_profiles
    ADD CONSTRAINT fk_user_profiles_location_country FOREIGN KEY (location_id, country_id) REFERENCES public.locations(id, country_id) ON DELETE RESTRICT;


--
-- Name: user_profiles fk_user_profiles_qualification; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_profiles
    ADD CONSTRAINT fk_user_profiles_qualification FOREIGN KEY (qualification_id) REFERENCES public.qualifications(id) ON DELETE RESTRICT;


--
-- Name: users fk_users_deleted_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT fk_users_deleted_by FOREIGN KEY (deleted_by_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: volunteer_profiles fk_volunteer_profiles_term; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_profiles
    ADD CONSTRAINT fk_volunteer_profiles_term FOREIGN KEY (volunteer_term_id) REFERENCES public.volunteer_terms(id) ON DELETE RESTRICT;


--
-- Name: legacy_gewogs gewogs_dzongkhag_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_gewogs
    ADD CONSTRAINT gewogs_dzongkhag_id_fkey FOREIGN KEY (dzongkhag_id) REFERENCES public.legacy_dzongkhags(id) ON DELETE RESTRICT;


--
-- Name: location_type_parent_rules location_type_parent_rules_child_type_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.location_type_parent_rules
    ADD CONSTRAINT location_type_parent_rules_child_type_id_fkey FOREIGN KEY (child_type_id) REFERENCES public.location_types(id) ON DELETE RESTRICT;


--
-- Name: location_type_parent_rules location_type_parent_rules_parent_type_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.location_type_parent_rules
    ADD CONSTRAINT location_type_parent_rules_parent_type_id_fkey FOREIGN KEY (parent_type_id) REFERENCES public.location_types(id) ON DELETE RESTRICT;


--
-- Name: location_types location_types_country_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.location_types
    ADD CONSTRAINT location_types_country_id_fkey FOREIGN KEY (country_id) REFERENCES public.countries(id) ON DELETE RESTRICT;


--
-- Name: locations locations_country_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT locations_country_id_fkey FOREIGN KEY (country_id) REFERENCES public.countries(id) ON DELETE RESTRICT;


--
-- Name: notification_preferences notification_preferences_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_preferences
    ADD CONSTRAINT notification_preferences_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: notification_receipts notification_receipts_email_job_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_receipts
    ADD CONSTRAINT notification_receipts_email_job_id_fkey FOREIGN KEY (email_job_id) REFERENCES public.email_jobs(id) ON DELETE SET NULL;


--
-- Name: notification_receipts notification_receipts_message_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_receipts
    ADD CONSTRAINT notification_receipts_message_id_fkey FOREIGN KEY (message_id) REFERENCES public.notification_messages(id) ON DELETE CASCADE;


--
-- Name: notification_receipts notification_receipts_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notification_receipts
    ADD CONSTRAINT notification_receipts_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: organization_coordinator_assignments organization_coordinator_assignments_assigned_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_coordinator_assignments
    ADD CONSTRAINT organization_coordinator_assignments_assigned_by_user_id_fkey FOREIGN KEY (assigned_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: organization_coordinator_assignments organization_coordinator_assignments_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_coordinator_assignments
    ADD CONSTRAINT organization_coordinator_assignments_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE RESTRICT;


--
-- Name: organization_coordinator_assignments organization_coordinator_assignments_source_application_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_coordinator_assignments
    ADD CONSTRAINT organization_coordinator_assignments_source_application_id_fkey FOREIGN KEY (source_application_id) REFERENCES public.coordinator_applications(id) ON DELETE RESTRICT;


--
-- Name: organization_coordinator_assignments organization_coordinator_assignments_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_coordinator_assignments
    ADD CONSTRAINT organization_coordinator_assignments_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: organization_memberships organization_memberships_approved_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_memberships
    ADD CONSTRAINT organization_memberships_approved_by_user_id_fkey FOREIGN KEY (approved_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: organization_memberships organization_memberships_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_memberships
    ADD CONSTRAINT organization_memberships_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE RESTRICT;


--
-- Name: organization_memberships organization_memberships_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_memberships
    ADD CONSTRAINT organization_memberships_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: organization_registration_request_actions organization_registration_request_actions_actor_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_request_actions
    ADD CONSTRAINT organization_registration_request_actions_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: organization_registration_request_actions organization_registration_request_actions_request_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_request_actions
    ADD CONSTRAINT organization_registration_request_actions_request_id_fkey FOREIGN KEY (request_id) REFERENCES public.organization_registration_requests(id) ON DELETE RESTRICT;


--
-- Name: organization_registration_requests organization_registration_request_approved_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_requests
    ADD CONSTRAINT organization_registration_request_approved_organization_id_fkey FOREIGN KEY (approved_organization_id) REFERENCES public.organizations(id) ON DELETE RESTRICT;


--
-- Name: organization_registration_requests organization_registration_requests_applicant_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_requests
    ADD CONSTRAINT organization_registration_requests_applicant_user_id_fkey FOREIGN KEY (applicant_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: organization_registration_requests organization_registration_requests_location_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_requests
    ADD CONSTRAINT organization_registration_requests_location_id_fkey FOREIGN KEY (location_id) REFERENCES public.locations(id) ON DELETE RESTRICT;


--
-- Name: organization_registration_requests organization_registration_requests_organization_type_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_requests
    ADD CONSTRAINT organization_registration_requests_organization_type_id_fkey FOREIGN KEY (organization_type_id) REFERENCES public.organization_types(id) ON DELETE RESTRICT;


--
-- Name: organization_registration_requests organization_registration_requests_reviewed_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_requests
    ADD CONSTRAINT organization_registration_requests_reviewed_by_user_id_fkey FOREIGN KEY (reviewed_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: organization_registration_requests organization_registration_requests_supporting_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organization_registration_requests
    ADD CONSTRAINT organization_registration_requests_supporting_file_id_fkey FOREIGN KEY (supporting_file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: organizations organizations_approved_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organizations
    ADD CONSTRAINT organizations_approved_by_user_id_fkey FOREIGN KEY (approved_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: organizations organizations_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organizations
    ADD CONSTRAINT organizations_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: organizations organizations_location_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organizations
    ADD CONSTRAINT organizations_location_id_fkey FOREIGN KEY (location_id) REFERENCES public.locations(id) ON DELETE RESTRICT;


--
-- Name: organizations organizations_organization_type_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organizations
    ADD CONSTRAINT organizations_organization_type_id_fkey FOREIGN KEY (organization_type_id) REFERENCES public.organization_types(id) ON DELETE RESTRICT;


--
-- Name: program_progress_report_files program_progress_report_files_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_progress_report_files
    ADD CONSTRAINT program_progress_report_files_file_id_fkey FOREIGN KEY (file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: program_progress_report_files program_progress_report_files_report_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_progress_report_files
    ADD CONSTRAINT program_progress_report_files_report_id_fkey FOREIGN KEY (report_id) REFERENCES public.program_progress_reports(id) ON DELETE CASCADE;


--
-- Name: program_progress_report_files program_progress_report_files_uploaded_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_progress_report_files
    ADD CONSTRAINT program_progress_report_files_uploaded_by_user_id_fkey FOREIGN KEY (uploaded_by_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: program_progress_reports program_progress_reports_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_progress_reports
    ADD CONSTRAINT program_progress_reports_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: program_progress_reports program_progress_reports_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_progress_reports
    ADD CONSTRAINT program_progress_reports_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE RESTRICT;


--
-- Name: program_progress_reports program_progress_reports_submitted_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_progress_reports
    ADD CONSTRAINT program_progress_reports_submitted_by_user_id_fkey FOREIGN KEY (submitted_by_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: program_progress_reports program_progress_reports_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_progress_reports
    ADD CONSTRAINT program_progress_reports_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.program_report_templates(id) ON DELETE RESTRICT;


--
-- Name: program_report_templates program_report_templates_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_report_templates
    ADD CONSTRAINT program_report_templates_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: program_report_templates program_report_templates_docx_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_report_templates
    ADD CONSTRAINT program_report_templates_docx_file_id_fkey FOREIGN KEY (docx_file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: program_report_templates program_report_templates_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_report_templates
    ADD CONSTRAINT program_report_templates_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE RESTRICT;


--
-- Name: program_report_templates program_report_templates_published_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.program_report_templates
    ADD CONSTRAINT program_report_templates_published_by_user_id_fkey FOREIGN KEY (published_by_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: recognition_levels recognition_levels_badge_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.recognition_levels
    ADD CONSTRAINT recognition_levels_badge_file_id_fkey FOREIGN KEY (badge_file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: recognition_rules recognition_rules_recognition_level_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.recognition_rules
    ADD CONSTRAINT recognition_rules_recognition_level_id_fkey FOREIGN KEY (recognition_level_id) REFERENCES public.recognition_levels(id) ON DELETE RESTRICT;


--
-- Name: resource_attachments resource_attachments_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_attachments
    ADD CONSTRAINT resource_attachments_file_id_fkey FOREIGN KEY (file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: resource_attachments resource_attachments_resource_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_attachments
    ADD CONSTRAINT resource_attachments_resource_id_fkey FOREIGN KEY (resource_id) REFERENCES public.resources(id) ON DELETE CASCADE;


--
-- Name: resource_roles resource_roles_resource_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_roles
    ADD CONSTRAINT resource_roles_resource_id_fkey FOREIGN KEY (resource_id) REFERENCES public.resources(id) ON DELETE CASCADE;


--
-- Name: resource_roles resource_roles_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_roles
    ADD CONSTRAINT resource_roles_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id) ON DELETE RESTRICT;


--
-- Name: resources resources_created_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resources
    ADD CONSTRAINT resources_created_by_user_id_fkey FOREIGN KEY (created_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: resources resources_resource_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resources
    ADD CONSTRAINT resources_resource_category_id_fkey FOREIGN KEY (resource_category_id) REFERENCES public.resource_categories(id) ON DELETE RESTRICT;


--
-- Name: resources resources_updated_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resources
    ADD CONSTRAINT resources_updated_by_user_id_fkey FOREIGN KEY (updated_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: role_permissions role_permissions_permission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_permission_id_fkey FOREIGN KEY (permission_id) REFERENCES public.permissions(id) ON DELETE CASCADE;


--
-- Name: role_permissions role_permissions_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id) ON DELETE CASCADE;


--
-- Name: testimonial_status_events testimonial_status_events_actor_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.testimonial_status_events
    ADD CONSTRAINT testimonial_status_events_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: testimonial_status_events testimonial_status_events_testimonial_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.testimonial_status_events
    ADD CONSTRAINT testimonial_status_events_testimonial_id_fkey FOREIGN KEY (testimonial_id) REFERENCES public.testimonials(id) ON DELETE CASCADE;


--
-- Name: testimonials testimonials_status_changed_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.testimonials
    ADD CONSTRAINT testimonials_status_changed_by_user_id_fkey FOREIGN KEY (status_changed_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: testimonials testimonials_submitter_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.testimonials
    ADD CONSTRAINT testimonials_submitter_user_id_fkey FOREIGN KEY (submitter_user_id) REFERENCES public.users(id) ON DELETE RESTRICT;


--
-- Name: user_profiles user_profiles_location_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_profiles
    ADD CONSTRAINT user_profiles_location_id_fkey FOREIGN KEY (location_id) REFERENCES public.locations(id) ON DELETE RESTRICT;


--
-- Name: user_profiles user_profiles_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_profiles
    ADD CONSTRAINT user_profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: user_roles user_roles_assigned_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT user_roles_assigned_by_user_id_fkey FOREIGN KEY (assigned_by_user_id) REFERENCES public.users(id);


--
-- Name: user_roles user_roles_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT user_roles_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id);


--
-- Name: user_roles user_roles_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT user_roles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: legacy_villages villages_gewog_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_villages
    ADD CONSTRAINT villages_gewog_id_fkey FOREIGN KEY (gewog_id) REFERENCES public.legacy_gewogs(id) ON DELETE RESTRICT;


--
-- Name: volunteer_consent_actions volunteer_consent_actions_actor_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_consent_actions
    ADD CONSTRAINT volunteer_consent_actions_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: volunteer_consent_actions volunteer_consent_actions_consent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_consent_actions
    ADD CONSTRAINT volunteer_consent_actions_consent_id_fkey FOREIGN KEY (consent_id) REFERENCES public.volunteer_consents(id) ON DELETE RESTRICT;


--
-- Name: volunteer_consent_actions volunteer_consent_actions_document_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_consent_actions
    ADD CONSTRAINT volunteer_consent_actions_document_file_id_fkey FOREIGN KEY (document_file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: volunteer_consents volunteer_consents_document_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_consents
    ADD CONSTRAINT volunteer_consents_document_file_id_fkey FOREIGN KEY (document_file_id) REFERENCES public.files(id) ON DELETE RESTRICT;


--
-- Name: volunteer_consents volunteer_consents_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_consents
    ADD CONSTRAINT volunteer_consents_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE RESTRICT;


--
-- Name: volunteer_consents volunteer_consents_reviewed_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_consents
    ADD CONSTRAINT volunteer_consents_reviewed_by_user_id_fkey FOREIGN KEY (reviewed_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: volunteer_consents volunteer_consents_volunteer_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_consents
    ADD CONSTRAINT volunteer_consents_volunteer_user_id_fkey FOREIGN KEY (volunteer_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: volunteer_profiles volunteer_profiles_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.volunteer_profiles
    ADD CONSTRAINT volunteer_profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: workflow_events workflow_events_recipient_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.workflow_events
    ADD CONSTRAINT workflow_events_recipient_user_id_fkey FOREIGN KEY (recipient_user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- PostgreSQL database dump complete
--

\unrestrict e6M3F0r8hlO1yxIeAQRCYo2kOkYYHSEGfgryngBeB2uYYN95j77a9o4Pbivvb2K

