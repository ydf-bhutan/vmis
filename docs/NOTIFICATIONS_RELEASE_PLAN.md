# Notifications and email: release plan

This file tracks the work that takes VMIS notifications and email to production. Update it in the same change as the code.

**Last updated:** 31 December 2026
**Now:** steps 1 to 8 and 10 are built and tested. Nothing is deployed.
**Next:** step 9. The checks that can run on a local computer are finished. The rest needs a test server, real data or a person.

| Step | Work | Items | Status |
| --- | --- | --- | --- |
| 0 | Fewer duplicate emails and better reminders | 5 changes | **Done** |
| 1 | Reliability | 1–5 | **Done** |
| 2 | Missing notifications | 8–12 | **Done** |
| 3 | Bug fixes | B1–B10 | **Done** |
| 4 | Urgent email first, no outdated email | 13–17 | **Done** |
| 5 | Less email, and two emails that are missing | 18–26 | **Done** |
| 6 | Security and role changes | 27–33 | **Done** |
| 7 | Useful in-app notices | 34–39 | **Done** |
| 8 | Admin tools | 40–42 | **Done** |
| 9 | Release checks | R1–R10, 6, 7 | Started |
| 10 | Changes nobody was told about | 45–56 | **Done** |
| Later | After launch | 43, 44 | Later |

Step 9 must be finished before launch. The rest improves the service but does not block a launch.

**Status words.** *Done*: built, tested and documented. *Started*: some items are done. *To do*: not started. *Needs you*: needs an account, a domain or a person outside the code. *Decide*: waiting for a decision.

## How each step is worked

