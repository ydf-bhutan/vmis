"""Fixed choices and limits of the Knowledge Base."""

from enum import StrEnum

FILE_PURPOSE = "KNOWLEDGE_DOCUMENT"
MARKDOWN = "text/markdown"
PDF = "application/pdf"
# Corrected text of a file. Never the type of an upload.
CORRECTION = "text/vnd.vmis.correction"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_FILE_BYTES = 20 * 1024**2
MAX_ARTICLE_CHARACTERS = 200_000
# About 300 full pages, the longest PDF that is read.
MAX_CORRECTION_CHARACTERS = 1_000_000


class Category(StrEnum):
    ABOUT = "ABOUT"
    POLICIES = "POLICIES"
    PROCEDURES = "PROCEDURES"
    PROGRAMMES = "PROGRAMMES"
    OTHER = "OTHER"


CATEGORY_NAMES = {
    Category.ABOUT: "About YDF and Y-VIA",
    Category.POLICIES: "Policies",
    Category.PROCEDURES: "Procedures and guidelines",
    Category.PROGRAMMES: "Programmes and events",
    Category.OTHER: "Other",
}


class Kind(StrEnum):
    FILE = "FILE"
    ARTICLE = "ARTICLE"


class DocumentStatus(StrEnum):
    """Whether Vimo may use a document. Reading progress belongs to its versions."""

    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class VersionStatus(StrEnum):
    PROCESSING = "PROCESSING"
    READY = "READY"
    FAILED = "FAILED"


class ListStatus(StrEnum):
    """What the page shows: the document's status combined with its newest version."""

    PROCESSING = "PROCESSING"
    READY_TO_REVIEW = "READY_TO_REVIEW"
    NEEDS_ATTENTION = "NEEDS_ATTENTION"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class ListFilter(StrEnum):
    """What the page can be filtered by. A document can match more than one."""

    PROCESSING = "PROCESSING"
    READY_TO_REVIEW = "READY_TO_REVIEW"
    NEEDS_ATTENTION = "NEEDS_ATTENTION"
    REVIEW_DUE = "REVIEW_DUE"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class JobKind(StrEnum):
    # Read a version and split it into sections.
    PROCESS = "PROCESS"
    # Make the search index match what is published for a document.
    INDEX = "INDEX"


class JobStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    DONE = "DONE"
    FAILED = "FAILED"


# Heading of the section that lists the headings of a document.
CONTENTS = "Contents of this document"
