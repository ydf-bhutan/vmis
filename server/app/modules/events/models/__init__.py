from app.modules.events.models.approval import EventApprovalAction, EventApprovalRequest
from app.modules.events.models.audience import (
    EventAudienceUser,
    EventDzongkhag,
    EventOrganization,
)
from app.modules.events.models.certificate import (
    EventCertificate,
    EventCertificateDocument,
    EventCertificateRecipient,
    EventCertificateRequest,
)
from app.modules.events.models.certificate_template import (
    EventCertificateTemplateAsset,
    EventCertificateTemplateVersion,
)
from app.modules.events.models.classification import (
    EventFocusArea,
    EventGnhPillar,
    EventRequiredSkill,
    EventSdg,
)
from app.modules.events.models.event import Event
from app.modules.events.models.feedback import EventFeedback
from app.modules.events.models.file import EventFile
from app.modules.events.models.registration import EventRegistration, EventSaved
from app.modules.events.models.report import (
    EventReport,
    EventReportAction,
    EventReportFile,
)
from app.modules.events.models.session import (
    EventSession,
    EventSessionAttendance,
    EventSessionFile,
)
from app.modules.events.models.settings import EventSettings

__all__ = [
    "Event",
    "EventApprovalAction",
    "EventApprovalRequest",
    "EventAudienceUser",
    "EventCertificate",
    "EventCertificateDocument",
    "EventCertificateRecipient",
    "EventCertificateRequest",
    "EventCertificateTemplateAsset",
    "EventCertificateTemplateVersion",
    "EventDzongkhag",
    "EventFeedback",
    "EventFile",
    "EventFocusArea",
    "EventGnhPillar",
    "EventOrganization",
    "EventRegistration",
    "EventReport",
    "EventReportAction",
    "EventReportFile",
    "EventRequiredSkill",
    "EventSaved",
    "EventSdg",
    "EventSession",
    "EventSessionAttendance",
    "EventSessionFile",
    "EventSettings",
]
