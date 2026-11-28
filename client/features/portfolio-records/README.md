# Skills and achievements

Owner workspace, evidence forms, staff review and achievement category administration.
See [the workflow, schema and API guide](../../../docs/SKILLS_AND_ACHIEVEMENTS.md).
Pages reuse catalog layout widths, shadcn controls, private document preview,
sanitized review dialogs and shared history. Requests use the authenticated client;
query keys include the viewer through `useManagementQuery`. Mutations invalidate
owner/staff records, category usage and portfolio projections.

Profile composition uses `ProfileRecords` with the backend's visible-record
projection and verification indicator. Do not restore the former free-text profile skills input or show pending
submissions as verified profile content.
