"""Check a reply built on uploaded documents before the user sees it.

These rules do not depend on the model. When nothing was found the reply says so. Every
figure, web address and email address must appear in what VMIS returned, otherwise the
words of the source take the place of that sentence. A link VMIS did not return becomes
plain text, and only VMIS names the source.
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
# "1. First", "**2)** Second" and "### Step 3: Third" count the reply's own items.
LIST_NUMBER = re.compile(
    r"^[\s>#*_-]*(?:(?:step|part)\s+)?\d{1,2}[.):](?=[\s*_])",
    re.MULTILINE | re.IGNORECASE,
)
# The first cell of a table row that only counts the rows.
ROW_NUMBER = re.compile(r"^\s*\|[\s*#]*(\d{1,3})[\s*.)]*(?=\|)")
# A source the model wrote itself: a whole line, or a remark in brackets.
OWN_SOURCE = re.compile(r"^[\s>#*_-]*(?:sources?|references?)[\s*_]*:", re.IGNORECASE)
OWN_SOURCE_REMARK = re.compile(r"\s*[(\[]\s*sources?\s*:[^)\]\n]*[)\]]", re.IGNORECASE)
OPENING = re.compile(
    r"^(?:based on|according to|from) (?:(?:the|our|my|all) )?"
    r"(?:(?:available|provided|returned|retrieved|found|search|current|existing|"
    r"documented|vmis|knowledge base)\b[\w' -]{0,60}?)[,:]\s+(?=\S)",
    re.IGNORECASE,
)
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

SENTENCE = re.compile(r"(?:Nu\.|[^.!?\n]|[.!?](?=\S))+[.!?]*")
# Words that say nothing by themselves, for comparing a reply with what the user said.
PLAIN_WORDS = set(
    re.findall(
        r"\w+",
        "about according also and are as at been chat conversation earlier for from has "
        "have he her his i in is it its me mentioned message my of on our previously "
        "said she that the their there they this to told was we were which will with "
        "you your",
    )
)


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


def without_unknown_links(answer: str, evidence: Iterable[str]) -> str:
    known = "\n".join(evidence)
    return LINK.sub(
        lambda match: match[0] if match[2] and match[2] in known else match[1], answer
    )


def supported(text: str, evidence: Iterable[str]) -> str | None:
    """The text without unknown links, or None when it states a detail VMIS never gave."""
    evidence = list(evidence)
    text = without_unknown_links(text, evidence)
    if unsupported_figures(text, evidence) or unsupported_addresses(text, evidence):
        return None
    return text


def _words(text: str) -> dict[str, str]:
    """Names and longer words, by a start that plural and other forms share."""
    return {
        word.lower()[:5]: word
        for word in re.findall(r"[^\W\d_]+", text)
        if (len(word) > 3 or word[0].isupper()) and word.lower() not in PLAIN_WORDS
    }


def told_earlier(reply: str, told: Iterable[str], question: str) -> str:
    """The sentences that only repeat what the user said earlier in this chat.

    Every name, figure and longer word must be the user's own, and something must be new
    compared with the question. Their earlier questions do not count as facts.
    """
    said = [
        sentence
        for text in told
        for sentence in SENTENCE.findall(text)
        if not sentence.rstrip().endswith("?")
    ]
    known = _words(" ".join(said)).keys()
    asked = _words(question).keys()
    kept = []
    for sentence in SENTENCE.findall(reply):
        words = _words(sentence).keys()
        new = words - asked or _numbers(sentence) - _numbers(question)
        if new and words <= known and supported(sentence, said) == sentence:
            kept.append(sentence.strip())
    return " ".join(kept)


def _stems(text: str) -> set[str]:
    return {word.lower()[:5] for word in re.findall(r"[^\W\d_]{4,}", text)}


def closest_line(part: str, lines: Iterable[str]) -> str | None:
    """The line of a source that this part of a reply was about, if one clearly is."""
    words = _stems(part)
    best, most = None, 1
    for line in lines:
        shared = len(words & _stems(line))
        if shared > most and shared * 2 >= len(words) and NUMBER.search(line):
            best, most = line, shared
    return best


def source_list(passages: Sequence[Passage]) -> str:
    by_title: dict[str, list[Passage]] = {}
    for passage in passages:
        by_title.setdefault(passage.title, []).append(passage)
    names = []
    for title, used in by_title.items():
        found = list(dict.fromkeys(passage.source for passage in used))
        # The title alone adds nothing next to a section of the same document.
        found = [name for name in found if name != title] or found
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


def quoted(passages: Sequence[Passage]) -> str:
    parts = []
    for passage in passages[:MAX_SOURCES]:
        parts.append(f"From **{passage.title}**:\n\n{passage.quote}")
    return "\n\n".join(parts)
