import type { VolunteerEventDetail } from "../api/events-api"

export function volunteerEventFeedbackPath(eventId: string) {
  return `/dashboard/volunteer-events/${encodeURIComponent(eventId)}/feedback`
}

export function canSubmitEventFeedback(event: VolunteerEventDetail) {
  return (
    !event.cancelled_at &&
    (event.status === "COMPLETED" || event.status === "ARCHIVED") &&
    event.current_user_registration_status === "REGISTERED" &&
    event.current_user_attendance_status === "PRESENT" &&
    !event.current_user_attendance_review_required
  )
}

export const EVENT_FEEDBACK_WORD_LIMITS = {
  questionPrompt: 30,
  choiceOption: 20,
  shortAnswer: 80,
  paragraphAnswer: 300,
  additionalComment: 300,
} as const

export function feedbackWordCount(value: string) {
  return value.trim().split(/\s+/u).filter(Boolean).length
}
