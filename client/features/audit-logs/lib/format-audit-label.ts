export function formatAuditLabel(value: string) {
  return value
    .replaceAll("_", " ")
    .replace(/\borganizations?\b/gi, (match) =>
      match.toLowerCase() === "organizations"
        ? "Organizations / Institutions"
        : "Organization / Institution"
    )
}
