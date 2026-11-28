# 0003: Give owners a dedicated organization workspace

Accepted and implemented 31 October 2026.

## Context and decision

The profile showed organization approval in both Organization and Participation, while the participation editor repeated affiliation setup. Owners needed a place to follow join requests and organization proposals, respond to feedback, and leave or change affiliations after onboarding.

`/dashboard/my-organizations` is a personal sidebar destination, also linked from the profile's organization summary. Memberships shows current affiliations and pending join requests, with a past-membership filter. Requests tracks proposals to add organizations to the directory. Both lists use owner-scoped server pagination. Request details and revision/resubmission use `/dashboard/my-organizations/requests/[id]`.

The profile completion wizard still collects the initial affiliation. Its standalone organization editor becomes the join/request form and returns to the workspace after submission. Guardian consent has its own focused editor at the existing profile participation URL. The profile consent summary no longer repeats affiliation approval.

## Consequences

The existing affiliation and proposal services, permissions, owner checks, state transitions, audit records, private files and notification workflows remain authoritative. An organization proposal's approval lists the organization; joining is a separate owner action. Joining another organization does not demote an existing active primary affiliation while approval is pending. Owners may withdraw a pending join request, leave an active affiliation, select another active affiliation as primary, or rejoin later; historical records remain.

Migration `20261031_0060` adds nullable membership review time and feedback. Earlier rejection comments were not stored and cannot be reconstructed. Proposal action history remains in its existing table. Owner query caches include account identity and are invalidated together with profile/onboarding data after successful changes.
