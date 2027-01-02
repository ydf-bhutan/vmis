# Stat cards on dashboard pages

Some pages show number cards at the top and most do not. Their number, order and look also differ. This plan gives them one design and one set of rules, and adds them where they help people decide what to do next.

Agreed on 1 January 2027. The steps at the end show what is built.

## Rules

1. **Useful or absent.** A page gets cards only if the numbers help someone decide what to do. A plain total is not enough: the list already shows it.
2. **Up to four cards.** One row on large screens, two per row on small ones.
3. **What needs action comes first**, then the other states.
4. **One component** draws every card: label, number, optional icon and short note, and the small corner knot (`BannerPattern` `part`).
5. **Cards only show numbers.** They are not buttons and none is highlighted. People filter with the menu, which offers the same choice under the same name. (Until 2 January 2027 a card also filtered the list; the project owner found the link and the highlight confusing.)
6. **The number equals the list.** A card that says 12 stands for the 12 records that the same choice in the filter menu shows.
7. **Same access as the list.** A count uses the list's permission and scope, so a coordinator never learns a number from outside their area.
8. **Counts ignore search and other filters.** They describe everything the person can see on that page or tab.
9. **Quiet states.** Loading shows a placeholder of the same size. A count that fails shows "—" and never blocks the list. The cards stay when every number is 0, also on an empty page.

### Patterns on cards

| Card | Pattern |
| --- | --- |
| Shows a number | Small corner knot (`part`) |
| Asks for an action, such as Event check-in | Large knot (`corner`) |
| Names a person or an Organization / Institution | Fine weave (`spaced`) |
| Everything else | None |

## Pages that have cards now

| Page | Now | Cards after this work | Server work |
| --- | --- | --- | --- |
| Manage Events | 7 | Awaiting review, Attendance to review, Open, Completed | See note 1 |
| Event reports | 5 | Not submitted, Returned for corrections, Draft, Submitted | None |
| Participants, one day | 5 | Needs review, Not marked, Present, Absent | None; see note 2 |
| Participants, whole event | 5 | Needing review, Attended at least one day, Absent all days, Withdrawn | None; see notes 2 and 4 |
| Programme reports | 5 or 6 | Completed events, Active volunteers (with new registrations as its note), Attendance rate, Verified volunteer hours | None; see note 3 |
| Other report pages | 2 to 4 | The same numbers in the shared design | None |
| Feedback responses, event Feedback tab | 3 and 2 | The same numbers in the shared design | None |
| Dashboard, My participation | 3 and 2 | The same numbers; the large knot becomes the small one | None |

1. Cancelled and full events stay available in the filter menu. "Attendance to review" counts attendance records, not events, and the list has no such filter. It is the one card there without a matching choice.
2. The number of registered volunteers moves to the line above the cards.
3. Dzongkhag coordinators also see "Organizations / Institutions with activity" now. It becomes a line above the cards.
4. The cards for one day match the roster. Those for the whole event can differ: they keep volunteers whose account was deleted, and the roster leaves them out.

## Pages that get cards

### Review pages

| Page | Cards | States in the database |
| --- | --- | --- |
| Membership Requests | Awaiting review, Changes requested, Active, Rejected | `PENDING`, `REVISION_REQUIRED`, `ACTIVE`, `REJECTED` |
| Organization / Institution Requests | Awaiting review, Changes requested, Approved, Rejected | `PENDING`, `REVISION_REQUIRED`, `APPROVED`, `REJECTED` |
| Coordinator Applications | Awaiting review, Changes requested, Approved, Rejected | Same four |
| Volunteer Applications | Awaiting review, Approved, Rejected | `PENDING`, `APPROVED`, `REJECTED` |
| Consent Verification | Awaiting review, Changes requested, Verified, Rejected | `PENDING`, `REVISION_REQUIRED`, `VERIFIED`, `REJECTED` |
| Skills & Achievements review, per tab | Awaiting review, Changes requested, Approved, Rejected | `PENDING`, `REVISION_REQUIRED`, `APPROVED`, `REJECTED` |
| Certificate Requests | Awaiting review, Issuance needs attention, Issued, Rejected | `PENDING`, `FAILED`, `ISSUED`, `REJECTED` |
| Testimonials, staff view | Awaiting review, Published, Unpublished, Rejected | `PENDING`, `PUBLISHED`, `UNPUBLISHED`, `REJECTED` |

Each label on a card must match the label in that page's filter menu. Where they differ today, such as "Pending" and "Awaiting review", the menu changes to "Awaiting review".

