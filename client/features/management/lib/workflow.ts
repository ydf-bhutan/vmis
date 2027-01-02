import { z } from "zod"
import { ApiError } from "@/lib/api/http"

export type WorkflowAction = {
  comment_html?: string | null
  id: string
  action: string
  actor_user_id: string | null
  comment: string | null
  created_at: string
}
export type DocumentSummary = {
  original_filename: string
  mime_type: string
  size_bytes: number | null
}
/** Names and document details the server sends with records staff may open. */
export type RelatedDetails = {
  people?: Record<string, string>
  documents?: Record<string, DocumentSummary>
}
export type RecordMetadata = {
  id: string
  created_at: string
  updated_at: string
}
export type ReviewStatus =
  "PENDING" | "REVISION_REQUIRED" | "APPROVED" | "REJECTED" | "CANCELLED"
export type ReviewAction = "approve" | "verify" | "request-revision" | "reject"
export type ConsentMode = "admin" | "coordinator"
export const reviewStatuses: ReviewStatus[] = [
  "PENDING",
  "REVISION_REQUIRED",
  "APPROVED",
  "REJECTED",
  "CANCELLED",
]
export const accountStatusFilterOptions = [
  { value: "all", label: "All account statuses" },
  { value: "ACTIVE", label: "Active" },
  { value: "PENDING", label: "Pending" },
  { value: "SUSPENDED", label: "Suspended" },
  { value: "DEACTIVATED", label: "Deactivated" },
]
/** For lists of people, where suspended and deactivated accounts matter alike. */
export const personAccountFilterOptions = accountStatusFilterOptions.flatMap(
  (option) =>
    option.value === "SUSPENDED"
      ? [{ value: "INACTIVE", label: "Inactive accounts" }, option]
      : option.value === "ACTIVE"
        ? [{ value: "ACTIVE", label: "Active accounts" }]
        : [option]
)
const labels: Record<string, string> = {
  PENDING: "Pending",
  REVISION_REQUIRED: "Changes requested",
  APPROVED: "Approved",
  PUBLISHED: "Added without review",
  REJECTED: "Rejected",
  CANCELLED: "Cancelled",
  WITHDRAWN: "Withdrawn",
  VERIFIED: "Verified",
  ACTIVE: "Active",
  SUSPENDED: "Suspended",
  ARCHIVED: "Archived",
  INACTIVE: "Inactive",
  DEACTIVATED: "Deactivated",
  LEFT: "Left",
  REMOVED: "Removed",
  SUBMITTED: "Submitted",
  RESUBMITTED: "Resubmitted",
  REVISION_REQUESTED: "Changes requested",
  UPDATED: "Information Updated",
  ORGANIZATION: "Cluster Coordinator",
  ADMINISTRATIVE_AREA: "Dzongkhag Coordinator",
  CLUSTER_COORDINATOR: "Cluster Coordinator",
  DZONGKHAG_COORDINATOR: "Dzongkhag Coordinator",
  ADMIN: "Administrator",
  MANUAL: "Manual assignment",
  APPLICATION: "Approved application",
  ADMIN_MANUAL: "Manual assignment",
}
export function workflowLabel(value: string) {
  return labels[value] ?? value.toLowerCase().replaceAll("_", " ")
}
/** The state of something under review. An account can be "Pending" as well. */
export function reviewLabel(status: string) {
  return status === "PENDING" ? "Awaiting review" : workflowLabel(status)
}
export function formatDate(value?: string | null) {
  if (!value) return "—"
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? "Unavailable"
    : new Intl.DateTimeFormat("en-GB", {
        timeZone: "Asia/Thimphu",
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      }).format(date)
}
export function formatDay(value?: string | null) {
  if (!value) return "—"
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? "Unavailable"
    : new Intl.DateTimeFormat("en-GB", {
        timeZone: "Asia/Thimphu",
        day: "2-digit",
        month: "short",
        year: "numeric",
      }).format(date)
}
export function formatHours(value?: string | number | null) {
  return value == null ? "Unavailable" : `${Number(value).toLocaleString()} h`
}
export function managementError(error: unknown) {
  if (error instanceof ApiError && error.status === 403)
    return `You no longer have access to this record or action. ${error.message}`
  if (error instanceof ApiError && error.status === 404)
    return `This record is unavailable. ${error.message}`
  return error instanceof Error
    ? error.message
    : "The request could not be completed."
}
export const reviewCommentSchema = z
  .string()
  .trim()
  .min(1, "Enter a reason.")
  .max(2000, "Use no more than 2,000 characters.")
export function validateDownloadUrl(value: string) {
  const url = new URL(value)
  if (
    url.username ||
    url.password ||
    (url.protocol !== "https:" &&
      !(process.env.NODE_ENV === "development" && url.protocol === "http:"))
  )
    throw new Error("The document service returned an unsafe address.")
  return url.href
}
export function listQuery(params: object) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "")
      query.set(key, String(value))
  })
  return `?${query}`
}
export function canReview(status: string) {
  return status === "PENDING"
}