1. Check the item against the current code. The code wins if this file disagrees.
2. Build it with the existing notification service, outbox and queues.
3. Add tests for the people who should be told, those who should not, repeats and failures.
4. Run the affected tests, lint, types and formatting. Database tests use a disposable database only.
5. Update the guides, then the status and [change log](#change-log) here.
6. Commit the step separately, once approved.

A bug found along the way gets the next B number and is fixed before the step closes, or is scheduled here with a reason.

## Decisions needed

| # | Question | Suggested answer | Blocks |
| --- | --- | --- | --- |
| D1 | Should publishing an announcement send email? | Not yet. Announcements already show in a dashboard banner. If email is wanted, add an "Also send by email" option for urgent ones after D3, because one announcement can use the whole daily limit. | — |
| D2 | Who is told about an event report when the Dzongkhag has no active coordinator? | **Decided:** admins, with a note that the area has no coordinator. | — |
| D3 | Which email provider for launch? | Decided on 30 December 2026: a paid Google Workspace account. The limit is now 1,800 emails a day, with 200 kept for account emails. Before launch, confirm that Google allows the account 2,000 a day. | 43 |
| D4 | Do reviewers want a daily summary email? | Leave it until reviewers ask. | 44 |

## Step 0: fewer duplicate emails and better reminders

**Done**, commit `d82ee1d1` on `feat/notification-delivery`.

- [x] Review requests share one email per reviewer after 10 minutes.
- [x] "We received your…" messages are in-app only.
- [x] Notifications name the applicant and use clearer wording.
- [x] Late registrants get a reminder, and same-day events share one reminder email.
- [x] Long event names no longer block background jobs.

## Step 1: reliability

**Done**, commit `9c6b5c1e`.

- [x] **1.** Emails wait for as long as the mail server is unreachable, without using attempts or quota. One failing email gets 10 attempts over about 3 hours.
- [x] **2.** Email managers get an in-app alert when sending stops, the limit delays email for hours, or emails fail.
- [x] **3.** Both email workers have health checks, included in `/health/worker`.
- [x] **4.** A CI job runs the email, notification, concurrency and SMTP tests.
- [x] **5.** The deployment guide no longer suggests `EMAIL_ENABLED=false`.

Not yet proven: the Redis permissions, container health checks and CI job have not run, because Docker was unavailable. See R2 and R3.

## Step 2: missing notifications

**Done**, commit `1a2c1ef7`.

- [x] **8.** An event edited without approval → registered volunteers. In-app, plus email when the name, schedule, place, allowance or service hours change. VMIS locks everything on that list except the name once someone registers.
- [x] **9.** New event submitted → event approvers. In-app and the grouped reviewer email.
- [x] **10.** Certificate request submitted → certificate reviewers. In-app and the grouped reviewer email.
- [x] **11.** Event report first submitted → reviewers for that stage. In-app.
- [x] **12.** Proposed changes rejected → the person who proposed them. In-app and email.

## Step 3: bug fixes

**Done**, commit `9faab6c1`. Each fix has its own test.

| # | Priority | Problem | Fix | Status |
| --- | --- | --- | --- | --- |
| B1 | High | An event with more than 500 registered or waitlisted volunteers cannot be cancelled. `cancel_event` passes everyone to a field limited to 500. | Pass one recipient and let `_notify_recipients` send in groups, as the other event notices do. Test with 501. | **Done** |
| B2 | High | A tab or line break in an event name is accepted, but email subjects reject it. Approving or cancelling that event fails, and so does its reminder. | Clean the name when it is saved. Clean subjects too, for events already stored. | **Done** |
| B3 | High | Background maintenance runs as one chain. If one part fails (such as B2's reminder), certificates, image processing and clean-up after it never run. | Run each part separately, log which failed, and report the worker as unhealthy while any part keeps failing. | **Done** |
| B4 | Medium | One workflow event that fails in an unexpected way undoes its whole batch and is retried forever, holding up other notifications. | Set the failing event aside with an error code and limited retries. Continue with the rest. | **Done** |
| B5 | Medium | Failed or stuck workflow events alert nobody. The new alerts only cover emails. | Add both to `delivery_issues` in `monitoring.py`. | **Done** |
| B6 | Medium | The maintenance worker has no container health check, and `/health/worker` ignores it. | Use its existing `maintenance-healthy` key in both places. | **Done** |
| B7 | Low | If saving an email alert fails, `/health/worker` can report healthy during an outage. | Record the delivery state before sending the alert, and do not treat an unknown state as healthy. | **Done** |
| B8 | Low | When proposed event changes are approved, the person who proposed them is not told. | Send them an in-app notice. | **Done** |
| B9 | Medium | Event reports waiting for a Dzongkhag coordinator reach nobody if that area has none. | Apply decision D2. | **Done** |
| B10 | High | A Dzongkhag coordinator could not save a Dzongkhag-wide event again after reopening it, and an admin could not approve its proposed changes. Both failed with "Select at least one assigned event audience". | Accept the coordinator's own Dzongkhag as the audience. Anything outside their area is still refused. | **Done** |

B10 was found while testing B8. The database change for B4 is migration `20261229_0176`.

### Bugs already fixed

- [x] Event emails showed formatting code in the place, such as `<p>Town hall</p>`.
- [x] Event names near the 255-character limit made submitting or approving changes fail.
- [x] A long event name stopped reminders and the background work after them.
- [x] Volunteers who registered less than 24 hours before an event got no reminder.
- [x] A mail server outage of about 10 minutes made emails fail for good.

## Step 4: urgent email first, no outdated email

**Done**, commit `cd9ec9e5`.

- [x] **13.** Cancellations, date or place changes, and "A place opened for you" are sent before routine email. Account email stays first.
- [x] **14.** Event emails are checked again just before sending. They are dropped if the event is over or cancelled, or the volunteer has left. A cancellation is sent until the event's planned end, not its start, so that people on a multi-day event still hear about it.
- [x] **15.** Repeated edits to one event share one email after 10 minutes. Date and place changes are sent at once. Approved changes follow the same rules as other edits, so changes that do not affect volunteers, such as more places, no longer send them anything.
- [x] **16.** Several decisions for the same applicant share one email after 10 minutes. Only the latest decision on each submission is listed.
- [x] **17.** Once a request is decided, withdrawn or cancelled, it is marked read for every reviewer. This covers applications, consents, affiliations, skills and achievements, events, event changes, certificate requests, event reports and public coordinator profiles.

**Checked:** a cancellation overtakes a queue of 300 routine emails, and three quick edits send one email.

## Step 5: less email, and two that are missing

**Done**, commit `1e842a66`.

Make in-app only:

- [x] **18.** You cancelled your own application or request.
- [x] **19.** Skill or achievement published without review.
- [x] **20.** Affiliation approved automatically. Manual approvals must still send email.
- [x] **21.** Joined the waitlist.
- [x] **22.** Certificate request approved. Rejections still send email.

Move into the grouped reviewer email:

- [x] **23.** Public coordinator profile submitted (`public_coordinators/services/public_coordinators.py`).
- [x] **24.** Changes to a published event need approval (`update_draft` in `events/services/event_drafts.py`).

Add email:

- [x] **25.** Event report returned for corrections → the person who submitted it. Dropped if they have already submitted it again. The reason itself stays in VMIS.
- [x] **26.** Event report submitted or resubmitted → the grouped reviewer email. If the Dzongkhag has no active coordinator, admins are told in-app only, because they cannot review the report.

Items 23, 24 and 26 now use the same review path as applications, so they follow the "Applications and reviews" notification setting and are cleared for every reviewer once handled.

## Step 6: security and role changes

**Done**, commit `5a42b2f3`.

- [x] **27.** Password changed, or two-factor turned on or off → email that cannot be turned off (`auth/services/account_notices.py`). A password reset with an emailed link counts too.
- [x] **28.** An admin changes someone's email address → email to the old address (`users/services/management.py`). Only if that address had been verified, and without showing the new one.
- [x] **29.** Account suspended or reactivated → email (`set_user_status`).
- [x] **30.** Coordinator role assigned, replaced or ended by an admin → in-app and email (`coordinators/services/assignments.py`). Cannot be turned off.
- [x] **31.** Removed from an Organization / Institution → in-app and email (`remove_member`). The reviewer's reason stays out.
- [x] **32.** Reviews waiting about 3 days → one combined reminder per reviewer, in-app and email (`notifications/services/review_reminders.py`). Sent once per request, at 9 AM.
- [x] **33.** Certificate generation failed → in-app to the reviewer who approved it (`certificate_generation.py`).

The email renderer now has two narrow exceptions: a deactivated account is told it was deactivated, and a replaced address is told once. Account emails contain no password, code or sign-in link.

No migration is needed.

## Step 7: useful in-app notices

**Done**, commit `67c9406d`.

- [x] **34.** Event registration confirmed.
- [x] **35.** Lost a waitlist place because no longer eligible. Schedule conflicts already sent a notice.
- [x] **36.** Added as an event contributor or manager (`service_hours/services/contributions.py`). Contributors who do not manage the event are taken to Service Progress, because they cannot open its page.
- [x] **37.** Event finished and feedback is open. Only volunteers who attended and have not answered. Sent when attendance is confirmed, up to 14 days after the event.
- [x] **38.** Badge earned (`service_hours/services/service_hours.py`).
- [x] **39.** Announcement published. No change: the dashboard already shows unread announcements in a banner with a count, so a bell notice would repeat it. Email is still open under D1.

All are in-app only. No migration is needed.

## Step 8: admin tools

**Done**, commit `a02daffb`.

- [x] **40.** "Send test email" button in Email Settings, sent only to the signed-in admin's own address. Limited to one a minute. The page then shows whether the mail server accepted it, or the reason it did not.
- [x] **41.** List of failed emails with Retry, on the same page. It shows the person, what the email was and the reason in plain words. People who can read emails but not change settings see only this list.
- [x] **42.** Replies go to info@bhutanyouth.org, changeable in Email Settings. Messages are marked as automatic so that out-of-office replies do not come back.

Checked with a keyboard and at phone size in a real browser. The names and live messages that a screen reader uses were checked by tests. *Needs you:* a short listen with a real screen reader and a look on a real phone, as part of R8.

No migration is needed. Before rolling back to an older version, restore the environment defaults in Email Settings (see [deployment](DEPLOYMENT.md#email-settings-and-google-workspace)).

## Step 9: release checks

VMIS is ready for production when every line here is ticked, with the date and result in the change log.

- [x] **R1.** CI runs every backend test folder, in six groups with PostgreSQL and Redis. New integration folders are included by themselves. The same six groups passed on a local computer on 30 December 2026, and on GitHub the same day.
- [x] **R2.** All CI jobs pass on GitHub: server, client and browser tests. Passed on 30 December 2026 for commit `68a5b16b` on `main`.
- [ ] **R3.** A test server runs the full production setup. Redis permission tests pass and every container reports healthy.
- [ ] **R4.** Migrations run on a copy of the real data. A database and file backup is restored successfully. *Tried with made-up data:* a database backup was restored with identical contents, and the new migration was undone and applied again without changing data. Still to do: real data and the file backup. *Needs you.*
- [ ] **R5.** Failure tests on the test server: stop the mail server for 30 minutes, restart Redis, and stop each worker. No email is lost, alerts arrive, and everything recovers. *Rehearsed on a local computer:* mail was down for 12 minutes, Redis was restarted empty, and Beat and the dispatch and email workers were each stopped and started. No email was lost or sent twice, no attempts were used, the admin alert arrived, and sending resumed 77 seconds after mail returned. No worker was stopped in the middle of sending an email. Still to do: the full test on the test server, including the maintenance worker.
- [ ] **R6.** Load test: cancel an event with 600 volunteers. The cancellation succeeds, and account emails still arrive on time. *Rehearsed on a local computer with raised limits:* cancelling took 0.8 seconds, all 600 volunteers got their email, and an account email went out in 1.2 seconds with 519 emails waiting. The production limits are now 1,800 emails a day and 60 a minute, for a paid Google Workspace account, so 600 emails should take about 12 minutes. A trial or new account limited to 500 a day would need about two days. Still to do: the test server.
- [ ] **R7.** An outside monitor watches `/health/ready` and `/health/worker`. *Needs you.*
- [ ] **6.** SPF, DKIM and DMARC are set for the sending domain. *Needs you.*
- [ ] **7.** Real emails reach Gmail and Outlook inboxes, not spam, and look right on a phone. *Needs you.*
- [ ] **R8.** One full run for each role, from sign-up to certificate, checking every bell and email on the way.
- [x] **R9.** Security review of all changes in this plan. No secrets or private details in emails, logs or alerts. Every change was read again on 30 December 2026: permissions, reviewer scope, email contents, logs and database queries. No problems found. This was done by the same assistant that wrote the code, so a second reviewer is still useful.
- [x] **R10.** Guides match what was built, including [current status](PROJECT_STATUS.md). The [rollback steps](DEPLOYMENT.md#roll-back-the-email-release) are written down and were tried once on a local computer: the older release started on the new database and sent email, and the new release then took over again. The trial also showed why the steps are needed: without them the older release sends no email, and it cancels new kinds of email that are still waiting.

**When deploying:** apply migrations through `20261230_0177` first, then stop the old email workers and update Redis, Beat, the API and all workers together. An older worker ignores the new review notices for events, event changes, reports, certificates and public profiles, cancels the new account and reminder emails, and the new health checks need the new Redis permissions. A saved Email Settings value or an existing `EMAIL_MAX_ATTEMPTS` overrides the new limit of 10.

## Step 10: changes nobody was told about

**Done.** Every change that affects a person's account, role, records or work was compared with the notices they get. These had none. All use the existing queue, and reviewers get them in their shared email.

Accounts:

- [x] **45.** Account deleted by an admin → email to the person. The admin's reason stays out, and older waiting emails are cancelled, so they get one email.
- [x] **46.** Account deleted by its owner → email, in case it was not them.
- [x] **47.** Role changed by an admin → in-app and email. Cannot be turned off.
- [x] **48.** Username changed by an admin → email. The new username is not shown.
- [x] **49.** An invited person's address is corrected → a new invitation goes to the new address. Before, the old link stopped working and nothing was sent.
- [x] **50.** A recovery code is used to log in, or an administrator account is recovered with the server command → email.

Stories, events and reports:

- [x] **51.** Testimonial submitted → moderators, in-app and the shared reviewer email. The decision → its author, in-app and email.
- [x] **52.** Coordinator hours submitted → the event's organizer and co-managers, in-app. The decision → the coordinator, in-app, plus email when they need to act or the hours were not accepted.
- [x] **53.** Event cancelled → its organizer and co-managers, in-app and email. Removed as an event manager → in-app.
- [x] **54.** Programme report waiting to be forwarded → the Dzongkhag coordinator, in-app and the shared reviewer email. Received → admins, in-app. Forwarded → its author, in-app.
- [x] **55.** Organization / Institution suspended or active again → its coordinator, in-app and email; members, in-app.
- [x] **56.** Verified service hours removed → the volunteer, in-app. Checked in the background after an hour, so a corrected mistake sends nothing.

No migration is needed. Update the API and all workers together: an older worker cancels the new account emails and ignores the new review requests.

## After launch

- [ ] **43.** Provider with bounce tracking, or Google's SMTP relay for a higher limit. Needed if VMIS gets close to 1,600 routine emails a day.
- [ ] **44.** Optional daily summary for reviewers. *Decide: D4.*

## Staying silent on purpose

These send nothing, by choice: registration closing or reopening, leaving an Organization / Institution yourself, changing your primary one, each attendance scan, event edits that only change capacity, deadline, skills or banner, changes to what a role allows, and a login lock after wrong passwords, because anyone could trigger that email.

## Change log

| Date | Change | Checks |
| --- | --- | --- |
| 31 December 2026 | Step 10 built: people are told about deleted accounts and other changes that were silent (items 45–56). No migration. | 1,567 unit tests, the contract, database and Redis tests and the client tests pass, with lint and types. Not run locally: browser tests, containers and the Redis access-rule tests. |
| 30 December 2026 | Live update limit raised from 250 to 1,000 tabs. Live updates no longer reload every profile, and refreshes and reconnects are spread out. | Load test on a local computer with one API process and 1,000 tabs: a notice to everyone took 20 seconds with no errors; before the change, 164 of 715 requests failed. After a forced restart, about 900 tabs were live again within a minute and pages kept working. To repeat on the test server as part of R6. |
| 30 December 2026 | In-app notifications reviewed and five problems fixed: the API now stops on time while bells are connected, new connections no longer miss a notice, silent connections are replaced, "Mark all read" leaves later arrivals unread, and polling also refreshes the open list. | 1,540 unit tests, 971 contract tests, 50 related database and Redis tests and 723 client tests pass, with lint and types. Not run: browser tests, containers. |
| 30 December 2026 | R2 finished. Two fixes were needed: a browser test that left a page too early, and people being signed out when they reload during session renewal (migration `20261230_0177`). | All CI jobs pass on GitHub for `68a5b16b`: client, seven server jobs and 33 Chromium browser tests. |
| 30 December 2026 | R9 and R10 finished. R4, R5 and R6 rehearsed on a local computer with made-up data. Rollback steps added to the deployment guide. | Client lint and production build pass, and all 32 Chromium browser tests pass. The rehearsals and the rollback trial used real Beat, dispatch and email workers and a test mail server. Not run: containers, production Redis permissions, real email, real data. |
| 30 December 2026 | R1: CI now runs every backend test. This showed that one Vimo chat test, never run by CI, was out of date; the test is fixed and the app was correct. | The six groups run locally: 1752 tests pass, 15 skipped (live file storage, Qdrant, production Redis permissions, optional API tools). This now includes the tests that need Redis. |
| 30 December 2026 | Step 8 built. | Backend: 1538 unit tests, 972 contract tests and 760 database tests pass, with lint and types. Client: 356 unit and 360 screen tests, lint and types; 14 timed out under load and passed when run again. The page was tested in Chromium at desktop and phone size. Not run: tests that need Redis or file storage, containers, client build. |
| 30 December 2026 | Step 7 built. | Backend: 1536 unit tests, 968 contract tests and 754 database tests pass, with lint and types. Not run: tests that need Redis or file storage, containers. |
| 30 December 2026 | Step 6 built. | Backend: 1,536 unit tests, 968 contract tests and 749 database tests pass, with lint and types. Not run: tests that need Redis or file storage, containers. |
| 30 December 2026 | Step 5 built. | Backend: 1,507 unit tests, 968 contract tests and 735 database tests pass, with lint and types. Not run: tests that need Redis or file storage, containers. |
| 29 December 2026 | Step 4 built. | Backend: 1,483 unit tests, 968 contract tests and 734 database tests pass, with lint and types. Not run: tests that need Redis or file storage, containers. |
| 29 December 2026 | Step 3 built, with B10 added. | Backend: 1,483 unit tests, 968 contract tests and 730 database tests pass, with lint and types. The migration was applied, undone and applied again on a disposable database. Not run: tests that need Redis or file storage, containers. |
| 29 December 2026 | Full check of the working tree with steps 0–2. | Backend: 1,480 unit and SMTP tests, 967 contract tests and 698 database tests pass. Client: 711 tests, lint and types pass. Not run: tests that need Redis or file storage, browser tests, client build, containers. |
| 29 December 2026 | Plan created. Bugs B1–B9 added from a code review. | — |
| 29 December 2026 | Step 2 built. | Included in the full check. |
| 29 December 2026 | Step 1 built. | Included in the full check. |
| Earlier | Step 0 committed as `d82ee1d1`. | Backend tests passed. |

See also [email delivery](../server/docs/email.md), [notifications](../server/docs/notifications.md) and [deployment](DEPLOYMENT.md#email-settings-and-google-workspace).
