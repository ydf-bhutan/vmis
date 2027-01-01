"""Download source snapshots for review, never during application startup/seeding."""

from pathlib import Path

import httpx

TMP = Path("tmp/location-sources")
TMP.mkdir(parents=True, exist_ok=True)

with httpx.Client(follow_redirects=True, timeout=60) as client:
    for name, url in [
        ("yearbook-2025.pdf", "https://nsb.gov.bt/download/14525/"),
        (
            "yearbook-2023.pdf",
            "https://www.nsb.gov.bt/wp-content/uploads/dlm_uploads/2023/10/SYB-2023.pdf",
        ),
    ]:
        try:
            response = client.get(url)
            response.raise_for_status()
            if not response.content.startswith(b"%PDF"):
                print(name, "was not a PDF")
                continue
            TMP.joinpath(name).write_bytes(response.content)
            print(name, "downloaded", len(response.content), "bytes")
        except httpx.HTTPError as exc:
            print(name, type(exc).__name__)
