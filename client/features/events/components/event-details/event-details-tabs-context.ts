"use client"

import type { Dispatch, SetStateAction } from "react"
import type {
  EventRecord,
  EventFeedbackFilters,
  EventStatus,
} from "@/features/events/api/events-api"
import type { usePermissions } from "@/features/permissions/hooks/use-permissions"
import type {
  useEventAttendanceQrs,
  useEventFeedback,
  useEventFeedbackSummary,
  useEventReport,
} from "@/features/events/hooks/use-events"

export type EventDetailsTabsContext = {
  event: EventRecord
  bannerImageUrl?: string
  status: EventStatus
  formatDate: (value: string | null) => string
  label: (value: string) => string
  eventStatusLabel: (status: EventStatus) => string
  access: ReturnType<typeof usePermissions>
  attendanceQrs: ReturnType<typeof useEventAttendanceQrs>
  downloadingAttachmentId: string | null
  downloadAttachment: (fileId: string) => Promise<void>
  reviewPending: boolean
  onApprove: () => void
  onReject: () => void
  onCancel: () => void
  reportAvailable: boolean
  reportQuery: ReturnType<typeof useEventReport>
  canSubmitReport: boolean
  resetReportEditor: () => void
  canManageReport: boolean
  reviseReport: (
    input: import("@/features/events/api/events-api").ReportRevision
  ) => void
  revisionPending: boolean
  reportSummaryValue: string
  reportResultsValue: string
  reportAdditionalFields: Record<string, string>
  setReportAdditionalFields: Dispatch<SetStateAction<Record<string, string>>>
  reportInitiativeStatus: "" | "PLANNED" | "ONGOING" | "COMPLETED"
  setReportInitiativeStatus: (
    value: "" | "PLANNED" | "ONGOING" | "COMPLETED"
  ) => void
  reportBudget: {
    funds_raised: string
    funds_received: string
    expenditure: string
  }
  setReportBudget: Dispatch<
    SetStateAction<{
      funds_raised: string
      funds_received: string
      expenditure: string
    }>
  >
  reportSummaryError: string
  reportResultsError: string
  reportError: string
  setReportSummary: (value: string) => void
  setReportResults: (value: string) => void
  setReportSummaryError: (value: string) => void
  setReportResultsError: (value: string) => void
  setReportError: (value: string) => void
  evidenceFiles: File[]
  setEvidenceFiles: Dispatch<SetStateAction<File[]>>
  reportPending: boolean
  validateReportImage: (file: File) => string | null
  submitReport: (event: React.FormEvent<HTMLFormElement>) => void
  saveReportDraft: () => void
  deleteReportDraft: () => void
  reportDeletePending: boolean
  downloadReportAttachment: (fileId: string) => Promise<void>
  downloadingReportFileId: string | null
  downloadReportDocument: () => Promise<void>
  reportExportPending: boolean
  feedbackAvailable: boolean
  feedbackQuery: ReturnType<typeof useEventFeedback>
  feedbackSummaryQuery: ReturnType<typeof useEventFeedbackSummary>
  feedbackPage: number
  setFeedbackPage: Dispatch<SetStateAction<number>>
  feedbackFilters: EventFeedbackFilters
  setFeedbackFilters: Dispatch<SetStateAction<EventFeedbackFilters>>
}
