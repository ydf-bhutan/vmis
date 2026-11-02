import re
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
    "span",
    "font",
}
VOID_TAGS = {"br"}
DROP_CONTENT_TAGS = {"script", "style", "iframe", "object", "svg", "math"}


def _safe_color(value: str | None) -> str | None:
    if not value:
        return None
    color = value.strip().lower()
    if re.fullmatch(r"#[0-9a-f]{3}(?:[0-9a-f]{3})?", color):
        return color
    match = re.fullmatch(
        r"rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)", color
    )
    if match:
        values = [int(part) for part in match.groups()]
        if all(part <= 255 for part in values):
            return "#" + "".join(f"{part:02x}" for part in values)
    return None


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
        if tag in {"span", "font"}:
            declarations = {
                name.strip(): value.strip()
                for declaration in (style or "").lower().split(";")
                if ":" in declaration
                for name, value in [declaration.split(":", 1)]
            }
            color = _safe_color(
                next((value for key, value in attrs if key.lower() == "color"), None)
                if tag == "font"
                else declarations.get("color")
            )
            highlight = _safe_color(declarations.get("background-color"))
            if tag == "font" and color:
                rendered = f' color="{color}"'
            elif tag == "span" and (color or highlight):
                safe_style = "".join(
                    part
                    for part in (
                        f"color:{color};" if color else "",
                        f"background-color:{highlight};" if highlight else "",
                    )
                )
                rendered = f' style="{safe_style}"'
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
        block_tags = frozenset({"br", "p", "div", "h1", "h2", "h3", "li", "blockquote"})

        def handle_starttag(
            self, tag: str, attrs: list[tuple[str, str | None]]
        ) -> None:
            if tag in self.block_tags:
                self.content += " "

        def handle_endtag(self, tag: str) -> None:
            if tag in self.block_tags:
                self.content += " "

        def handle_data(self, data: str) -> None:
            self.content += data

    parser = Text()
    parser.feed(value)
    return parser.content.strip()
