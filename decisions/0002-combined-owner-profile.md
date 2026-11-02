# Combine the owner profile and portfolio destination

Accepted: 30 October 2026. Revises the frontend page split in [0001](0001-account-and-portfolio-boundary.md); the account/programme data and authorization boundary remains in force.

The owner-facing Profile page duplicated identity already shown in the private portfolio. Users had to choose between two destinations for closely related information about themselves. No public, independently shareable portfolio is implemented.

Use one **My profile** destination at `/dashboard/profile` for identity, personal/contact details, education, interests, motivation, affiliations, consent and coordinator appointments. Provide section-specific editors and a data-driven completion prompt. Use a separate **Account settings** destination for sign-in identifiers and security. Registration returns to the combined profile and preserves coordinator application intent through subsequent edits.

Keep account and programme APIs, permissions, canonical relationships and staff directories separate. Name edits and username edits PATCH only their respective fields. Combining navigation must not let an account reader access programme information or let programme editing grant roles or review records.

Old portfolio, participation-setup and photo links redirect to canonical profile routes. User menus expose one profile destination. A future public achievement portfolio can be designed separately when its sharing and verification requirements are implemented.
