import re

from app.modules.announcements.services.sanitizer import visible_text

EVENT_DESCRIPTION_WORD_LIMIT = 10_000


EVENT_VENUE_WORD_LIMIT = 255


EVENT_REPORT_WORD_LIMIT = 10_000


EVENT_CANCELLATION_REASON_WORD_LIMIT = 400


EVENT_RICH_TEXT_MARKUP_LIMIT = 500_000


EVENT_FEEDBACK_OPTION_CHARACTER_LIMIT = 2000


EVENT_FEEDBACK_QUESTION_CHARACTER_LIMIT = 3000


EVENT_FEEDBACK_SHORT_ANSWER_CHARACTER_LIMIT = 8000


EVENT_FEEDBACK_PARAGRAPH_CHARACTER_LIMIT = 30000


EVENT_FEEDBACK_QUESTION_WORD_LIMIT = 30


EVENT_FEEDBACK_OPTION_WORD_LIMIT = 20


EVENT_FEEDBACK_SHORT_ANSWER_WORD_LIMIT = 80


EVENT_FEEDBACK_PARAGRAPH_WORD_LIMIT = 300


EVENT_FEEDBACK_COMMENT_WORD_LIMIT = 300


CERTIFICATE_PARTICIPATION_WORD_LIMIT = 250


def feedback_word_count(value: str) -> int:
    return len(value.split())


def visible_word_count(value: str) -> int:
    with_block_separators = re.sub(
        r"</?(?:p|div|li|h[1-6]|ul|ol|blockquote|br)\b[^>]*>",
        " ",
        value,
        flags=re.IGNORECASE,
    )
    return len(visible_text(with_block_separators).split())
