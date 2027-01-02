"""Show a reply while it is written, without showing what has not been checked.

A reply built on documents or reports is released sentence by sentence, or line by line
in lists and tables. Each part is checked first, so an invented figure, address or link
never reaches the user, and nobody waits for the whole reply. A part that fails is
replaced by the line of the source it was about, and the reply goes on.
"""

import re
from collections.abc import Callable, Sequence

from app.modules.assistant.agent.context import AgentContext
from app.modules.assistant.services.evidence import Evidence
from app.modules.assistant.services.knowledge_answer import (
    LINK,
    NOT_FOUND,
    OPENING,
    OWN_SOURCE,
    OWN_SOURCE_REMARK,
    ROW_NUMBER,
    closest_line,
    quoted,
    source_list,
    supported,
    told_earlier,
    unsupported_figures,
    without_unknown_links,
)
from app.modules.assistant.services.knowledge_evidence import split_lines

UNSURE = (
    "I can't confirm the rest of this in VMIS, so I'll stop here. You can ask YDF "
    "staff about it."
)
LEFT_OUT = "I left out a detail that I couldn't confirm in the source."
# Lines shown in place of details that were left out.
MAX_ADDED = 2
# A full stop also ends "Nu." and "1."; the next word has to start a sentence.
SENTENCE_END = re.compile(r"[.!?][\"')\]*_]*\s+(?=[\"'(\[*_]*[A-Z])")
LIST_NUMBER = re.compile(r"\s*\d+")
LIST_ITEM = re.compile(r"\s*(?:[-*•]|\d{1,2}[.)])\s+")
# A longer line would replace one sentence by a whole paragraph.
MAX_INSERTED = 300
# From a "[" that may still become a link, up to the end of what has arrived.
OPEN_LINK = re.compile(r"!?\[[^\]\n]*(?:\](?:\([^)\n]*)?)?$")


# The same for a picture, which a reply never shows.
ANY_LINK = re.compile(r"!?" + LINK.pattern)


def _next_part(text: str) -> int:
    """Where the first complete sentence or line ends, or 0 when none is complete."""
    end = text.find("\n") + 1
    line = text[:end] if end else text
    if line.lstrip().startswith("|"):
        return end
    for match in SENTENCE_END.finditer(line):
        before = line[: match.start()]
        words = before.rsplit(None, 1)
        if not (
            LIST_NUMBER.fullmatch(before)
            or (words and words[-1] == "Nu")
            # Do not stop inside bold text or a link.
            or before.count("**") % 2
            or OPEN_LINK.search(line[: match.end()])
        ):
            return match.end()
    return end


class CheckedText:
    """Release text in complete parts, until one of them fails its check."""

    def __init__(self, check: Callable[[str], str | None]):
        # Returns the part as it may be shown, or None when it may not be.
        self._check = check
        self._waiting = ""
        self._space = ""
        self.shown = ""
        self.failed = False

    def add(self, text: str) -> str:
        self._waiting += text
        shown = ""
        while end := _next_part(self._waiting):
            part, self._waiting = self._waiting[:end], self._waiting[end:]
            shown += self._release(part)
        return shown

    def finish(self) -> str:
        part, self._waiting = self._waiting, ""
        return self._release(part)

    def _release(self, part: str) -> str:
        if self.failed or not part:
            return ""
        checked = self._check(part)
        if checked is None:
            self.failed = True
            return ""
        text = self._space + checked
        kept = text.rstrip()
        # Spaces wait for the next part, so that a reply never ends with them.
        self._space = text[len(kept) :]
        if not self.shown:
            kept = kept.lstrip()
            self._space = self._space if kept else ""
        self.shown += kept
        return kept


class RowNumbers:
    """Recognise a first column that only counts the rows of a table."""

    def __init__(self) -> None:
        self._last = 0

    def removed_from(self, part: str) -> str:
        row = ROW_NUMBER.match(part)
        if row and int(row[1]) == self._last + 1:
            self._last += 1
            return part[row.end() :]
        if not part.lstrip().startswith("|"):
            self._last = 0
        return part


class DraftReply(CheckedText):
    """A reply written without a lookup, after the Knowledge Base had nothing."""

    def __init__(self, evidence: Sequence[str]):
        rows = RowNumbers()

        def check(part: str) -> str | None:
            if supported(rows.removed_from(part), evidence) is None:
                return None
            return without_unknown_links(part, evidence)

        super().__init__(check)

    def ending(self) -> str:
        if not self.failed:
            return ""
        return f"\n\n{UNSURE}" if self.shown else NOT_FOUND


