"""Workbook fidelity, identity stability and pre-write hierarchy validation."""

from collections import Counter
from copy import deepcopy

import pytest
from openpyxl import Workbook, load_workbook
from pydantic import ValidationError

from app.seeders.bhutan_dataset import BhutanDataset, read_dataset
from scripts.import_bhutan_workbook import build_snapshot


@pytest.fixture
def workbook_path(tmp_path):
    data = read_dataset()
    districts = {d.code: next(iter(d.aliases), d.name) for d in data.dzongkhags}
    gewogs = {g.code: g for g in data.gewogs}
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Summary"
    summary.append(["Dzongkhag", "Gewogs", "Chiwogs", "Ignored urban reference"])
    for district in data.dzongkhags:
        summary.append(
            [
                districts[district.code],
                district.gewog_count,
                district.chiwog_count,
                "Ignored",
            ]
        )
    gewog_sheet = workbook.create_sheet("Gewogs")
    gewog_sheet.append(["Dzongkhag", "Gewog", "Chiwog_Count", "Source_URL"])
    for gewog in data.gewogs:
        gewog_sheet.append(
            [
                districts[gewog.parent_code],
                next(iter(gewog.aliases), gewog.name),
                gewog.chiwog_count,
                data.source.reference_urls[0],
            ]
        )
    chiwog_sheet = workbook.create_sheet("Gewog_Chiwog")
    chiwog_sheet.append(["Dzongkhag", "Gewog", "Chiwog", "Source_URL"])
    for chiwog in data.chiwogs:
        gewog = gewogs[chiwog.parent_code]
        chiwog_sheet.append(
            [
                districts[gewog.parent_code],
                next(iter(gewog.aliases), gewog.name),
                next(iter(chiwog.aliases), chiwog.name),
                data.source.reference_urls[0],
            ]
        )
    # Contents of excluded sheets must never enter the rural snapshot.
    workbook.create_sheet("Thromdes").append(["Not a rural location"])
    path = tmp_path / "Bhutan.xlsx"
    workbook.save(path)
    return path


def test_snapshot_has_complete_rural_hierarchy():
    data = read_dataset()
    assert (len(data.dzongkhags), len(data.gewogs), len(data.chiwogs)) == (
        20,
        205,
        1044,
    )
    counts = Counter(c.parent_code for c in data.chiwogs)
    assert all(counts[g.code] == g.chiwog_count for g in data.gewogs)
    assert data.chiwogs[0].name == "Nangisphel Zangling Zhabjethang"
    district = next(d for d in data.dzongkhags if d.code == "16")
    assert district.name == "Trashiyangtse"
    assert district.aliases == ["Trashi Yangtse"]


@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "orphan_gewog",
        "orphan_chiwog",
        "duplicate_name",
        "duplicate_code",
        "wrong_count",
        "wrong_parent",
    ],
)
def test_invalid_snapshot_rejected(change):
    data = deepcopy(read_dataset().model_dump())
    match change:
        case "missing":
            data["chiwogs"].pop()
        case "orphan_gewog":
            data["gewogs"][0]["parent_code"] = "missing"
        case "orphan_chiwog":
            data["chiwogs"][0]["parent_code"] = "missing"
        case "duplicate_name":
            data["chiwogs"][1]["name"] = data["chiwogs"][0]["name"].upper()
        case "duplicate_code":
            data["chiwogs"][0]["code"] = data["gewogs"][0]["code"]
        case "wrong_count":
            data["gewogs"][0]["chiwog_count"] += 1
        case "wrong_parent":
            data["chiwogs"][0]["parent_code"] = data["gewogs"][-1]["code"]
    with pytest.raises(ValidationError):
        BhutanDataset.model_validate(data)


def test_import_preserves_every_name_parent_and_summary(workbook_path):
    old = read_dataset()
    new = build_snapshot(workbook_path, old)
    for level in ("dzongkhags", "gewogs", "chiwogs"):
        assert getattr(new, level) == getattr(old, level)
    assert new.source.sheets == ["Summary", "Gewogs", "Gewog_Chiwog"]
    assert new.source.english_name_reference == old.source.english_name_reference


def test_refresh_retains_codes_when_sheet_order_changes(workbook_path):
    old = read_dataset()
    workbook = load_workbook(workbook_path)
    for name in ("Gewogs", "Gewog_Chiwog"):
        sheet = workbook[name]
        rows = list(sheet.values)
        sheet.delete_rows(1, sheet.max_row)
        sheet.append(rows[0])
        for row in reversed(rows[1:]):
            sheet.append(row)
    workbook.save(workbook_path)
    new = build_snapshot(workbook_path, old)
    assert {r.code: r for r in new.gewogs} == {r.code: r for r in old.gewogs}
    assert {r.code: r for r in new.chiwogs} == {r.code: r for r in old.chiwogs}


@pytest.mark.parametrize("change", ["formula", "blank", "rename", "summary"])
def test_import_rejects_unreviewed_workbook_changes(workbook_path, change):
    workbook = load_workbook(workbook_path)
    match change:
        case "formula":
            workbook["Gewog_Chiwog"]["C2"] = "=1+1"
        case "blank":
            workbook["Gewog_Chiwog"]["C2"] = None
        case "rename":
            workbook["Gewog_Chiwog"]["C2"] = "Unreviewed name change"
        case "summary":
            workbook["Summary"]["B2"] = 999
    workbook.save(workbook_path)
    with pytest.raises(ValueError):
        build_snapshot(workbook_path, read_dataset())
