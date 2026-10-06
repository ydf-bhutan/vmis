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

## Bhutan Dzongkhags

`bhutan.json` contains all **20** Dzongkhags from the Royal Government of Bhutan's
**Data Standards**, section 1, printed pages 2–3, hosted by GovTech Bhutan:
<https://tech.gov.bt/wp-content/uploads/2024/09/data_standards.pdf>.

English names and two-character codes were transcribed. These are codes from that
government standard, **not ISO 3166-2**. Canonical spellings include `Mongar`,
`Pema Gatshel`, and `Wangdue Phodrang`. Other government material uses `Monggar`,
`Pemagatshel`, and `Wangduephodrang`; no silent substitutions were made.
The older PDF's extracted Dzongkha glyphs were corrupted, so local names remain
null. No coordinates were invented. Each record is a root DZONGKHAG node.

Aggregate counts are corroborated by the Department of Local Governance and
Disaster Management's Community Engagement Platform page:
<https://www.dlgdm.gov.bt/cep> (20 Dzongkhags, 205 Gewogs).

## Configuration and missing data

The 5 types and 6 rules are **VMIS configuration**, not imported national locality
data. GEWOG and THROMDE share level 20. CHIWOG is optional and categorized
ELECTORAL. VILLAGE can be placed below GEWOG, CHIWOG or THROMDE.
The Election Commission's 2021 notification distinguishes Gewog and Thromde offices:
<https://www.ecb.bt/local-government-elections-2021-third-local-government-elections-under-the-constitution-of-the-kingdom-of-bhutan/>.

**Seeded Gewogs, Thromdes, Chiwogs and Villages: 0.** Their infrastructure is
supported, but an incomplete list is not presented as a national master.

The older GovTech standard describes **206 Gewogs including Thimphu Thromde** in
section 3 and reflects older names/allocations. It is not imported as a current
205-Gewog master. DLGDM/ECB distinguish the Gewog/urban concepts; the older
government standard is used only for the explicitly identified Dzongkhag snapshot.

NSB's 2025 yearbook <https://www.nsb.gov.bt/download/14525/> and 2023 edition
<https://www.nsb.gov.bt/wp-content/uploads/dlm_uploads/2023/10/SYB-2023.pdf>
were located, but their direct downloads were rejected by the source site.
The full tables were not extracted or used as seed data. ECB's 2017 delimitation
PDF <https://www.ecb.bt/wp-content/uploads/2017/12/English-Notification.pdf>
also could not be retrieved reliably. Excerpts did not establish the full mapping.

Sector datasets on data.gov.bt, including
<https://data.gov.bt/department-of-agriculture/farmland-use-and-mechanization-by-gewog>,
do not establish a complete national village list and were not repurposed as one.

To add Gewogs, obtain a reviewed authoritative list, add 205 records with
`parent_code` referencing the committed Dzongkhag codes, and set
`gewog_dataset_complete=true`. The seeder checks count, normalized duplicates,
parent mappings and service validations before committing. Villages require a
separate reviewed source/hierarchy adapter; nonempty village arrays currently
fail explicitly rather than being ignored. Samples never run as production seeds.
