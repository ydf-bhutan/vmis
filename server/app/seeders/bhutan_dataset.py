"""Validate the reviewed rural and urban hierarchies before database writes."""

from collections import Counter
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.locations.schemas.common import Name200

DATA_PATH = Path(__file__).parent / "data" / "bhutan.json"
URBAN_DATA_PATH = Path(__file__).parent / "data" / "bhutan_thromdes.json"


class SeedRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=100)
    name: Name200
    aliases: list[Name200] = Field(default_factory=list)


class District(SeedRecord):
    gewog_count: int = Field(gt=0)
    chiwog_count: int = Field(gt=0)


class Gewog(SeedRecord):
    parent_code: str
    chiwog_count: int = Field(gt=0)


class Chiwog(SeedRecord):
    parent_code: str


class NameReference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    edition: str


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workbook: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    sheets: list[str]
    prepared_on: str
    reference_urls: list[str]
    english_name_reference: NameReference | None = None


class BhutanDataset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[2]
    country_iso2: Literal["BT"]
    source: Source
    dzongkhags: list[District] = Field(min_length=20, max_length=20)
    gewogs: list[Gewog] = Field(min_length=205, max_length=205)
    chiwogs: list[Chiwog] = Field(min_length=1044, max_length=1044)

    @model_validator(mode="after")
    def validate_hierarchy(self) -> Self:
        all_codes = [r.code for r in [*self.dzongkhags, *self.gewogs, *self.chiwogs]]
        if len(set(all_codes)) != len(all_codes):
            raise ValueError("Seed codes must be unique across all three levels")
        for label, records in (
            ("Dzongkhag", self.dzongkhags),
            ("Gewog", self.gewogs),
            ("Chiwog", self.chiwogs),
        ):
            codes = [r.code for r in records]
            if len(set(codes)) != len(codes):
                raise ValueError(f"Duplicate {label} seed code")
            names: set[tuple[str | None, str]] = set()
            for row in records:
                parent = getattr(row, "parent_code", None)
                for name in [row.name, *row.aliases]:
                    key = (parent, name.strip().casefold())
                    if key in names:
                        raise ValueError(
                            f"Duplicate {label} sibling name or alias: {name}"
                        )
                    names.add(key)
        districts = {d.code: d for d in self.dzongkhags}
        gewogs = {g.code: g for g in self.gewogs}
        if any(g.parent_code not in districts for g in self.gewogs):
            raise ValueError("Orphan Gewog: unknown Dzongkhag code")
        if any(c.parent_code not in gewogs for c in self.chiwogs):
            raise ValueError("Orphan Chiwog: unknown Gewog code")
        gewog_counts = Counter(g.parent_code for g in self.gewogs)
        chiwog_counts = Counter(c.parent_code for c in self.chiwogs)
        district_chiwog_counts = Counter(
            gewogs[c.parent_code].parent_code for c in self.chiwogs
        )
        for district in self.dzongkhags:
            if (
                gewog_counts[district.code] != district.gewog_count
                or district_chiwog_counts[district.code] != district.chiwog_count
            ):
                raise ValueError(f"Workbook district totals disagree: {district.name}")
        for gewog in self.gewogs:
            if chiwog_counts[gewog.code] != gewog.chiwog_count:
                raise ValueError(f"Workbook Gewog Chiwog total disagrees: {gewog.name}")
        return self


def read_dataset(path: Path = DATA_PATH) -> BhutanDataset:
    return BhutanDataset.model_validate_json(path.read_text(encoding="utf-8"))


class Thromde(SeedRecord):
    parent_code: str
    # Gelephu's municipal functions moved to GMCA in May 2026; its Demkhongs are
    # retained as legacy address geography, not current elected wards.
    governance: Literal["MUNICIPALITY", "LEGACY_GMCA_TRANSITION"]
    demkhong_count: int = Field(gt=0)


class Demkhong(SeedRecord):
    parent_code: str


class UrbanSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document: str
    prepared_on: str
    reference_urls: list[str]


class BhutanUrbanDataset(BaseModel):
    """The four historically self-governing Thromdes and their 25 Demkhongs."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    country_iso2: Literal["BT"]
    source: UrbanSource
    thromdes: list[Thromde] = Field(min_length=4, max_length=4)
    demkhongs: list[Demkhong] = Field(min_length=25, max_length=25)

    @model_validator(mode="after")
    def validate_hierarchy(self) -> Self:
        codes = [r.code for r in [*self.thromdes, *self.demkhongs]]
        if len(set(codes)) != len(codes):
            raise ValueError("Urban seed codes must be unique")
        for label, records in (
            ("Thromde", self.thromdes),
            ("Demkhong", self.demkhongs),
        ):
            names: set[tuple[str, str]] = set()
            for row in records:
                for name in [row.name, *row.aliases]:
                    key = (row.parent_code, name.strip().casefold())
                    if key in names:
                        raise ValueError(
                            f"Duplicate {label} sibling name or alias: {name}"
                        )
                    names.add(key)
        thromdes = {t.code for t in self.thromdes}
        if any(d.parent_code not in thromdes for d in self.demkhongs):
            raise ValueError("Orphan Demkhong: unknown Thromde code")
        counts = Counter(d.parent_code for d in self.demkhongs)
        for thromde in self.thromdes:
            if counts[thromde.code] != thromde.demkhong_count:
                raise ValueError(f"Thromde Demkhong total disagrees: {thromde.name}")
        return self

    def validate_against(self, rural: BhutanDataset) -> Self:
        districts = {d.code for d in rural.dzongkhags}
        if any(t.parent_code not in districts for t in self.thromdes):
            raise ValueError("Orphan Thromde: unknown Dzongkhag code")
        rural_codes = {
            r.code for r in [*rural.dzongkhags, *rural.gewogs, *rural.chiwogs]
        }
        if rural_codes & {r.code for r in [*self.thromdes, *self.demkhongs]}:
            raise ValueError("Urban seed codes must not reuse rural seed codes")
        return self


def read_urban_dataset(
    rural: BhutanDataset, path: Path = URBAN_DATA_PATH
) -> BhutanUrbanDataset:
    return BhutanUrbanDataset.model_validate_json(
        path.read_text(encoding="utf-8")
    ).validate_against(rural)
