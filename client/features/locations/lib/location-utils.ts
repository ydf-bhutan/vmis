import type {
  LocationType,
  ParentRule,
  StatusFilter,
} from "@/features/locations/types"

export function queryString(params: object = {}) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "")
      query.set(key, String(value))
  }
  const result = query.toString()
  return result ? `?${result}` : ""
}
export function readableLabel(value: string) {
  return value
    .toLowerCase()
    .split(/[_\s-]+/)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ")
}
export function statusParams(status: StatusFilter) {
  return status === "all"
    ? { include_inactive: true }
    : { is_active: status === "active" }
}
export function allowedParentTypes(
  type: LocationType | undefined,
  types: LocationType[],
  rules: ParentRule[]
) {
  if (!type) return []
  // Match the backend: configured rules take precedence; without rules, levels determine valid edges.
  return types.filter(
    (parent) =>
      parent.country_id === type.country_id &&
      parent.level_order < type.level_order &&
      (rules.length === 0 ||
        rules.some(
          (rule) =>
            rule.parent_type_id === parent.id && rule.child_type_id === type.id
        ))
  )
}
export function canBeRoot(typeId: string, rules: ParentRule[]) {
  return !rules.some((rule) => rule.child_type_id === typeId)
}
export function nextCascadePath(
  path: string[],
  index: number,
  id: string | null
) {
  return id ? [...path.slice(0, index), id] : path.slice(0, index)
}
export function errorMessage(error: unknown) {
  return error instanceof Error
    ? error.message
    : "The request could not be completed. Please try again."
}
