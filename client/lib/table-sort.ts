export type SortDirection = "asc" | "desc"

export const nextSortDirection = (direction: SortDirection): SortDirection =>
  direction === "asc" ? "desc" : "asc"

export const ariaSort = (direction?: SortDirection) =>
  direction === "asc"
    ? ("ascending" as const)
    : direction === "desc"
      ? ("descending" as const)
      : ("none" as const)
