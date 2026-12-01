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

export type RankingSignal =
  | "verified_hours"
  | "attended_events"
  | "preferred_location"
  | "event_threshold"

export type RankingPreferences = {
  preferred_location_id?: string | null
  preferred_min_events?: number | null
}

export type SelectionRun = {
  id: string
  method: "all" | "draw" | "ranked"
  eligible_count: number
  selected_count: number
  capacity: number | null
  waitlist_capacity?: number | null
  applied_at: string
  ranking?: RankingSignal[]
  preference_labels?: Record<string, string>
  algorithm?: string | null
}

export type SelectionPolicy = {
  version: number
  previous_run_id?: string
  method: SelectionRun["method"]
  capacity: number | null
  waitlist_capacity?: number | null
  criteria: Record<string, string>
  rationale: string
  ranking?: RankingSignal[]
  preferences?: RankingPreferences
}

export type TieResolution = {
  tie_choices?: string[]
  delegate_tie?: boolean
  waitlist_tie_choices?: string[]
  delegate_waitlist_tie?: boolean
}

export function waitlistedCount(run: SelectionRun) {
  const remaining = run.eligible_count - run.selected_count
  return Math.min(remaining, run.waitlist_capacity ?? remaining)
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
  waitlisted_count?: number
  missing_evidence_count?: number
  criteria_labels: Record<string, string>
  ranking?: RankingSignal[]
  preference_labels?: Record<string, string>
  tie_count?: number
  tie_places?: number
  tie_candidates?: { id: string; username: string; name: string }[]
  waitlist_tie_count?: number
  waitlist_tie_places?: number
  waitlist_tie_candidates?: SelectionPreview["tie_candidates"]
}
