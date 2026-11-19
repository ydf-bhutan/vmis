import type { Candidate } from "../types"

export function selectedMembers(
  rows: readonly Candidate[],
  selected: ReadonlySet<string>,
  shortlisted: boolean
) {
  return rows
    .filter(
      (row) => selected.has(row.user_id) && row.shortlisted === shortlisted
    )
    .map((row) => row.user_id)
}
export function toggleSelection(
  current: ReadonlySet<string>,
  id: string,
  checked: boolean
) {
  const next = new Set(current)
  if (checked) next.add(id)
  else next.delete(id)
  return next
}
