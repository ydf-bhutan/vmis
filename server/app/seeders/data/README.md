# Location seed provenance

Retrieved/reviewed on **2026-10-04**. Seed commands read committed files only;
they never fetch the internet or run on application startup.

## Countries

`countries.json` contains 249 ISO 3166-1 entries, including territories. Source:
the pycountry project's bundled Debian ISO database, at
<https://raw.githubusercontent.com/pycountry/pycountry/main/src/pycountry/databases/iso3166-1.json>.
Original publisher: Debian `iso-codes`, <https://salsa.debian.org/iso-codes-team/iso-codes>.
Upstream license/attribution: <https://github.com/pycountry/pycountry/blob/main/LICENSE.txt>
and <https://github.com/pycountry/pycountry/blob/main/COPYRIGHT.txt> (LGPL-2.1).

Raw source SHA-256:
`f01b812b57fba9f31ff621bf33e7c7570a01964dbeb5be2167e94decf538c89f`.

Transformation: map `alpha_2`, `alpha_3`, `numeric` to `iso2`, `iso3`,
`numeric_code`; retain name and optional official_name, omit flags/common names,
sort by ISO2. Numeric codes remain strings with leading zeros. Names are preserved.
Bhutan is initially marked structured; other countries default to unstructured.
Reruns preserve administrator edits and activation. Upstream `main` may change;
the committed snapshot is fixed. Explicit refresh helper:
`scripts/download_location_sources.py`; review changes and update the hash.

## Bhutan rural hierarchy

Reviewed on **2026-10-08** from the user-supplied
`Bhutan_Dzongkhag_Gewog_Thromde_Chiwog_Reference.xlsx`.
Workbook SHA-256: `622f18dbc59716c94331c1484f7144997c72582bc36701fa0eeba6d14b0a2b62`.

`bhutan.json` is an offline, versioned snapshot containing **20 Dzongkhags,
205 Gewogs and 1,044 Chiwogs**. The imported sheets are `Summary`, `Gewogs`
and `Gewog_Chiwog`. The `Thromdes` sheet and urban reference columns are excluded.
Chiwog names containing several village/settlement names stay one Chiwog record;
they are not split into invented village records.

The workbook identifies the Election Commission of Bhutan booklet as its rural
source: <https://www.ecb.bt/namesofDemkhongs/NamesOfVillagesUnder1044Chiwogs.pdf>.
This update reproduces the supplied workbook; it does not independently establish
that every transliteration reflects the latest official name-change orders.
Names and associations are retained exactly, apart from outer whitespace.
Local-language names and coordinates are not invented.

The three VMIS types and two parent rules are:

- `DZONGKHAG` (ADMINISTRATIVE, level 10) -> `GEWOG` (ADMINISTRATIVE, level 20).
- `GEWOG` -> `CHIWOG` (ELECTORAL, level 30).

Only Dzongkhag is marked required, preserving the existing optional lower-level
address selection. Bhutan receives only these three types and two rules. The explicit seeder removes
unused legacy Village/Thromde nodes, obsolete parent rules and those two types,
inside the same transaction. It does not reinterpret a Village name as a Chiwog.
Every mapped foreign key, including inactive and historical references, blocks
legacy-node removal; a conflict rolls back the entire seed. Resolve references
explicitly before retrying. Unknown extra Bhutan types also require manual review.
Deletion leaves a system audit snapshot; `normalization` reports locations, rules
and types removed. No other country hierarchy is changed.

Existing two-character Dzongkhag codes from the previous government-standard
snapshot are retained for compatibility. `Trashi Yangtse` uses code `16`, with
`Trashiyangtse` recorded as an explicit matching alias. Existing display names
are preserved when their code matches.

Gewog codes (`BT-G-01-001`) and Chiwog codes (`BT-C-01-001-001`) are **VMIS seed
identifiers, not official administrative or electoral codes**. They are assigned
once in workbook order and committed. Refreshes retain existing codes even when
rows are reordered. A spelling change/removal that would reassign identity is
rejected for manual review: retain the prior code when approving a rename.
Database primary keys and all relationships remain UUIDs, never display names.

## Validation and applying the snapshot

The complete JSON is validated before writes: exact national counts, globally
unique seed codes, case-insensitive sibling names/aliases, nonempty names, existing
parents, every district's Gewog/Chiwog totals, and every Gewog's Chiwog total.
The workbook adapter also checks headers, both detail sheets, summary counts and
rejects formula/blank cells. Workbook contents are treated as data.

From `server/`, after migrations:

```powershell
uv run python -m app.seeders.seed_bhutan_locations --dry-run
uv run python -m app.seeders.seed_bhutan_locations
# Repeat: created=0 and updated=0 for every geography level.
```

The dry run performs the same validation/import inside a transaction and rolls
back all changes. A real run holds the country lock and commits all levels once.
Invalid/ambiguous/moved mappings, extras or incompatible type ordering roll back
the entire import. Names, activity flags, UUIDs and references on the retained rural hierarchy are
preserved. The unused legacy branches described above are removed explicitly. An uncoded matching node receives only its seed code;
`updated` reports these identity attachments. Inactive ancestors with missing
active descendants fail rather than being silently reactivated.

A refresh is an explicit development operation, never an API/startup action:

```powershell
uv sync --group dev
$env:PYTHONPATH = '.'
uv run python scripts/import_bhutan_workbook.py 'C:/path/Bhutan_Dzongkhag_Gewog_Thromde_Chiwog_Reference.xlsx'
```

Review the JSON diff and provenance before applying. This adapter uses the
`openpyxl` development dependency; routine seeding only reads committed JSON and
needs neither Excel nor network access. No database migration is required: the
existing country/type/parent foreign keys and sibling uniqueness constraints
already support this hierarchy. Public children/path APIs expose the new records.
