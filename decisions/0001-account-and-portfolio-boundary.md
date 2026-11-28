# Separate account identity from private programme portfolios

Accepted: 30 October 2026.

The owner-facing page split below is revised by [0002](0002-combined-owner-profile.md). The database, API and administrative authorization boundary remains unchanged.

Account administration previously mixed sign-in identity, demographic fields, qualification, term and organization synchronization. Volunteers and coordinators reuse personal information, but identity administration and programme review require different authorization and workflows.

Keep Profile/Account Settings separate from Portfolio. Profile handles account identity and security. Portfolio handles shared personal/contact and programme information. Both coordinator applicants and volunteers complete personal information there. Coordinator applications reuse it and retain only appointment-specific details. Staff access portfolios through their volunteer/coordinator directories; account-read permission does not imply programme-read permission.

Use a single `user_portfolios` table, unique per user, for qualification, term, motivation, education, skills and interests. Retain shared demographic/contact fields in `user_profiles` behind portfolio APIs. Reuse canonical memberships, consent and appointments, preserving approval history and file authorization. Do not copy organization names into account fields or create separate volunteer/coordinator copies of personal data. Programme editing does not grant roles or approve programme records.

Separate pages give identity tasks a short, stable surface and allow staff to review programme records without account-management rights. The portfolio is private; this decision does not create public CVs or claim attendance, hours, awards or achievements.

Migration `0054` and the new client/backend contracts must be deployed together. Existing duplicate text columns are removed; a rollback requires the verified pre-upgrade database backup. Area-scoped account managers cannot use account creation to manufacture programme scope. See [the implementation guide](../docs/PORTFOLIOS.md) for endpoint and validation details.
