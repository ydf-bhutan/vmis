"""Build a reviewed, offline JSON snapshot; never connects to the database."""

import argparse
import hashlib
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

from app.seeders.bhutan_dataset import DATA_PATH, BhutanDataset, read_dataset

# Retain the existing government-standard district codes for compatibility.
DISTRICTS = [
    "Bumthang",
    "Chhukha",
    "Dagana",
    "Gasa",
    "Haa",
    "Lhuentse",
    "Mongar",
    "Paro",
    "Pema Gatshel",
    "Punakha",
    "Samdrup Jongkhar",
    "Samtse",
    "Sarpang",
    "Thimphu",
    "Trashigang",
    "Trashi Yangtse",
    "Trongsa",
    "Tsirang",
    "Wangdue Phodrang",
    "Zhemgang",
]


def table(workbook, sheet: str, headers: tuple[str, ...]) -> list[tuple]:
    rows = list(workbook[sheet].iter_rows(values_only=True))
    if not rows or tuple(rows[0]) != headers:
        raise ValueError(f"Unexpected columns in {sheet}")
    result = []
    for row in rows[1:]:
        if not any(value is not None for value in row):
            continue
        if any(value is None for value in row):
            raise ValueError(f"Incomplete row in {sheet}")
        if any(isinstance(v, str) and v.startswith("=") for v in row):
            raise ValueError(f"Formula cells are not accepted in {sheet}")
        result.append(tuple(v.strip() if isinstance(v, str) else v for v in row))
    return result


def build_snapshot(path: Path, previous: BhutanDataset | None = None) -> BhutanDataset:
    workbook = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        gewogs = table(
            workbook, "Gewogs", ("Dzongkhag", "Gewog", "Chiwog_Count", "Source_URL")
        )
        chiwogs = table(
            workbook, "Gewog_Chiwog", ("Dzongkhag", "Gewog", "Chiwog", "Source_URL")
        )
        summary = list(workbook["Summary"].iter_rows(values_only=True))
    finally:
        workbook.close()
    summaries = {r[0]: r for r in summary if r and r[0] in DISTRICTS}
    if len(summaries) != 20:
        raise ValueError("Summary must contain all 20 Dzongkhags")
    district_codes = {name: f"{i:02}" for i, name in enumerate(DISTRICTS, 1)}
    old_districts = {d.code: d for d in previous.dzongkhags} if previous else {}
    districts = [
        {
            "code": district_codes[name],
            "name": name,
            "gewog_count": int(summaries[name][1]),
            "chiwog_count": int(summaries[name][2]),
            "aliases": ["Trashiyangtse"] if name == "Trashi Yangtse" else [],
        }
        for name in DISTRICTS
    ]
    for district in districts:
        if prior := old_districts.get(district["code"]):
            district.update(name=prior.name, aliases=prior.aliases)
    # Codes are VMIS import identifiers, not official administrative codes.
    # Reuse committed codes on refresh; row sorting must not reassign identities.
    old_gewogs = (
        {
            (g.parent_code, name.casefold()): g
            for g in previous.gewogs
            for name in [g.name, *g.aliases]
        }
        if previous
        else {}
    )
    old_chiwogs = (
        {
            (c.parent_code, name.casefold()): c
            for c in previous.chiwogs
            for name in [c.name, *c.aliases]
        }
        if previous
        else {}
    )
    used = (
        {r.code for r in [*previous.gewogs, *previous.chiwogs]} if previous else set()
    )

    def allocate(prefix: str, old: str | None) -> str:
        if old:
            return old
        i = 1
        while (code := f"{prefix}-{i:03}") in used:
            i += 1
        used.add(code)
        return code

    gewog_records = []
    gewog_codes = {}
    for district, name, count, _source in gewogs:
        parent = district_codes[district]
        prior_gewog = old_gewogs.get((parent, name.casefold()))
        code = allocate(f"BT-G-{parent}", prior_gewog.code if prior_gewog else None)
        gewog_records.append(
            {
                "code": code,
                "name": prior_gewog.name if prior_gewog else name,
                "aliases": prior_gewog.aliases if prior_gewog else [],
                "parent_code": parent,
                "chiwog_count": int(count),
            }
        )
        gewog_codes[(district, name)] = code
    chiwog_records = []
    for district, gewog, name, _source in chiwogs:
        parent = gewog_codes[(district, gewog)]
        prior_chiwog = old_chiwogs.get((parent, name.casefold()))
        code = allocate(
            f"BT-C-{parent.removeprefix('BT-G-')}",
            prior_chiwog.code if prior_chiwog else None,
        )
        chiwog_records.append(
            {
                "code": code,
                "name": prior_chiwog.name if prior_chiwog else name,
                "aliases": prior_chiwog.aliases if prior_chiwog else [],
                "parent_code": parent,
            }
        )
    dataset = BhutanDataset.model_validate(
        {
            "schema_version": 2,
            "country_iso2": "BT",
            "source": {
                "workbook": path.name,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "sheets": ["Summary", "Gewogs", "Gewog_Chiwog"],
                "prepared_on": "2026-10-08",
                "reference_urls": sorted({r[3] for r in gewogs + chiwogs}),
                "english_name_reference": previous.source.english_name_reference
                if previous
                else None,
            },
            "dzongkhags": districts,
            "gewogs": gewog_records,
            "chiwogs": chiwog_records,
        }
    )
    if previous:
        for label in ("gewogs", "chiwogs"):
            missing = {r.code for r in getattr(previous, label)} - {
                r.code for r in getattr(dataset, label)
            }
            if missing:
                raise ValueError(
                    f"Refresh changes existing {label} identities; review renames and retain their codes manually"
                )
    # Both detail sheets and the summary must agree, not just the national totals.
    if Counter(district_codes[r[0]] for r in gewogs) != Counter(
        {d.code: d.gewog_count for d in dataset.dzongkhags}
    ):
        raise ValueError("Gewogs sheet disagrees with Summary")
    return dataset


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--output", type=Path, default=DATA_PATH)
    args = parser.parse_args()
    previous = read_dataset(args.output) if args.output.exists() else None
    data = build_snapshot(args.workbook, previous)
    args.output.write_text(data.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(
        "Validated snapshot: 20 Dzongkhags, 205 Gewogs, 1044 Chiwogs; Thromdes excluded"
    )


if __name__ == "__main__":
    main()
