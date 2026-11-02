import type { Portfolio } from "../types"

export function programmeDraft(data: Portfolio) {
  const p = data.participation
  return {
    term: p?.volunteer_term_id ?? "",
    qualification: p?.qualification_id ?? "",
    education: p?.education_details ?? "",
    interests: p?.interests.join(", ") ?? "",
  }
}

export type ProgrammeDraft = ReturnType<typeof programmeDraft>

export function programmeInput(data: Portfolio, draft: ProgrammeDraft) {
  const values = (value: string) => [
    ...new Set(
      value
        .split(",")
        .map((v) => v.trim())
        .filter(Boolean)
    ),
  ]
  const interests = values(draft.interests)
  if (
    [interests].some(
      (list) => list.length > 50 || list.some((v) => v.length > 100)
    )
  )
    throw new Error(
      "Use up to 50 entries, with no more than 100 characters each."
    )
  if (draft.education.trim().length > 2000)
    throw new Error("Use no more than 2,000 characters for each description.")
  return {
    ...(draft.qualification !== (data.participation?.qualification_id ?? "")
      ? { qualification_id: draft.qualification || null }
      : {}),
    ...(draft.term !== (data.participation?.volunteer_term_id ?? "")
      ? { volunteer_term_id: draft.term || null }
      : {}),
    education_details: draft.education.trim() || null,
    interests,
  }
}