class LiveReply:
    """The rules for one reply, which depend on what its lookups return."""

    def __init__(
        self,
        evidence: Evidence,
        context: AgentContext | None,
        report_sources: Callable[[], dict[str, str]],
    ):
        self._evidence = evidence
        self._context = context
        self._report_sources = report_sources
        self._text = CheckedText(self._check)
        self._held = ""
        self._rows = RowNumbers()
        self._in_own_sources = False
        self._inserted: set[str] = set()
        # A detail was left out, and no line of a source could replace it.
        self._left_out = False
        self.shown = ""

    def _nothing_found(self) -> bool:
        return (
            self._context is not None
            and not self._evidence.passages
            and self._evidence.knowledge_missed
            and self._context.knowledge_misses == self._context.tool_calls
        )

    def _check(self, part: str) -> str:
        if self._evidence.reporting_attempted:
            sources = self._report_sources()
            part = ANY_LINK.sub(
                lambda match: (
                    f"[{sources[match[2]]}]({match[2]})"
                    if match[2] in sources
                    else match[1]
                ),
                part,
            )
        if self._evidence.passages and self._context is not None:
            return self._from_documents(part, self._context)
        return part

    def _from_documents(self, part: str, context: AgentContext) -> str:
        if self._is_own_source(part):
            return ""
        part = OWN_SOURCE_REMARK.sub("", part)
        if not self._text.shown and (opening := OPENING.match(part.lstrip())):
            rest = part.lstrip()[opening.end() :]
            part = rest[0].upper() + rest[1:]
        known = [*context.returned, context.question]
        if supported(self._rows.removed_from(part), known) is not None:
            return without_unknown_links(part, known)
        return self._replacement(part)

    def _is_own_source(self, part: str) -> bool:
        """Only VMIS names the sources; the list below such a line goes as well."""
        if OWN_SOURCE.match(part):
            self._in_own_sources = True
        elif part.strip() and not LIST_ITEM.match(part):
            self._in_own_sources = False
        return self._in_own_sources

    def _replacement(self, part: str) -> str:
        """What the source says instead of a detail that it does not contain."""
        lines = [*self._lines(quotes=True), *self._lines()]
        if part.lstrip().startswith("|") or not (line := closest_line(part, lines)):
            # An introduction such as "Here are 4 projects:" is no loss.
            self._left_out |= not part.rstrip(" *\n").endswith(":")
            return ""
        if line in self._inserted or line in self._text.shown:
            return ""
        self._inserted.add(line)
        lead = LIST_ITEM.match(part)
        space = part[len(part.rstrip()) :]
        return f"{lead[0] if lead else ''}{line}{space}"

    def _lines(self, *, quotes: bool = False) -> list[str]:
        """Short lines of the sources, or only the ones that hold the answer."""
        return [
            line.text.removeprefix("- ")
            for passage in self._evidence.passages
            for line in split_lines(passage.quote if quotes else passage.text)
            if not line.header and len(line.text) <= MAX_INSERTED
        ]

    def _about_left_out(self) -> str:
        """The lines with figures that the reply does not have yet."""
        missing = [
            line
            for line in dict.fromkeys(self._lines(quotes=True))
            if unsupported_figures(line, [self.shown])
        ][:MAX_ADDED]
        if not missing:
            return LEFT_OUT
        return "The source says:\n\n" + "\n".join(f"- {line}" for line in missing)

    def add(self, text: str) -> str:
        """What can be shown now."""
        self._held += text
        # Another lookup may still find it. Otherwise this text is not used.
        if self._nothing_found():
            return ""
        text, self._held = self._held, ""
        if self._evidence.passages or self._evidence.reporting_attempted:
            return self._show(self._text.add(text))
        return self._show(self._text.finish() + text)

    def finish(self) -> str:
        """The last part, with the sources and links the reply must have."""
        if self._nothing_found():
            assert self._context is not None
            # The user may have given the answer earlier in this chat.
            ending = (
                told_earlier(self._held, self._context.told, self._context.question)
                or NOT_FOUND
            )
            return self._show(f"\n\n{ending}" if self.shown else ending)
        last = self._show(self._text.add(self._held) + self._text.finish())
        self._held = ""
        if self._evidence.reporting_attempted and self.shown:
            last += self._show(self._missing_report_links())
        passages = self._evidence.passages
        if passages:
            parts = [source_list(passages)]
            if not self._text.shown:
                parts.insert(0, quoted(passages))
            elif self._left_out:
                parts.insert(0, self._about_left_out())
            before = "\n\n" if self.shown else ""
            last += self._show(before + "\n\n".join(parts))
        about_reports = self._evidence.reporting_attempted and not passages
        if self._context is not None and self.shown and not about_reports:
            last += self._show(self._context.missing_guide_links(self.shown))
        return last

    def _missing_report_links(self) -> str:
        sources = self._report_sources()
        required = self._evidence.required_report_sources
        missing = [
            href
            for href in sources
            if href in required and f"]({href})" not in self.shown
        ]
        linked = any(f"]({href})" in self.shown for href in sources)
        if sources and not missing and not linked:
            missing = [next(iter(sources))]
        return "".join(f"\n\n[{sources[href]}]({href})" for href in missing)

    def _show(self, text: str) -> str:
        self.shown += text
        return text
