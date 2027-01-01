# Bhutan only: remove other countries

VMIS was built so that people and Organizations / Institutions from any country could join. Y-VIA will now focus on Bhutan. This plan removes the country from the database, the API and every screen, and leaves one location list: Dzongkhag, Gewog or Thromde, and Chiwog or Demkhong.

Written on 2 January 2027. Nothing is built yet. The steps at the end show progress.

## What changes for people

| Place | Now | After |
| --- | --- | --- |
| Completing and editing a profile | Nationality, then CID if Bhutanese; country, then location | CID: "I have a CID" or "I don't have a CID"; location starts at Dzongkhag |
| Current address | "Address details" text box for other countries | Dzongkhag, Gewog, Chiwog only |
| Requesting or adding an Organization / Institution | Country, then location | Starts at Dzongkhag |
| Coordinator and volunteer applications | Country, then location | Starts at Dzongkhag |
| Volunteers, shortlists and Coordinators filters | Country and location | Location |
| Locations page | Countries, location types, areas and parent rules | No Countries tab, no country selector |
| Profile, review pages and reports | "Bhutan / Thimphu / …" and nationality | "Thimphu / …" |

Dzongkhag areas, coordinator access, events, the public map and reports work as before. They already use Bhutan's locations only.

## Decisions to confirm

The steps follow the recommended choice. A different answer changes the step named.

| # | Question | Recommended | Why | Step |
| --- | --- | --- | --- | --- |
| 1 | Can someone who lives in Bhutan but is not Bhutanese join? | Yes. They choose "I don't have a CID". VMIS no longer asks for nationality. | The focus is where people take part. Without nationality, there is no country list to keep. | 1 |
| 2 | What happens to existing people with an address outside Bhutan? | Keep the account, hours and certificates. Clear the address; they choose a Dzongkhag next time they edit their profile. | Deleting accounts would remove real participation history. | 2 |
| 3 | What happens to an Organization / Institution outside Bhutan? | An administrator decides for each one: correct its address, suspend it, or delete it if nothing uses it. | Memberships, events and reports may depend on it. A script must not guess. | 0 |
| 4 | Do phone numbers keep the country code menu? | Yes, with Bhutan (+975) selected first. | A parent or guardian may work abroad, and some people use a foreign SIM. Phone codes come from a library, not from the country table, so they add no work here. | None |

## What must not break

These are the places where a simple "delete the country" would cause a fault.

1. **Taking part in events.** A profile counts as complete only with an active nationality. If the nationality goes first, everyone becomes "profile incomplete" and cannot register. The rule in [eligibility.py](../server/app/modules/volunteers/services/eligibility.py) must change before the data does.
2. **People without a CID answer.** VMIS never asked people of other nationalities about a CID, so the answer is empty. The new rule needs one. The migration sets "no CID" for them.
3. **Public map and reports.** The view `event_reporting_dzongkhags` joins the country table, and the reports read that view.
4. **Cached public numbers.** Database triggers on `countries`, `locations`, `user_profiles` and `organizations` name the country columns. PostgreSQL refuses to drop a column that a trigger names, so those triggers must be replaced first.
5. **Duplicate names.** The unique rules for organizations, requests, locations and location types include the country. Without it, two records that differ only by country, or where one has no country, become duplicates and the new rule fails.
6. **Two administrators editing locations at once.** Every location change locks the Bhutan row in `countries` first. That lock needs a replacement, or two moves could create a loop.
7. **Saved drafts and old shortlists.** Country values are saved inside profile drafts, coordinator drafts and shortlist results. The API rejects fields it does not know, so old drafts and old shortlist results would stop opening.
8. **Audit history.** Old entries about countries must still be readable after the table is gone.
9. **New installations.** An early migration reads `countries.json`. That file, [migration_compat.py](../server/app/db/migration_compat.py) and all applied migrations stay, so that a new database can still be built from the start.
10. **Dzongkhag Coordinator access.** [management_scope.py](../server/app/modules/users/services/management_scope.py) joins `countries` in raw SQL. Type checks do not see this.

## Database target

