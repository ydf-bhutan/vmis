from urllib.parse import urlencode


def source(label: str, path: str, values: dict | None = None) -> dict:
    query = urlencode(
        {key: value for key, value in (values or {}).items() if value is not None}
    )
    return {
        "label": label,
        "href": f"/dashboard/{path}" + (f"?{query}" if query else ""),
    }
