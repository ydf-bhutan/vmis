from app.modules.announcements.services.sanitizer import sanitize_html
from app.modules.events.models import Event
from app.modules.events.schemas import EventFeedbackQuestion, EventFileRead, EventRead
from app.modules.events.services.event_status import event_status


def rich_text(value: str | None) -> str | None:
    return sanitize_html(value) if value else None


def event_read(
    event: Event,
    *,
    registered_count: int = 0,
    withdrawn_count: int = 0,
    participated_count: int = 0,
    absent_count: int = 0,
    attendance_review_count: int = 0,
    creator_credit_eligible: bool | None = None,
    creator_earns_hours: bool | None = None,
    gender_counts: dict[str, int] | None = None,
    present_gender_counts: dict[str, int] | None = None,
    feedback_questions_locked: bool = False,
    has_protected_history: bool | None = None,
    can_co_manage: bool = False,
) -> EventRead:
    gender_counts = gender_counts or {}
    present_gender_counts = present_gender_counts or {}
    status = event_status(event, registered_count)
    publication_approvals = [
        request
        for request in event.approval_requests
        if request.request_type == "PUBLICATION"
    ]
    approval = (
        sorted(publication_approvals, key=lambda row: row.submitted_at)[-1:]
        if publication_approvals
        else []
    )

    return EventRead.model_validate(
        {
            "id": event.id,
            "has_protected_history": has_protected_history,
            "can_co_manage": can_co_manage,
            "title": event.title,
            "description": rich_text(event.description),
            "event_type_id": event.event_type_id,
            "event_type_name": event.event_type.name,
            "created_by_user_id": event.created_by_user_id,
            "start_at": event.start_at,
            "end_at": event.end_at,
            "service_hours": event.service_hours,
            "sessions": [
                {
                    "id": session.id,
                    "session_order": session.session_order,
                    "session_date": session.session_date,
                    "start_at": session.start_at,
                    "end_at": session.end_at,
                    "service_hours": session.service_hours,
                }
                for session in event.sessions
            ],
            "registration_closes_at": event.registration_closes_at,
            "participation_format": event.participation_format,
            "venue_name": rich_text(event.venue_name or event.address),
            "meeting_platform": event.meeting_platform,
            "meeting_platform_name": event.meeting_platform_name,
            "meeting_link": event.meeting_link,
            "capacity": event.capacity,
            "registered_count": registered_count,
            "withdrawn_count": withdrawn_count,
            "participated_count": participated_count,
            "absent_count": absent_count,
            "attendance_review_count": attendance_review_count,
            "creator_credit_eligible": creator_credit_eligible,
            "creator_earns_hours": creator_earns_hours,
            "female_count": gender_counts.get("FEMALE", 0),
            "male_count": gender_counts.get("MALE", 0),
            "other_count": gender_counts.get("OTHER", 0),
            "unspecified_gender_count": gender_counts.get("UNSPECIFIED", 0),
            "present_female_count": present_gender_counts.get("FEMALE", 0),
            "present_male_count": present_gender_counts.get("MALE", 0),
            "present_other_count": present_gender_counts.get("OTHER", 0),
            "present_unspecified_gender_count": present_gender_counts.get(
                "UNSPECIFIED", 0
            ),
            "min_age": event.min_age,
            "max_age": event.max_age,
            "allowed_gender": event.allowed_gender,
            "allowance_provided": event.allowance_provided,
            "allowance_amount": event.allowance_amount,
            "allowance_payment_basis": event.allowance_payment_basis,
            "visibility_scope": event.visibility_scope,
            "audience_users": [
                {"id": link.user_id, "name": link.user.username}
                for link in event.audience_user_links
            ],
            "audience_organizations": [
                {
                    "id": link.organization.id,
                    "name": link.organization.name,
                    "logo_file_id": link.organization.logo_file_id,
                }
                for link in event.organization_links
            ],
            "audience_dzongkhags": [
                {"id": link.dzongkhag.id, "name": link.dzongkhag.name}
                for link in event.dzongkhag_links
            ],
            "status": status,
            "approval_status": event.approval_status,
            "approval_comment": approval[0].comment if approval else None,
            "change_request_pending": any(
                request.request_type == "CHANGE" and request.status == "PENDING"
                for request in event.approval_requests
            ),
            "registration_scheduled_closes_at": (
                event.registration_scheduled_closes_at
            ),
            "published_at": event.published_at,
            "completed_at": event.completed_at,
            "cancelled_at": event.cancelled_at,
            "cancellation_reason": event.cancellation_reason,
            "archived_at": event.archived_at,
            "created_at": event.created_at,
            "updated_at": event.updated_at,
            "required_skills": [
                {"id": link.skill.id, "name": link.skill.name}
                for link in event.skill_links
            ],
            "focus_areas": [
                {"id": link.focus_area.id, "name": link.focus_area.name}
                for link in event.focus_area_links
            ],
            "sdgs": [
                {"id": link.sdg.id, "name": link.sdg.name} for link in event.sdg_links
            ],
            "gnh_pillars": [
                {"id": link.gnh_pillar.id, "name": link.gnh_pillar.name}
                for link in event.gnh_pillar_links
            ],
            "attachments": [
                {
                    "id": link.file.id,
                    "original_filename": link.file.original_filename,
                    "mime_type": link.file.detected_mime_type or link.file.mime_type,
                    "size_bytes": link.file.size_bytes,
                }
                for link in event.file_links
                if link.file.deleted_at is None
            ],
            "banner_image": event_banner_read(event),
            "banner_theme": event.banner_theme,
            "timezone_name": event.timezone_name,
            "feedback_questions": [
                EventFeedbackQuestion.model_validate(question)
                for question in (event.feedback_questions or [])
            ],
            "feedback_questions_locked": feedback_questions_locked,
        }
    )


def event_banner_read(event: Event) -> EventFileRead | None:
    file = getattr(event, "banner_image_file", None)
    if file is None or file.deleted_at is not None:
        return None
    return EventFileRead(
        id=file.id,
        original_filename=file.original_filename,
        mime_type=file.detected_mime_type or file.mime_type,
        size_bytes=file.size_bytes,
    )