| Table | Removed | Also changes |
| --- | --- | --- |
| `user_profiles` | `nationality_country_id`, `current_country_id`, `current_address_details` | The address points to `locations.id` only |
| `organizations` | `address_country_id` | Address link and identity rule without the country |
| `organization_registration_requests` | `address_country_id` | Same |
| `locations` | `country_id` | Type link, parent link, name rules and indexes without the country |
| `location_types` | `country_id` | `code` is unique on its own |
| `countries` | Whole table | |
| `event_reporting_dzongkhags` (view) | The join to `countries` | Same rows as before |
| `profile_setup_drafts`, `coordinator_application_drafts` | Country and nationality values in the saved JSON | Phone codes stay |

Location types and parent rules stay. Bhutan's own hierarchy uses them.

Keeping the table with only Bhutan in it was considered. It would be less work, but every form, filter and query would still carry a country that is always the same.

## Steps

One step at a time. Each step is tested and committed before the next, and the application works after each one. Step 2 clears addresses outside Bhutan and step 5 drops columns. Neither can be undone without a backup, so each starts with one.

### Step 0. Check the real data

- [ ] Write a read-only report, `server/scripts/report_outside_bhutan.py`. It prints counts only, no names, for:
  - profiles by nationality (Bhutan, other, empty) and by address (Bhutan, other, empty);
  - profiles with address details text, and profiles without a CID answer;
  - Organizations / Institutions and requests outside Bhutan, with their IDs so an administrator can open them;
  - locations and location types of other countries, and what refers to them;
  - records that would become duplicates without the country;
  - drafts and shortlist results with a saved country.
- [ ] Run it on the development database, then on a restored copy of any shared database.
- [ ] Confirm the four decisions above, and settle each Organization / Institution found (decision 3).

**Done when** the counts are known and no Organization / Institution or duplicate is left open.

### Step 1. Server rules that do not need a country

The API still accepts the country fields, so the present client keeps working.

- [ ] Profile completeness needs the CID answer instead of a nationality: `eligibility.py`, `profiles.py`, and the profile setup in `draft_submission.py`.
- [ ] Nationality becomes optional everywhere and no longer decides whether a CID is allowed.
- [ ] Country becomes optional for addresses and organizations. The server takes Bhutan when it is missing and rejects any other country.
- [ ] A new organization request needs a Dzongkhag.
- [ ] `/locations/roots`, `/areas` and `/search` work without `country_id`. Add `/locations/types` and `/locations/hierarchy` without a country, and add them to the route policy.

**Done when** the same request works with and without the country fields, and a complete profile without a nationality can register for an event.

### Step 2. Move the data to Bhutan only

One migration, run after step 1 is in place. Take a backup first.

- [ ] Stop with a clear message if an Organization / Institution, a request still under review, or a duplicate from step 0 is open.
- [ ] Set "no CID" for people of another nationality who have no CID answer.
- [ ] Clear addresses outside Bhutan. Never fill in a Dzongkhag that nobody chose.
- [ ] Set the country to Bhutan where a location in Bhutan is saved without one.
- [ ] Set all other countries to inactive. Every country menu then offers only Bhutan, before any screen changes.

**Done when** account, membership, registration, hour and certificate totals are the same before and after, and the report from step 0 finds nothing outside Bhutan.

### Step 3. Screens

- [ ] **Shared selectors first:** the location cascade, location search and Dzongkhag choice start at Dzongkhag without a country. Remove `CountrySelect`.
- [ ] **Profile:** setup wizard, own profile, staff editing and user form. Replace the nationality fields with the CID question. Remove "nationality" from the missing details list and the address text box.
- [ ] **Applications and requests:** volunteer registration, coordinator application, new and edited Organization / Institution requests, and the Organization / Institution form.
- [ ] **Filters:** Volunteers, shortlists and automatic selection, and Coordinators. Volunteers and shortlists open on Bhutan today, which hides people without an address. They will now show everyone in the person's area, and the location filter narrows it.
- [ ] **Locations page:** remove the Countries tab, the country selector and its bulk actions.
- [ ] **Event form:** load Dzongkhags without first looking up Bhutan.
- [ ] **Display:** remove the country and nationality from profiles, review pages and organization addresses.
- [ ] **Words:** navigation descriptions, form help and the privacy policy, which lists nationality as collected data. YDF should approve the policy change. Text such as "a countrywide youth network" stays.

