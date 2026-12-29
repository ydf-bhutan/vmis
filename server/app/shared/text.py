import re

CONTROLS = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def single_line(value: str) -> str:
    """Replace tabs, line breaks and other control characters with single spaces."""
    return " ".join(CONTROLS.sub(" ", value).split())
