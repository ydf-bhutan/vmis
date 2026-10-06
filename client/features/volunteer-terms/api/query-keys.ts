export const volunteerTermKeys = {
  all: ["volunteer-terms"] as const,
  list: () => [...volunteerTermKeys.all, "list"] as const,
  detail: (termId: string) => [...volunteerTermKeys.all, "detail", termId] as const,
}