As built: every page shows "Awaiting review" and "Changes requested" in its menu, its table and its cards. Coordinator Applications keeps "Awaiting PSEA review" as a label in its table. Those applications are approved but still need a certificate decision, so the card and the menu count them under "Awaiting review". Counts took about 30 ms on 50,000 memberships, so no index was added.

Membership requests and active memberships use two different access scopes in the current list. Their counts must use the scope that belongs to each state.

### People and Organizations / Institutions

| Page | Cards | Note |
| --- | --- | --- |
| User Accounts | Pending, Active, Inactive | Built. Inactive covers `SUSPENDED` and `DEACTIVATED`, in the filter too. The page already loads every account it lists, so it counts them itself. |
| Organizations / Institutions | Active, Suspended, Archived | Built, for staff only. Coordinators only see active ones, so the cards would repeat the total. |
| Volunteers | No address, No Organization / Institution, Inactive accounts, Active accounts | Built on 2 January 2027, for staff and coordinators, each within their own scope |
| Coordinators | Inactive accounts, Cluster Coordinators, Dzongkhag Coordinators | Built, for staff. One person can hold both roles, so the numbers can overlap. The numbers follow the "Assignment" filter. |

What the check of Volunteers and Coordinators found:

- **Volunteers:** the page had no cards while its list opened filtered to people living in Bhutan, because a number for everyone would not match it. That filter is gone, so the cards were added with the new "Missing details" filter. The members of one Organization / Institution are shown without cards. Hours stay out of the cards: they are hidden from people without `hours.read_others`.
- **Coordinators:** deactivating an account does not end its assignment. A current coordinator with an inactive account therefore needs action, so that card comes first.

### Knowledge Base

Needs attention, Ready to check, Review due, Published. Built.

- "Ready to check" is the name the page already used for `READY_TO_REVIEW`.
- "Review due" is a new filter. It starts on the review date itself, as the note in the list does, and leaves out archived documents.
- A published document also counts under "Ready to check" or "Needs attention" when its newer version waits for a check or could not be read. The filter for "Ready to check" missed those before.

## Pages without cards

- **Categories & Frameworks, roles, locations:** reference lists. Their totals change no decision.
- **Audit logs, settings, notifications:** opened to find or change one thing.
- **Event Calendar, Discover Events, shortlists:** the content is the point of the page.
- **My own requests and applications:** a person has only a few.
- **Issued certificates, Announcements, Resource Library, report submissions:** possible later if staff ask for a number.
- **Detail pages and forms.**

## How it is built

**Client**
- `components/stat-cards.tsx` holds the group and the card. The group is a description list.
- Breakpoints are the usual ones, so the cards also fit beside Vimo.
- A count query lives with its feature and sits under the same query key as the list. Approving or rejecting something then refreshes both.

**Server**
- Each domain adds `GET …/summary` next to its list, as Manage Events and Event reports already do. It is declared before the `/{id}` route.
- The list and the summary build their conditions in one shared function, so they cannot drift apart.
- One grouped query returns all states. No table or migration is expected. Check the query plan on a large test database and add an index only if it is needed.
- Responses hold numbers only, never names or IDs, and are not cached between accounts.

## Steps

Each step is finished, checked and committed before the next one starts.

- [x] **Step 0. Save the finished work.** Commit the current changes, because this plan touches the same files.
- [x] **Step 1. One design.** Build the shared component and move every page that has cards now to it. Reduce Manage Events, Event reports, Participants and Programme reports to four cards. Match the Event reports cards to its filter; they are described as filters today but do nothing. Apply the pattern rule. Write the rules in `client/AGENTS.md`.
- [x] **Step 2. Review pages.** Start with Membership Requests, because it has the most complex access rules. Then the other seven.
- [x] **Step 3. People and Organizations / Institutions.** Check which numbers are reliable for Volunteers and Coordinators, agree them, then build.
- [x] **Step 4. Knowledge Base.** Add the "Review due" filter and the cards.
- [x] **Step 5. Final check.** Open every changed page for each role, update the API, feature and status guides, and record the decision in `decisions/README.md`.

## Checks for every step

- **Access:** server tests compare the counts with the list for an administrator, a Cluster Coordinator, a Dzongkhag Coordinator and someone without permission. Records outside the person's area are never counted.
- **Number equals list:** a test for every card on a list page.
- **Behaviour:** client tests for the numbers, loading, failure and an empty page, and that cards are not buttons. Counts refresh after a review decision.
- **Look:** light and dark, phone, 1280 px with Vimo open, and large screens. Long labels and large numbers fit.
- **Speed:** the list does not wait for the counts.
- Related tests, type check, lint, formatting and the production build pass.
