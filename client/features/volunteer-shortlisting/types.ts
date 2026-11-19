export type Shortlist = {
  id: string
  name: string
  purpose: string
  status: "ACTIVE" | "ARCHIVED"
  version: number
  volunteer_count: number
  created_at: string
  updated_at: string
}
export type Candidate = {
  user_id: string
  username: string
  name: string
  location: string | null
  shortlisted: boolean
}
export type ShortlistInput = { name: string; purpose: string }
