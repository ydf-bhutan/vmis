import type { Portfolio } from "../types"

export function programmeDraft(data: Portfolio) {
  const p = data.participation
  return {
    term: p?.volunteer_term_id ?? "",
    qualification: p?.qualification_id ?? "",
    education: p?.education_details ?? "",
  }
}

export type ProgrammeDraft = ReturnType<typeof programmeDraft>

export function programmeInput(data: Portfolio, draft: ProgrammeDraft) {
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
  }
}
