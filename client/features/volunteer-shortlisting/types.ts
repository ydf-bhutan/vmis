export type Shortlist = {
  id: string
  name: string
  purpose: string
  status: "ACTIVE" | "ARCHIVED"
  version: number
  volunteer_count: number
  created_at: string
  updated_at: string
  selection?: SelectionRun | null
}
export type Candidate = {
  user_id: string
  username: string
  name: string
  location: string | null
  shortlisted: boolean
  verified_participation_hours: string | null
  verified_coordinator_hours?: string | null
}
export type ShortlistInput = { name: string; purpose: string }

export type SelectionRun = {
  id: string
  method: "all" | "draw"
  eligible_count: number
  selected_count: number
  capacity: number | null
  applied_at: string
}

export type SelectionPolicy = {
  version: number
  previous_run_id?: string
  method: SelectionRun["method"]
  capacity: number | null
  criteria: Record<string, string>
  rationale: string
}

export type ShortlistChatRef = {
  conversation_id: string
  turn_id: string
  create: boolean
}

export type ShortlistChatHistory = {
  reference: (id?: string) => ShortlistChatRef
  saved: (ref: ShortlistChatRef) => void
}

export type SelectionPreview = {
  digest: string
  eligible_count: number
  selected_count: number
  missing_evidence_count?: number
  criteria_labels: Record<string, string>
}
