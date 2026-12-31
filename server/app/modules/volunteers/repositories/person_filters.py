"""Shared, permission-aware filters for scoped people discovery."""

from fastapi import HTTPException
from sqlalchemy import and_, case, exists, extract, func, or_, select

from app.modules.events.models import Event
from app.modules.portfolio_records.models import PortfolioRecord
from app.modules.service_hours.models import ServiceHourRecord
from app.modules.service_hours.services.admin_credit import counts_toward_hours
from app.modules.users.models import User, UserProfile


def validate_person_filters(actor, *, min_age, max_age, min_hours, max_hours):
    if min_hours is not None or max_hours is not None:
        actor.require("hours.read_others")
    if min_hours is not None and max_hours is not None and min_hours > max_hours:
        raise HTTPException(422, "Minimum hours cannot exceed maximum hours")
    if min_age is not None and max_age is not None and min_age > max_age:
        raise HTTPException(422, "Minimum age cannot exceed maximum age")


def profile_age(birth, today):
    before_birthday = or_(
        extract("month", birth) > today.month,
        and_(extract("month", birth) == today.month, extract("day", birth) > today.day),
    )
    return today.year - extract("year", birth) - case((before_birthday, 1), else_=0)


def approved_skill_exists(skill_id):
    return exists(
        select(PortfolioRecord.id).where(
            PortfolioRecord.user_id == User.id,
            PortfolioRecord.kind == "SKILL",
            PortfolioRecord.status == "APPROVED",
            PortfolioRecord.skill_id == skill_id,
        )
    ).correlate(User)


def verified_participation_hours():
    return (
        select(func.sum(ServiceHourRecord.hours))
        .join(Event, Event.id == ServiceHourRecord.event_id)
        .where(
            ServiceHourRecord.volunteer_user_id == User.id,
            ServiceHourRecord.status == "VERIFIED",
            counts_toward_hours(ServiceHourRecord.volunteer_user_id, Event.start_at),
        )
        .correlate(User)
        .scalar_subquery()
    )


def apply_person_filters(
    statement,
    *,
    today,
    qualification_id=None,
    skill_id=None,
    min_age=None,
    max_age=None,
    min_hours=None,
    max_hours=None,
    hours_expression=None,
):
    if qualification_id is not None:
        statement = statement.where(UserProfile.qualification_id == qualification_id)
    if min_age is not None or max_age is not None:
        age = profile_age(UserProfile.date_of_birth, today)
        if min_age is not None:
            statement = statement.where(age >= min_age)
        if max_age is not None:
            statement = statement.where(age <= max_age)
    if skill_id is not None:
        statement = statement.where(approved_skill_exists(skill_id))
    if min_hours is not None or max_hours is not None:
        hours = (
            hours_expression
            if hours_expression is not None
            else func.coalesce(verified_participation_hours(), 0)
        )
        if min_hours is not None:
            statement = statement.where(hours >= min_hours)
        if max_hours is not None:
            statement = statement.where(hours <= max_hours)
    return statement
