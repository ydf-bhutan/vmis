export type VolunteerTerm = {
  id: string
  name: string
  description: string | null
  duration_years: number
  is_active: boolean
  created_at: string
  updated_at: string
}

export type VolunteerTermInput = {
  name: string
  description: string | null
  duration_years: number
}

export type VolunteerTermStatusInput = { is_active: boolean }
