# Bhutan only: remove other countries

VMIS was built so that people and Organizations / Institutions from any country could join. Y-VIA will now focus on Bhutan. This plan removes the country from the database, the API and every screen, and leaves one location list: Dzongkhag, Gewog or Thromde, and Chiwog or Demkhong.

Agreed on 2 January 2027. VMIS has no real users yet, so old data, old drafts and older clients do not need to keep working. The steps at the end show progress.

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

## Decisions

| # | Question | Decision |
| --- | --- | --- |
| 1 | Can someone who lives in Bhutan but is not Bhutanese join? | Yes. They choose "I don't have a CID". VMIS no longer asks for nationality. |
| 2 | What happens to an address outside Bhutan? | It is cleared. The account, hours and certificates stay. |
| 3 | What happens to an Organization / Institution outside Bhutan? | The migration stops and names the number found, so an administrator can decide. |
| 4 | Do phone numbers keep the country code menu? | Yes, with Bhutan (+975) first. A parent or guardian may work abroad. Phone codes come from a library, not from the country table. |

## What must not break

These are the places where a simple "delete the country" would cause a fault.

1. **Taking part in events.** A profile counts as complete only with an active nationality. If the nationality goes first, everyone becomes "profile incomplete" and cannot register. The rule in [eligibility.py](../server/app/modules/volunteers/services/eligibility.py) changes together with the database.
2. **People without a CID answer.** VMIS never asked people of other nationalities about a CID, so the answer is empty. The new rule needs one. The migration sets "no CID" for them.
3. **Public map and reports.** The view `event_reporting_dzongkhags` joins the country table, and the reports read that view.
4. **Cached public numbers.** Database triggers on `countries`, `locations`, `user_profiles` and `organizations` name the country columns. PostgreSQL refuses to drop a column that a trigger names, so those triggers must be replaced first.
5. **Duplicate names.** The unique rules for organizations, requests, locations and location types include the country. Without it, two records that differ only by country, or where one has no country, become duplicates and the new rule fails.
6. **Two administrators editing locations at once.** Every location change locks the Bhutan row in `countries` first. That lock needs a replacement, or two moves could create a loop.
7. **Saved drafts and old shortlists.** Country values are saved inside profile drafts, coordinator drafts and shortlist results. The API rejects fields it does not know, so they would stop opening. The migration removes those values.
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

One step at a time. Each step is tested and committed before the next. The client and the API change their contract together, so release steps 1 to 3 together.

### Step 0. Check the real data

- [x] Count people, organizations, locations, drafts and possible duplicates in the development database, read-only.

Result on 2 January 2027: 32 accounts, 102 Organizations / Institutions, 2 requests and 1,298 locations. None is outside Bhutan, and nothing becomes a duplicate. 19 profiles have no nationality and 15 have no address, as before.

### Step 1. Database and server

The models and the database must match, so they change in one commit.

- [x] One migration in one transaction:
  - stop if an Organization / Institution or request is outside Bhutan, or if records would become duplicates;
  - set "no CID" for people of another nationality, and clear addresses outside Bhutan;
  - remove country and nationality values from saved drafts and shortlist results;
  - replace the view, then the cache triggers, then the links, unique rules and indexes, then drop the columns and `countries`. PostgreSQL refuses another order;
  - no `CASCADE`, so an unexpected dependency stops the migration. The downgrade refuses and points to the backup.
- [x] Profiles: completeness needs the CID answer instead of a nationality. A new organization request needs a Dzongkhag.
- [x] Locations: types, hierarchy, roots, areas and search work without a country. Country routes, services, seeder and permissions are gone. "Manage countries and locations" becomes "Manage locations".
- [x] One transaction lock for all location changes replaces the lock on the Bhutan row, for the seeder too.
- [x] Remove the country from organizations, coordinators, shortlists, events, public coordinators, the public map, user scope and audit names. Old audit entries still show the country saved in them.
- [x] Update Vimo's guides, the API collection and the server scripts.

**Done when** the upgrade works on an empty database and on one with data, `alembic check` finds no difference, the map and report numbers are the same, and the whole server suite passes.

### Step 2. Screens

- [x] Shared selectors start at Dzongkhag. `CountrySelect` is gone.
- [x] Profile setup, own profile, staff editing and user form: the CID question replaces nationality, and the address text box is gone.
- [x] Volunteer registration, coordinator application and Organization / Institution forms and requests.
- [x] Locations page without the Countries tab, country selector and country actions. Event form without the country lookup.
- [x] Profiles, review pages and organization addresses show no country.
- [x] Words: navigation, form help and the privacy policy, which lists nationality as collected data.

**Done when** no screen asks for, filters by or shows a country, except the phone code menu.

### Step 3. Filters and number cards

- [x] Volunteers, shortlists and automatic selection, and Coordinators: replace the country menu with one clear location filter, and check the filter panel's layout on wide, narrow and phone screens.
- [x] Volunteers and shortlists no longer open on Bhutan. That hid people without an address; they now show.
- [x] Number cards on Volunteers. They were left out because the list opened filtered to Bhutan. They follow the rules in the [cards plan](STAT_CARDS_PLAN.md).

As built:

- `LocationChoice` is the one location filter on Volunteers, shortlists, Coordinators, Coordinator Applications, Organizations / Institutions and their requests. It opens with the 20 Dzongkhags, and typing finds a Gewog, Chiwog, Thromde or Demkhong too.
- The filter panel fits its own width: three columns, two beside Vimo and on a narrow window, one on a phone.
- The cards are No address, No Organization / Institution, Inactive accounts and Active accounts. A new "Missing details" menu and an "Inactive accounts" choice show the people behind each number.

**Done when** every card equals the list for the same choice in the filter menu, for each role.

### Step 4. Final check and documents

- [x] Walk through each role: new person, volunteer, Cluster Coordinator, Dzongkhag Coordinator, administrator.
- [x] Look at each changed page on a phone, in dark mode and beside Vimo.
- [x] Update the guides, the schema reference and `decisions/README.md`.
- [x] Search the whole project for leftovers.

Found and fixed here: the address menu listed Dzongkhags in random order, because every place has the same sort number. Equal numbers now follow the name.

Not done: the older scripts `client/scripts/verify-*.cjs` still contain countries. They need tools that are no longer installed, and some were already out of date. The end-to-end tests and `verify-locations.cjs` cover these pages; the old scripts can be deleted or rewritten separately.

## Tests

- **Migration:** people with a Bhutanese, another and no nationality; addresses in and outside Bhutan; an organization abroad and a duplicate that must stop the upgrade; drafts and a shortlist result that must still open.
- **Before and after:** the public map, the reporting view and account totals are the same.
- **Access:** Cluster and Dzongkhag Coordinators see the same people as before.
- **Concurrency:** moving and deleting locations at the same time is still safe with the new lock.
- **Full runs:** the whole server suite, the client unit and integration suites, and the production build.
- Only test databases are used. The development database is upgraded by its owner.

## Not included

- Phone country codes stay (decision 4).
- The Location types and Parent rules tabs stay. The server already limits them to Bhutan's five types and four rules, so they could later become read-only or be removed.
