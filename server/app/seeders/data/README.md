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
The supplied `Chiwogs_of_Bhutan.pdf` (2011 table, Wikipedia revision 1320201087)
provides the English spellings. All 1,269 rows and their parent relationships
were checked against the workbook. The 13 differing English names use the PDF
spelling and retain the workbook spelling as a matching alias. This snapshot
reflects the supplied historical reference. It contains no Dzongkha names or
coordinates.

The five VMIS types and four parent rules are:

- `DZONGKHAG` (ADMINISTRATIVE, level 10) -> `GEWOG` (ADMINISTRATIVE, level 20).
- `GEWOG` -> `CHIWOG` (ELECTORAL, level 30).
- `DZONGKHAG` -> `THROMDE` (ADMINISTRATIVE, level 20).
- `THROMDE` -> `DEMKHONG` (ELECTORAL, level 30; Thromde Tshogpa Demkhong).

Only Dzongkhag is marked required, preserving the existing optional lower-level
address selection. Bhutan receives only these five types and four rules. The explicit seeder removes
unused legacy Village nodes, obsolete parent rules and the Village type,
inside the same transaction. It does not reinterpret a Village name as a Chiwog.
Every mapped foreign key, including inactive and historical references, blocks
legacy-node removal; a conflict rolls back the entire seed. Resolve references
explicitly before retrying. Unknown extra Bhutan types also require manual review.
Deletion leaves a system audit snapshot; `normalization` reports locations, rules
and types removed. No other country hierarchy is changed.

Two-character Dzongkhag source keys link rows within the checked-in snapshot.
`Trashiyangtse` uses key `16`, with `Trashi Yangtse` recorded as a matching alias.
These keys are not stored on location records.

Gewog keys (`BT-G-01-001`) and Chiwog keys (`BT-C-01-001-001`) are **VMIS seed
identifiers, not official administrative or electoral codes**. They link parent
references within the snapshot only. The importer matches existing locations by
case-insensitive name or alias within the same type and parent; renamed rows may
require manual review before a future import. Database primary keys and all
relationships remain UUIDs.

## Bhutan Thromdes and Demkhongs

Reviewed on **2026-12-17** from the supplied
`bhutan-thromde-and-census-address-guide.md`. `bhutan_thromdes.json` contains the
four historically self-governing Thromdes and their **25 documented Demkhongs**:
Thimphu (7), Phuentsholing (6), Gelephu (6) and Samdrup Jongkhar (6). Display
names follow the municipal websites; differing ECB spellings are matching aliases
(for example `Nyedrag`, `Changgangkha`, `Trashiling`, `Gelegphu Thromde`). Each
Thromde's `parent_code` is its Dzongkhag key from `bhutan.json`.

Gelephu's municipal functions moved to the Gelephu Mindfulness City Authority in
May 2026. Its six Demkhongs are kept active as legacy address geography and marked
`LEGACY_GMCA_TRANSITION`; they are not current elected wards. Phuentsholing Gewog
and Phuentsholing Thromde are separate records. Thromde keys (`BT-T-14`) and
Demkhong keys (`BT-D-14-001`) are VMIS seed identifiers, not official codes. The
file contains no boundaries, villages or streets; it is a reference list, not a
national or census code registry. Validation checks the count per Thromde, sibling
names/aliases, orphan parents and that keys do not reuse rural keys.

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

To apply the bundled English spellings to existing locations, include
`--apply-reference-names` in the dry run and the subsequent seed command.
The rename updates the matched location in place. Its UUID, parent and
existing references are preserved.

The dry run performs the same validation/import inside a transaction and rolls
back all changes. A real run holds the country lock and commits all levels once.
Invalid or ambiguous mappings, extras or incompatible type ordering roll back
the entire import. The default run preserves matched names. Both modes preserve
activity flags, UUIDs and references on the retained rural hierarchy. The
unused legacy branches described above are removed explicitly.
Inactive ancestors with missing
active descendants fail rather than being silently reactivated.

A refresh is an explicit development operation, never an API/startup action:

```powershell
uv sync --group dev
$env:PYTHONPATH = '.'
uv run python scripts/import_bhutan_workbook.py 'C:/path/Bhutan_Dzongkhag_Gewog_Thromde_Chiwog_Reference.xlsx'
```

Review the JSON diff and provenance before applying. On refresh, the adapter
matches previous names and aliases to retain the reviewed English spellings,
seed identifiers and PDF provenance. This adapter uses the
`openpyxl` development dependency; routine seeding only reads committed JSON and
needs neither Excel nor network access. No database migration is required: the
existing country/type/parent foreign keys and sibling uniqueness constraints
already support this hierarchy. Public children/path APIs expose the new records.