**Done when** no screen asks for, filters by or shows a country, except the phone code menu, and the client sends no country field.

### Step 4. Server without countries

The columns still exist but nothing reads them, so a fault can be corrected without restoring a backup.

- [ ] Remove the country from schemas, services, repositories and routers: portfolios, volunteers, organizations, coordinators, shortlists, events, public coordinators, the public network map and user lookups.
- [ ] Remove the admin and public country routes and their permissions. "Manage countries and locations" becomes "Manage locations"; roles keep the access they have.
- [ ] Replace the lock on the Bhutan row with one transaction lock for all location changes, used by the location seeder too.
- [ ] Old shortlist results ignore a saved country when they are read. Their label "Country: Bhutan" stays, as it is part of the record.
- [ ] Old audit entries show the country name saved in them and do not look for the table.
- [ ] Seeders: stop loading countries. Keep `countries.json` for the early migration.
- [ ] Update Vimo's guides on profiles and locations.

**Done when** a search for `country` in `server/app` finds only phone codes, the migration helper and old audit labels, and only the migration chain reads `countries`.

### Step 5. Drop the columns and the table

One migration in one transaction, with the models in the same commit. Take a backup and test that it restores first.

- [ ] Check again that nothing is outside Bhutan and nothing would become a duplicate. Stop if so.
- [ ] Remove country and nationality values from saved drafts.
- [ ] Replace the view, then the cache triggers, then the links and unique rules, then drop the columns, then `countries`. In another order PostgreSQL refuses.
- [ ] No `CASCADE`: an unexpected dependency must stop the migration.
- [ ] The downgrade refuses and points to the backup, as `20261129_0125` does.

**Done when** the upgrade works on an empty database and on a copy with data, `alembic check` finds no difference, and the public map and report numbers are the same before and after.

### Step 6. Final check and documents

- [ ] Walk through each role: new person, volunteer, Cluster Coordinator, Dzongkhag Coordinator, administrator. Sign up, complete a profile, request an Organization / Institution, apply as a coordinator, register for an event, filter and shortlist volunteers, run a report, open the public map.
- [ ] Look at each changed page on a phone, in dark mode and beside Vimo.
- [ ] Update `DATABASE.md`, the schema reference, `API.md`, `BUSINESS_RULES.md`, `PORTFOLIOS.md`, `PROJECT_CONTEXT.md`, `FEATURES.md`, `server/docs/locations.md`, the API collection and the browser check scripts. Record the decision in `decisions/README.md`.

## Tests

- **Before and after:** save the totals from step 0, the public map numbers and the report numbers. Compare them after steps 2 and 5.
- **Migrations:** people with a Bhutanese, another and no nationality; addresses in and outside Bhutan; organizations with and without a location; a duplicate that must stop the upgrade; old drafts and an old shortlist result that must still open.
- **Access:** Cluster and Dzongkhag Coordinators see exactly the same people before and after.
- **Concurrency:** the present tests for moving and deleting locations at the same time pass with the new lock.
- **Full runs:** the whole server suite, the client unit and integration suites, and the production build after steps 4 and 5.
- Only test databases are used. No step touches the development database until it is agreed.

## Release

The client and the API must be released together for steps 1 to 4, with the step 2 migration. Someone with an old tab open needs to refresh.

If VMIS is already in use on a shared server, release step 5 separately, after steps 1 to 4 have run without problems for some days. Until then the earlier version still runs on the same database, without the cleared addresses. After step 5, going back needs the backup.

## Not included

- Phone country codes stay (decision 4).
- The Location types and Parent rules tabs stay. The server already limits them to Bhutan's five types and four rules, so they could later become read-only or be removed.
- Organizations / Institutions with a partner abroad can still be named in event or report text.
