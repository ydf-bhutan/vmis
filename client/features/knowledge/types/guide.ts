export type GuideGroup =
  | "ACCOUNT"
  | "ACTIVITIES"
  | "PEOPLE"
  | "COMMUNICATION"
  | "ADMINISTRATION"
  | "CATALOGS"

export type GuideState = "ORIGINAL" | "EDITED" | "UPDATE_AVAILABLE" | "OFF"

export type GuideSummary = {
  id: string
  title: string
  group: GuideGroup
  state: GuideState
  url: string
  /** Only people who may open the page get this guide. */
  limited: boolean
  updated_at: string | null
}

export type Guide = GuideSummary & {
  content: string
  is_active: boolean
  is_edited: boolean
  has_update: boolean
  original_title: string
  original_content: string
  updated_by_name: string | null
  revision: number
}

export type GuideInput = Pick<
  Guide,
  "title" | "content" | "is_active" | "revision"
>

export type GuideFilters = {
  page: number
  search: string
  group: GuideGroup | "ALL"
  state: GuideState | "ALL"
}
