"""Check a reply built on uploaded documents before the user sees it.

Three rules do not depend on the model. When nothing was found the reply says so. Every
figure, web address and email address must appear in what VMIS returned, otherwise the
reply quotes the source. A link VMIS did not return becomes plain text.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

NOT_FOUND = (
    "I couldn't find that in the Knowledge Base, so I don't want to guess. You can ask "
    "it in other words, or ask YDF staff."
)
MAX_SOURCES = 3
NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]*)[^)]*\)")
ADDRESS = re.compile(
    r"(?:https?://|www\.)[^\s)>\]]+|[\w.+-]+@[\w-]+\.[\w.-]+", re.IGNORECASE
)
LIST_NUMBER = re.compile(r"^\s*\d+[.)]\s", re.MULTILINE)
SMALL_NUMBERS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen twenty"
)
WORDS = {word: str(value) for value, word in enumerate(SMALL_NUMBERS.split(" "))} | {
    word: str(value)
    for word, value in {
        "thirty": 30,
        "forty": 40,
        "fifty": 50,
        "sixty": 60,
        "seventy": 70,
        "eighty": 80,
        "ninety": 90,
        "hundred": 100,
        "thousand": 1000,
    }.items()
}


@dataclass(frozen=True)
class Passage:
    """One section of a document that holds the answer, with the lines that state it."""

    title: str
    section: str
    pages: str
    text: str
    quote: str

    @property
    def source(self) -> str:
        parts = [self.title, self.section]
        if self.pages:
            parts.append(self.pages)
        return ", ".join(part for part in parts if part)


def page_label(start: int | None, end: int | None) -> str:
    if start is None:
        return ""
    return f"page {start}" if end in (None, start) else f"pages {start} to {end}"


def _numbers(text: str) -> set[str]:
    found = set()
    for number in NUMBER.findall(text):
        # 1,650 and 1650 are the same amount.
        plain = re.sub(r",(?=\d{3}(?:\D|$))", "", number)
        found.add(re.sub(r"^0+(?=\d)", "", plain))
    return found


def unsupported_figures(answer: str, evidence: Iterable[str]) -> set[str]:
    """Figures in the answer that appear nowhere in what VMIS returned."""
    known: set[str] = set()
    for text in evidence:
        known |= _numbers(text)
        known |= {
            WORDS[word] for word in re.findall(r"[a-z]+", text.lower()) if word in WORDS
        }
    written = ADDRESS.sub("", LINK.sub(r"\1", answer))
    return _numbers(LIST_NUMBER.sub("", written)) - known


def unsupported_addresses(answer: str, evidence: Iterable[str]) -> set[str]:
    """Web and email addresses that VMIS did not return."""
    known = "\n".join(evidence).lower()
    found = {item.rstrip(".,;:*_").lower() for item in ADDRESS.findall(answer)}
    return {item for item in found if item not in known}


def _without_unknown_links(answer: str, evidence: Iterable[str]) -> str:
    known = "\n".join(evidence)
    return LINK.sub(
        lambda match: match[0] if match[2] and match[2] in known else match[1], answer
    )


def checked_draft(answer: str, evidence: Iterable[str]) -> str:
    """A reply written without a search may not contain details VMIS never gave."""
    evidence = list(evidence)
    text = _without_unknown_links(answer, evidence)
    if unsupported_figures(text, evidence) or unsupported_addresses(text, evidence):
        return NOT_FOUND
    return text


def _sources(passages: Sequence[Passage]) -> str:
    by_title: dict[str, list[Passage]] = {}
    for passage in passages:
        by_title.setdefault(passage.title, []).append(passage)
    names = []
    for title, used in by_title.items():
        found = list(dict.fromkeys(passage.source for passage in used))
        if len(found) > 2:
            # An answer from all over a document: its title and pages say enough.
            pages = [int(page) for item in used for page in NUMBER.findall(item.pages)]
            label = page_label(min(pages), max(pages)) if pages else ""
            found = [", ".join(filter(None, (title, label)))]
        names.extend(found)
    names = names[:MAX_SOURCES]
    if len(names) == 1:
        return f"**Source:** {names[0]}"
    return "**Sources:**\n\n" + "\n".join(f"- {name}" for name in names)


def _quoted(passages: Sequence[Passage]) -> str:
    parts = []
    for passage in passages[:MAX_SOURCES]:
        parts.append(f"{passage.title} says:\n\n{passage.quote}")
    return "\n\n".join(parts)


def checked_reply(
    answer: str, passages: Sequence[Passage], evidence: Iterable[str]
) -> str:
    """The reply with its sources, or the source's own words if it adds a detail."""
    evidence = list(evidence)
    text = _without_unknown_links(answer.strip(), evidence)
    if (
        not text
        or unsupported_figures(text, evidence)
        or unsupported_addresses(text, evidence)
    ):
        text = _quoted(passages)
    return f"{text}\n\n{_sources(passages)}"
