# 0004: Explicit membership decisions and runtime review routing

Accepted and implemented in source: 1 November 2026.

Organization join requests need a distinct rejection state, actionable correction feedback and exact organization responsibility. Membership review therefore uses PENDING → ACTIVE / REVISION_REQUIRED / REJECTED, retained action history, and versioned decisions/resubmissions. Request changes is limited to correcting profile/programme/evidence information; it does not silently replace the requested organization.

Use the live organization coordinator assignment with explicit permissions, plus admin oversight and admin fallback notifications. Runtime, audited, versioned settings choose coordinator/admin routing and membership/consent requirements; environment values remain defaults until first configuration. Approval and guardian-consent verification remain separate decisions because approval of an affiliation does not establish valid evidence.

Authorize the exact request before projecting applicant details. Reusing the general active-member directory would hide pending applicants or require unnecessarily broad access. Reuse existing private-file authorization, HTML sanitizer, transaction/audit/outbox and shadcn/catalog layouts. Row locks and optimistic versions prevent competing decisions; bounded sanitized rich reasons retain a plain-text representation for older readers.

Consequences: migration `20261101_0061` and matching services/workers must ship together. Policy changes affect current scope and eligibility without automatically approving pending requests. General directory permissions remain unchanged. See [the workflow guide](../docs/MEMBERSHIP_REVIEW.md) for API and rollout limits.
