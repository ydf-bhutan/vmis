"""Download source snapshots for review, never during application startup/seeding."""

import hashlib
import json
from pathlib import Path

import httpx

DATA = Path("app/seeders/data")
DATA.mkdir(parents=True, exist_ok=True)
TMP = Path("tmp/location-sources")
TMP.mkdir(parents=True, exist_ok=True)

with httpx.Client(follow_redirects=True, timeout=60) as client:
    url = "https://raw.githubusercontent.com/pycountry/pycountry/main/src/pycountry/databases/iso3166-1.json"
    response = client.get(url)
    response.raise_for_status()
    countries = [
        {
            "iso2": c["alpha_2"],
            "iso3": c["alpha_3"],
            "numeric_code": c["numeric"],
            "name": c["name"],
            "official_name": c.get("official_name"),
        }
        for c in response.json()["3166-1"]
    ]
    assert len(countries) == 249
    DATA.joinpath("countries.json").write_text(
        json.dumps(
            sorted(countries, key=lambda c: c["iso2"]), indent=2, ensure_ascii=False
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        "Country snapshot:",
        len(countries),
        "source SHA256:",
        hashlib.sha256(response.content).hexdigest(),
    )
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
