from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

ALLOWED_TAGS = {
    "p",
    "br",
    "h1",
    "h2",
    "h3",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "strike",
    "ul",
    "ol",
    "li",
    "blockquote",
    "a",
    "sub",
    "sup",
    "div",
}
VOID_TAGS = {"br"}
DROP_CONTENT_TAGS = {"script", "style", "iframe", "object", "svg", "math"}


class _Sanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.open_tags: list[str] = []
        self.drop_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in DROP_CONTENT_TAGS:
            self.drop_depth += 1
            return
        if self.drop_depth:
            return
        if tag not in ALLOWED_TAGS:
            return
        rendered = ""
        style = next((value for key, value in attrs if key.lower() == "style"), None)
        if style and tag in {"p", "div", "h1", "h2", "h3"}:
            normalized = style.replace(" ", "").lower().rstrip(";")
            if normalized in {
                "text-align:left",
                "text-align:center",
                "text-align:right",
                "text-align:justify",
            }:
                rendered = f' style="{normalized}"'
        if tag == "a":
            href = next((value for key, value in attrs if key.lower() == "href"), None)
            if href:
                parsed = urlparse(href.strip())
                if parsed.scheme.lower() in {"http", "https", "mailto"}:
                    rendered += (
                        f' href="{escape(href.strip(), quote=True)}"'
                        ' target="_blank" rel="noopener noreferrer"'
                    )
        self.out.append(f"<{tag}{rendered}>")
        if tag not in VOID_TAGS:
            self.open_tags.append(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in DROP_CONTENT_TAGS and self.drop_depth:
            self.drop_depth -= 1
            return
        if self.drop_depth:
            return
        if tag in self.open_tags:
            while self.open_tags:
                current = self.open_tags.pop()
                self.out.append(f"</{current}>")
                if current == tag:
                    break

    def handle_data(self, data: str) -> None:
        if not self.drop_depth:
            self.out.append(escape(data))

    def close(self) -> None:
        super().close()
        while self.open_tags:
            self.out.append(f"</{self.open_tags.pop()}>")


def sanitize_html(value: str) -> str:
    parser = _Sanitizer()
    parser.feed(value)
    parser.close()
    return "".join(parser.out).strip()


def visible_text(value: str) -> str:
    class Text(HTMLParser):
        content = ""

        def handle_data(self, data: str) -> None:
            self.content += data

    parser = Text()
    parser.feed(value)
    return parser.content.strip()
