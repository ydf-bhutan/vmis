# Workspace navigation

The dashboard sidebar groups pages by task: My activities, People, Events, Categories & Frameworks,
Reviews & Requests, Communication, Reports and Administration, with Dashboard and Vimo Assistant
always visible as sibling links. Notifications, Vimo and account settings also
remain available from the header and navigation search.
Placeholder destinations are not displayed.

**My activities** contains the signed-in user's Organizations / Institutions,
coordinator applications, skills and achievements, and event participation.
People contains the directories and management views available to the user.

Under **People → Volunteers**, the **Directory** and **Shortlists** tabs share
the volunteer read permissions. Shortlist forms and details live under
`/dashboard/volunteers/shortlists/`, and older shortlisting links redirect
to the corresponding view.

The volunteer directory defaults its current-country filter to Bhutan when the
country is available; users can choose another country or clear all filters. The
location selector searches active locations within the selected country.
The volunteer directory filters by account status, current address and, where
authorized, Organization / Institution. Coordinator assignments can be filtered
by account status, coordinator type, assignment status and target. Filters apply
to the paginated server results and retain the viewer's access scope.

Under **People → Coordinators**, use **Assignments** to manage appointments
and **Public directory** to review the profiles that appear on the website.
The public directory has a dedicated URL at
`/dashboard/coordinators/public-profiles`. The previous directory and profile
links redirect to their corresponding views.

Reports is a main sidebar group for Administrators, Dzongkhag Coordinators and
School/Cluster Coordinators. Its subpages follow the active reporting role, with
Administrator taking precedence for accounts that hold multiple reporting roles.

The dashboard home shows event operations, pending reviews, and personal
participation based on the signed-in account's permissions. Event metrics and
review counts come from the same scoped APIs as their management pages. The
personal panels show upcoming registrations, attendance confirmation, service
hours, profile requirements, and any recent coordinator application awaiting
review or requiring changes. Each panel handles its own loading and errors.
Quick links reuse permitted sidebar destinations.

`lib/navigation.ts` defines the shared destination labels, permission requirements,
catalog descriptions and route matching. `hooks/use-navigation.ts` filters this
configuration for the sidebar, command search and catalog hub. Permission arrays
use any-match semantics, matching scoped/global read capabilities. Membership
Requests additionally requires the membership-verification policy. Backend
authorization remains authoritative; navigation does not grant access.

`/dashboard/catalogs` presents the twelve Categories & Frameworks catalogs as
compact searchable rows grouped by purpose. Existing catalog URLs, API consumers and
edit forms are preserved. Categories & Frameworks is a top-level expandable group
with direct permission-filtered catalog links and an optional **View all** link to
the hub. Reaching SDGs takes two clicks when the group is collapsed and one when
it is already expanded. The group automatically opens on catalog pages and the
individual catalog stays highlighted on list/new/edit routes; **View all** is
highlighted only on the hub. Every dashboard page places its breadcrumb in the
sticky top header after the sidebar toggle and vertical divider. Catalog pages
show a hub link and the selected catalog in a searchable shadcn combobox there;
on smaller screens the parent label is hidden to keep the switcher usable.
Users can switch directly between permitted catalogs on list/new/edit
pages. The switcher shares the sidebar's permission filtering, supports catalog
names, group names and aliases, and navigates to the selected catalog's list.

Groups automatically open when entering one of their pages. Users can toggle them
and other groups independently. Only boolean expansion preferences are stored in
localStorage, under an account-specific key; no tokens or catalog content is
stored. Restricted/unavailable storage falls back to in-memory interaction.
Collapsed desktop navigation exposes each group's links in an accessible menu.
Mobile navigation closes on selection and includes an explicit close button.

The shared shadcn Command dialog is available from the sidebar, header or
Ctrl/Cmd + K. It searches permitted destinations and catalog aliases, supports
arrow/Enter/Escape interaction, and does not fetch individual pages to search.

Run `pnpm test:unit features/dashboard/lib/navigation.unit.test.ts` for permission,
route-boundary, catalog coverage and participant-navigation checks. Browser
verification additionally needs the frontend running and synthetic auth/API
fixtures; it must cover desktop, icon rail, mobile drawer, search keyboard
interaction, account preferences, restricted permissions and catalog edit routes.
