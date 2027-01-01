import type {
  KnowledgeStatus,
  KnowledgeSummary,
  KnowledgeVersion,
  KnowledgeWarning,
} from "../types/knowledge"

export const statusLabels: Record<KnowledgeStatus, string> = {
  PROCESSING: "Reading",
  READY_TO_REVIEW: "Ready to check",
  NEEDS_ATTENTION: "Needs attention",
  PUBLISHED: "Published",
  ARCHIVED: "Archived",
}

type Problem = {
  title: string
  help: string
  /** Trying the same file again can only help when the cause was temporary. */
  retry: boolean
}

const problems: Record<string, Problem> = {
  NO_TEXT: {
    title: "No text was found in this file",
    help: "Upload a file with text that can be selected, or write the information as an article.",
    retry: false,
  },
  DAMAGED_FILE: {
    title: "This file could not be opened",
    help: "It may be damaged. Open it on your computer, save it again and upload the new copy.",
    retry: false,
  },
  PASSWORD_PROTECTED: {
    title: "This file is protected with a password",
    help: "Save a copy without the password and upload that copy.",
    retry: false,
  },
  TOO_LARGE: {
    title: "This document is too long to read at once",
    help: "Split it into smaller documents and upload each one.",
    retry: false,
  },
  TOO_SLOW: {
    title: "Reading this document took too long",
    help: "Try again. If it fails again, split it into smaller documents.",
    retry: true,
  },
  UNSUPPORTED_FILE: {
    title: "This type of file cannot be read yet",
    help: "Upload a PDF, Word, Markdown or text file instead.",
    retry: true,
  },
  UNREADABLE_TEXT: {
    title: "The text in this file cannot be read",
    help: "Save it again as a Word file or as plain text (UTF-8), then upload the new copy.",
    retry: false,
  },
  UNREADABLE_SCAN: {
    title: "The scanned pages could not be read",
    help: "Scan them again, straight and in good light, or upload the original Word file.",
    retry: false,
  },
  FILE_MISSING: {
    title: "The uploaded file is missing",
    help: "Upload it again.",
    retry: false,
  },
  FILE_CHANGED: {
    title: "The uploaded file changed after it was checked",
    help: "Upload it again.",
    retry: false,
  },
  STORAGE_UNAVAILABLE: {
    title: "The file could not be opened just now",
    help: "Try again in a few minutes.",
    retry: true,
  },
}

export function problemOf(code: string | null): Problem {
  return (
    problems[code ?? ""] ?? {
      title: "This document could not be read",
      help: "Try again. If it fails again, upload the file in another format.",
      retry: true,
    }
  )
}

function pageList(pages: number[]) {
  if (!pages.length) return ""
  const shown = pages.slice(0, 8).join(", ")
  const more = pages.length > 8 ? ` and ${pages.length - 8} more` : ""
  return `${pages.length === 1 ? "Page" : "Pages"} ${shown}${more}: `
}

const warnings: Record<string, string> = {
  SCANNED_PAGES:
    "Read from scanned pictures. Compare names, dates and amounts with the original, because a letter or number can be misread.",
  UNREADABLE_PAGES:
    "These pages could not be read, so Vimo does not know what they say.",
  TABLES_WITHOUT_LINES:
    "A table without lines was found. Check that each value is under the right column.",
  SEVERAL_COLUMNS:
    "These pages have several columns or text boxes. Check that the text below is in the right order.",
  PICTURE_TEXT:
    "Text inside a picture was read. Compare it with the original, because a letter or number can be misread.",
  IMAGES_SKIPPED:
    "Pictures were skipped. If a picture holds important information, add that information as text.",
}

export function warningText({ code, pages }: KnowledgeWarning) {
  const text =
    warnings[code] ??
    "Some content may not have been read correctly. Compare the text below with the original."
  return `${pageList(pages)}${text}`
}

export function pagesLabel(start: number | null, end: number | null) {
  if (start === null) return ""
  return end === null || end === start
    ? `Page ${start}`
    : `Pages ${start} to ${end}`
}

export function audienceLabel({
  access_all,
  roles,
}: Pick<KnowledgeSummary, "access_all" | "roles">) {
  if (access_all) return "Everyone who can use Vimo"
  return roles.map((role) => role.name).join(", ") || "No one"
}

/** "Version 2, corrected (in use)". */
export function versionLabel(
  { id, number, corrected }: KnowledgeVersion,
  publishedId: string | null
) {
  return `Version ${number}${corrected ? ", corrected" : ""}${
    id === publishedId ? " (in use)" : ""
  }`
}

/** What waits behind a published document, if anything. */
export function newerVersionNote(row: KnowledgeSummary) {
  if (
    row.status !== "PUBLISHED" ||
    row.latest_version.id === row.published_version_id
  )
    return ""
  return {
    PROCESSING: "Reading a newer version",
    READY: "Newer version ready to check",
    FAILED: "Newer version needs attention",
  }[row.latest_version.status]
}

/** Dates without a time stay on their own day in every time zone. */
export function formatDay(value: string) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: value.length === 10 ? "UTC" : undefined,
  }).format(new Date(value))
}

export function today() {
  const now = new Date()
  const pad = (part: number) => String(part).padStart(2, "0")
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

export function reviewDue({
  review_date,
  status,
}: Pick<KnowledgeSummary, "review_date" | "status">) {
  return status !== "ARCHIVED" && review_date !== null && review_date <= today()
}
