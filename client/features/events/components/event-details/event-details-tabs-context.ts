"use client"

import type { Dispatch, SetStateAction } from "react"
import type {
  EventApprovalStatus,
  EventRecord,
  EventStatus,
} from "@/features/events/api/events-api"
import type { usePermissions } from "@/features/permissions/hooks/use-permissions"
import type {
  useEventAttendanceQrs,
  useEventCalendar,
  useEventFeedback,
  useEventReport,
} from "@/features/events/hooks/use-events"

export type CalendarView = "day" | "week" | "month" | "year"
type CalendarEvent = NonNullable<
  ReturnType<typeof useEventCalendar>["data"]
>[number]

export type EventDetailsTabsContext = {
  event: EventRecord
  status: EventStatus
  formatDate: (value: string | null) => string
  label: (value: string) => string
  eventStatusLabel: (status: EventStatus) => string
  eventStatusClass: (status: EventStatus) => string
  approvalStatusClass: (status: EventApprovalStatus) => string
  access: ReturnType<typeof usePermissions>
  attendanceQrs: ReturnType<typeof useEventAttendanceQrs>
  downloadingAttachmentId: string | null
  downloadAttachment: (fileId: string) => Promise<void>
  reviewPending: boolean
  onApprove: () => void
  onReject: () => void
  reportAvailable: boolean
  reportQuery: ReturnType<typeof useEventReport>
  canSubmitReport: boolean
  reportSummaryValue: string
  reportResultsValue: string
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
  downloadReportAttachment: (fileId: string) => Promise<void>
  downloadingReportFileId: string | null
  feedbackAvailable: boolean
  feedbackQuery: ReturnType<typeof useEventFeedback>
  feedbackPage: number
  setFeedbackPage: Dispatch<SetStateAction<number>>
  calendarView: CalendarView
  setCalendarView: (view: CalendarView) => void
  calendarDate: string
  setCalendarDate: (date: string) => void
  calendarMonth: Date
  setCalendarMonth: (month: Date) => void
  calendarSearch: string
  setCalendarSearch: (search: string) => void
  calendarStatus: string
  setCalendarStatus: (status: string) => void
  calendarQuery: ReturnType<typeof useEventCalendar>
  dateKey: (date: Date) => string
  monthGridDays: (month: Date) => Date[]
  calendarDays: Date[]
  selectedDate: Date
  calendarWeekDays: Date[]
  selectedCalendarEvents: CalendarEvent[]
  eventsOnCalendarDate: (date: Date) => CalendarEvent[]
  navigateCalendar: (amount: number) => void
  selectCalendarDate: (date: Date) => void
}
