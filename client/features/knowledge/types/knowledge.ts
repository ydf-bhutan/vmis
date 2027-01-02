export type KnowledgeStatus =
  | "PROCESSING"
  | "READY_TO_REVIEW"
  | "NEEDS_ATTENTION"
  | "PUBLISHED"
  | "ARCHIVED"

export type KnowledgeKind = "FILE" | "ARTICLE"

export type KnowledgeRole = { id: string; name: string }

export type KnowledgeWarning = { code: string; pages: number[] }

export type KnowledgeVersion = {
  id: string
  number: number
  status: "PROCESSING" | "READY" | "FAILED"
  error_code: string | null
  warnings: KnowledgeWarning[]
  /** A person corrected the text that was read from the file. */
  corrected: boolean
  page_count: number | null
  file_name: string | null
  file_size: number | null
  created_by_name: string | null
  created_at: string
  processed_at: string | null
}

export type KnowledgeSummary = {
  id: string
  title: string
  category: string
  kind: KnowledgeKind
  status: KnowledgeStatus
  access_all: boolean
  roles: KnowledgeRole[]
  review_date: string | null
  published_version_id: string | null
  published_at: string | null
  latest_version: KnowledgeVersion
  updated_at: string
}

export type KnowledgeDocument = KnowledgeSummary & {
  created_by_name: string | null
  created_at: string
  versions: KnowledgeVersion[]
}

export type KnowledgeSection = {
  id: string
  position: number
  headings: string[]
  content: string
  page_start: number | null
  page_end: number | null
}

export type KnowledgeOptions = {
  categories: { value: string; label: string }[]
  roles: KnowledgeRole[]
  upload: { purpose: string; max_size_bytes: number; mime_types: string[] }
}

export type KnowledgeFilters = {
  page: number
  search: string
  /** "REVIEW_DUE" finds documents by their review date, whatever their status. */
  status: KnowledgeStatus | "REVIEW_DUE" | "ALL"
  category: string
  sort_by: "title" | "updated_at" | "review_date"
  sort_order: "asc" | "desc"
}

export type KnowledgeDetails = {
  title: string
  category: string
  access_all: boolean
  role_ids: string[]
  review_date: string | null
}

/** Exactly one of the two. */
export type KnowledgeSource = { file_id: string } | { content: string }

export type FoundSection = Omit<KnowledgeSection, "position"> & {
  document_id: string
  title: string
}

export type FoundGuide = { id: string; title: string; content: string }

export type QuestionResult = {
  sections: FoundSection[]
  guides: FoundGuide[]
  by_meaning: boolean
}
