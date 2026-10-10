# Architecture decision records

No historical ADRs are reconstructed in this review. Source and existing reports establish mechanisms, but do not reliably establish the original alternatives, decision owner or approval rationale. Observed architecture belongs in [ARCHITECTURE.md](../ARCHITECTURE.md); do not label reverse-engineered assumptions as accepted decisions.

For a meaningful new decision, add `ADR-NNNN-short-title.md` and link it from the relevant guide. Keep it small and preserve superseded records.

```md
# ADR-NNNN: Decision title

## Status

Proposed / Accepted / Superseded

## Context

Concrete problem, constraints and evidence.

## Decision

Chosen approach; record approval/owner/date where known.

## Consequences

Benefits, costs, limits and alternatives considered.

## Evidence

Relative links to implementation, requirements and validation.
```

Use Proposed until the responsible owner accepts it. Update dependent docs on implementation, and link replacement records when superseded. Do not create ADRs for trivial styling or pretend a planned AI/deployment design already exists.
