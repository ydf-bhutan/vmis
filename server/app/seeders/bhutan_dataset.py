"""Validate the entire reviewed rural hierarchy before database writes."""

from collections import Counter
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.locations.schemas.common import Name200

DATA_PATH = Path(__file__).parent / "data" / "bhutan.json"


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
