from sqlalchemy import and_, exists, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.services.scope import (
    area_descendants,
    organization_scope,
    role_exists,
)
from app.modules.files.models import File
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.models import Organization
from app.modules.organizations.models import OrganizationMembership as Membership
from app.modules.portfolio_records.models import (
    AchievementCategory,
    PortfolioRecordAction,
)
from app.modules.portfolio_records.models import PortfolioRecord as Record
from app.modules.portfolio_records.schemas import RecordActionRead, RecordRead
from app.modules.skills.models import Skill
from app.modules.users.models import User, UserProfile


def coordinator_subject(user_id):
    return or_(
        *(
            role_exists(user_id, code)
            for code in (
                "CLUSTER_COORDINATOR",
                "DZONGKHAG_COORDINATOR",
            )
        )
    )


def scoped_records(actor: WorkflowActor, *, read_only: bool = False):
    """Live primary affiliation first, then current area; coordinators need admin review."""
    primary = exists(
        select(Membership.id).where(
            Membership.user_id == Record.user_id,
            Membership.status == "ACTIVE",
            Membership.is_primary.is_(True),
            Membership.organization_id.in_(
                organization_scope(actor.user_id, read_only=read_only)
            ),
        )
    )
    areas = area_descendants(actor.user_id, read_only=read_only)
    area_affiliation = exists(
        select(Membership.id)
        .join(Organization, Organization.id == Membership.organization_id)
        .where(
            Membership.user_id == Record.user_id,
            Membership.status == "ACTIVE",
            Membership.is_primary.is_(True),
            Organization.status == "ACTIVE",
            Organization.location_id.in_(areas),
        )
    )
    personal_area = exists(
        select(UserProfile.user_id).where(
            UserProfile.user_id == Record.user_id, UserProfile.location_id.in_(areas)
        )
    )
    return and_(
        Record.user_id != actor.user_id,
        ~coordinator_subject(Record.user_id),
        (
            primary
            & Record.review_destination.in_(["COORDINATOR", "ORGANIZATION_COORDINATOR"])
        )
        | (
            (area_affiliation | personal_area)
            & Record.review_destination.in_(["COORDINATOR", "AREA_COORDINATOR"])
        ),
    )


def access_scope(
    actor: WorkflowActor, *, review: bool = False, read_only: bool = False
):
    if (
        f"portfolio_records.{'review_all' if review else 'read_all'}"
        in actor.permissions
    ):
        return Record.user_id != actor.user_id if review else literal(True)
    permission = f"portfolio_records.{'review_scoped' if review else 'read_scoped'}"
    actor.require(permission)
    return scoped_records(actor, read_only=read_only and not review)


def visible(actor: WorkflowActor, *, owner: bool):
    return (
        select(Record)
        .join(User, User.id == Record.user_id)
        .where(
            User.deleted_at.is_(None),
            Record.user_id == actor.user_id
            if owner
            else access_scope(actor, read_only=True),
        )
    )


async def read_rows(
    db: AsyncSession, rows: list[Record], actor: WorkflowActor, *, detail: bool = False
) -> list[RecordRead]:
    if not rows:
        return []
    metadata = (
        await db.execute(
            select(
                Record.id,
                User.username,
                User.email,
                UserProfile.first_name,
                UserProfile.middle_name,
                UserProfile.last_name,
                UserProfile.profile_image_file_id,
                Skill.name,
                AchievementCategory.name,
                File.original_filename,
            )
            .join(User, User.id == Record.user_id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .outerjoin(Skill, Skill.id == Record.skill_id)
            .outerjoin(
                AchievementCategory, AchievementCategory.id == Record.category_id
            )
            .join(File, File.id == Record.document_file_id)
            .where(Record.id.in_([r.id for r in rows]))
        )
    ).all()
    labels = {item[0]: item for item in metadata}
    reviewable = set()
    if actor.permissions & {
        "portfolio_records.review_all",
        "portfolio_records.review_scoped",
    }:
        reviewable = set(
            await db.scalars(
                select(Record.id).where(
                    Record.id.in_([r.id for r in rows]),
                    access_scope(actor, review=True),
                )
            )
        )
    result = []
    for row in rows:
        (
            _,
            username,
            email,
            first,
            middle,
            last,
            avatar_id,
            skill,
            category,
            filename,
        ) = labels[row.id]
        item = RecordRead.model_validate(row).model_copy(
            update={
                "applicant_name": " ".join(p for p in (first, middle, last) if p)
                or username,
                "applicant_email": email,
                "applicant_avatar_file_id": avatar_id,
                "skill_name": skill,
                "category_name": category,
                "document_name": filename,
                "can_review": row.status == "PENDING" and row.id in reviewable,
            }
        )
        if detail:
            actions = await db.scalars(
                select(PortfolioRecordAction)
                .where(PortfolioRecordAction.record_id == row.id)
                .order_by(
                    PortfolioRecordAction.created_at.desc(),
                    PortfolioRecordAction.id.desc(),
                )
            )
            item.actions = [RecordActionRead.model_validate(a) for a in actions]
        result.append(item)
    return result
