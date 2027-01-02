"""Minimal, model-facing views of domain records.

Projections drop contact details, file URLs, meeting links and internal reviewer
fields. Record IDs stay available to the model for follow-up tool calls only.
"""

from typing import Any

from app.modules.assistant.tools.common import clip, link, local_time
from app.modules.events.schemas.event import EventRead
from app.modules.events.schemas.participation import (
    EventMyParticipationRead,
    EventOpportunityRead,
    EventVolunteerDetailRead,
)


def volunteer_event_link(event_id) -> dict[str, str]:
    return link("Open event", f"/dashboard/volunteer-events/{event_id}")


def managed_event_link(event_id) -> dict[str, str]:
    return link("Open event", f"/dashboard/events/{event_id}")


def places(capacity: int | None, registered: int) -> str:
    if capacity is None:
        return f"{registered} registered, no capacity limit"
    return f"{registered} of {capacity} places taken"


def opportunity(item: EventOpportunityRead) -> dict[str, Any]:
    if item.current_user_registered:
        your_status = "registered"
    elif item.current_user_waitlisted:
        your_status = "waitlisted"
    else:
        your_status = "not registered"
    return {
        "event_id": item.id,
        "title": item.title,
        "type": item.event_type_name,
        "summary": clip(item.description, 200),
        "starts": local_time(item.start_at, item.timezone_name),
        "ends": local_time(item.end_at, item.timezone_name),
        "registration_closes": local_time(
            item.registration_closes_at, item.timezone_name
        ),
        "format": item.participation_format,
        "venue": item.venue_name,
        "places": places(item.capacity, item.registered_count),
        "status": item.status,
        "your_status": your_status,
        "saved": item.is_saved,
        "open_to_you": item.audience_matches,
        "link": volunteer_event_link(item.id),
    }


def can_give_feedback(item: EventVolunteerDetailRead) -> bool:
    return (
        item.status in {"COMPLETED", "ARCHIVED"}
        and item.current_user_registration_status == "REGISTERED"
        and item.current_user_attendance_status == "PRESENT"
        and not item.current_user_attendance_review_required
        and item.current_user_feedback is None
    )


def volunteer_event(item: EventVolunteerDetailRead) -> dict[str, Any]:
    return {
        "event_id": item.id,
        "title": item.title,
        "type": item.event_type_name,
        "description": clip(item.description, 1200),
        "starts": local_time(item.start_at, item.timezone_name),
        "ends": local_time(item.end_at, item.timezone_name),
        "sessions": [
            {
                "date": session.session_date,
                "starts": local_time(session.start_at, item.timezone_name),
                "ends": local_time(session.end_at, item.timezone_name),
                "service_hours": session.service_hours,
            }
            for session in item.sessions[:10]
        ],
        "service_hours": item.service_hours,
        "registration_closes": local_time(
            item.registration_closes_at, item.timezone_name
        ),
        "format": item.participation_format,
        "venue": item.venue_name,
        "meeting_platform": item.meeting_platform_name or item.meeting_platform,
        "places": places(item.capacity, item.registered_count),
        "status": item.status,
        "age_range": [item.min_age, item.max_age],
        "allowed_gender": item.allowed_gender,
        "allowance": (
            {"amount": item.allowance_amount, "basis": item.allowance_payment_basis}
            if item.allowance_provided
            else None
        ),
        "required_skills": [entry.name for entry in item.required_skills],
        "focus_areas": [entry.name for entry in item.focus_areas],
        "sdgs": [entry.name for entry in item.sdgs],
        "you": {
            "registration": item.current_user_registration_status,
            "waitlist_position": item.current_user_waitlist_position,
            "open_to_you": item.current_user_audience_matches,
            "on_event_team": item.current_user_on_event_team,
            "attendance": item.current_user_attendance_status,
            "attendance_under_review": item.current_user_attendance_review_required,
            "has_certificate": item.current_user_has_certificate,
            "feedback_submitted": item.current_user_feedback is not None,
        },
        "feedback_questions": (
            [
                {
                    "question": question.prompt,
                    "type": question.response_type,
                    "required": question.required,
                    "options": question.options or None,
                    "rating_max": (
                        question.rating_max
                        if question.response_type == "RATING"
                        else None
                    ),
                }
                for question in item.feedback_questions
            ]
            if can_give_feedback(item)
            else None
        ),
        "link": volunteer_event_link(item.id),
    }


def participation(item: EventMyParticipationRead) -> dict[str, Any]:
    return {
        "event_id": item.event_id,
        "title": item.event_title,
        "type": item.event_type_name,
        "registration": item.registration_status,
        "starts": local_time(item.event_start_at, item.timezone_name),
        "ends": local_time(item.event_end_at, item.timezone_name),
        "venue": item.venue_name,
        "event_status": item.event_status,
        "attendance": item.attendance_status,
        "attendance_under_review": item.attendance_review_required,
        "checked_in": local_time(item.check_in_at, item.timezone_name),
        "checked_out": local_time(item.check_out_at, item.timezone_name),
        "feedback_submitted": item.feedback is not None,
        "link": volunteer_event_link(item.event_id),
    }


def managed_event(item: EventRead) -> dict[str, Any]:
    return {
        "event_id": item.id,
        "title": item.title,
        "type": item.event_type_name,
        "status": item.status,
        "approval": item.approval_status,
        "starts": local_time(item.start_at, item.timezone_name),
        "ends": local_time(item.end_at, item.timezone_name),
        "venue": item.venue_name,
        "format": item.participation_format,
        "places": places(item.capacity, item.registered_count),
        "attended": item.participated_count,
        "link": managed_event_link(item.id),
    }
