"use client"

import {
  useInfiniteQuery,
  useQuery,
  type QueryClient,
} from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import type { EventReportScope } from "@/features/events/api/events-api"
import {
  eventKeys,
  getEvent,
  getEventCalendar,
  getEventReport,
  getEventReports,
  getEventReportSummary,
  getEventFeedback,
  getEventFeedbackSummary,
  getMyEventFeedback,
  getMyEventParticipation,
  getMyEventParticipationSummary,
  getEventAttendanceQrs,
  getEventOptions,
  getEventSubmissionPolicy,
  getEventSummary,
  getEvents,
  getEventParticipants,
  getEventSessionAttendanceSummary,
  getEventSessionAttendanceAttachments,
  getEventParticipant,
  getVolunteerEventDetail,
  getVolunteerOpportunities,
  type EventFilters,
  type EventListScope,
  type EventFeedbackFilters,
  type EventCalendarRange,
  type EventParticipationPeriod,
  type VolunteerEventView,
} from "@/features/events/api/events-api"

export async function invalidateEventParticipation(
  queryClient: QueryClient,
  eventId: string
) {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: eventKeys.all }),
    queryClient.invalidateQueries({ queryKey: ["service-hours", "my"] }),
    queryClient.invalidateQueries({
      queryKey: ["service-hours", "participant", eventId],
    }),
    queryClient.invalidateQueries({ queryKey: ["portfolio-event-experience"] }),
    queryClient.invalidateQueries({ queryKey: ["portfolio"] }),
    queryClient.invalidateQueries({ queryKey: ["reports"] }),
  ])
}

export function useEvents(filters: EventFilters) {
  return useQuery({
    queryKey: eventKeys.list(filters),
    queryFn: ({ signal }) => getEvents(filters, signal),
  })
}
export function useMyEventParticipation(
  period: EventParticipationPeriod,
  search: string,
  page: number,
  pageSize: number
) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.myParticipation(
      currentUser.data?.id ?? "signed-out",
      period,
      search,
      page,
      pageSize
    ),
    queryFn: ({ signal }) =>
      getMyEventParticipation(period, search, page, pageSize, signal),
    enabled: Boolean(currentUser.data?.id),
  })
}
export function useMyEventParticipationFeed(
  period: EventParticipationPeriod,
  search: string
) {
  const currentUser = useCurrentUser()
  return useInfiniteQuery({
    queryKey: eventKeys.myParticipationFeed(
      currentUser.data?.id ?? "signed-out",
      period,
      search
    ),
    queryFn: ({ pageParam, signal }) =>
      getMyEventParticipation(period, search, pageParam, 12, signal),
    initialPageParam: 1,
    getNextPageParam: (lastPage) =>
      lastPage.meta.has_next ? lastPage.meta.page + 1 : undefined,
    enabled: Boolean(currentUser.data?.id),
  })
}
export function useMyEventParticipationSummary() {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.myParticipationSummary(
      currentUser.data?.id ?? "signed-out"
    ),
    queryFn: ({ signal }) => getMyEventParticipationSummary(signal),
    enabled: Boolean(currentUser.data?.id),
    refetchInterval: 60_000,
  })
}
export function useEventSummary(scope: EventListScope = "all") {
  const { data: user } = useCurrentUser()
  return useQuery({
    queryKey: [...eventKeys.summary, user?.id ?? "signed-out", scope],
    queryFn: ({ signal }) => getEventSummary(signal, scope),
    enabled: Boolean(user?.id),
  })
}
export function useEvent(id: string) {
  return useQuery({
    queryKey: eventKeys.detail(id),
    queryFn: ({ signal }) => getEvent(id, signal),
    enabled: Boolean(id),
  })
}
export function useEventCalendar(range: EventCalendarRange, enabled = true) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.calendar(currentUser.data?.id ?? "signed-out", range),
    queryFn: ({ signal }) => getEventCalendar(range, signal),
    enabled: Boolean(currentUser.data?.id && enabled),
  })
}
export function useEventReport(
  id: string,
  userId: string | undefined,
  enabled: boolean
) {
  return useQuery({
    queryKey: eventKeys.report(id, userId ?? "signed-out"),
    queryFn: ({ signal }) => getEventReport(id, signal),
    enabled: Boolean(id && userId && enabled),
  })
}
export function useEventReportSummary(
  search = "",
  scope: EventReportScope = "all",
  enabled = true
) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.reportSummary(
      currentUser.data?.id ?? "signed-out",
      search.trim(),
      scope
    ),
    queryFn: ({ signal }) => getEventReportSummary(search, scope, signal),
    enabled: enabled && Boolean(currentUser.data?.id),
    staleTime: 30000,
    refetchInterval: 60000,
  })
}
export function useEventReports(
  page: number,
  search: string,
  status: string,
  scope: EventReportScope
) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.reports(
      currentUser.data?.id ?? "signed-out",
      page,
      search,
      status,
      scope
    ),
    queryFn: ({ signal }) =>
      getEventReports(page, search, status, scope, signal),
    enabled: Boolean(currentUser.data?.id),
    staleTime: 0,
    refetchOnMount: "always",
    refetchInterval: 60000,
  })
}
export function useEventFeedback(
  id: string,
  userId: string | undefined,
  page: number,
  filters: EventFeedbackFilters,
  enabled: boolean
) {
  return useQuery({
    queryKey: eventKeys.feedback(id, userId ?? "signed-out", page, filters),
    queryFn: ({ signal }) => getEventFeedback(id, page, filters, signal),
    enabled: Boolean(id && userId && enabled),
  })
}
export function useEventFeedbackSummary(
  id: string,
  userId: string | undefined,
  enabled: boolean
) {
  return useQuery({
    queryKey: eventKeys.feedbackSummary(id, userId ?? "signed-out"),
    queryFn: ({ signal }) => getEventFeedbackSummary(id, signal),
    enabled: Boolean(id && userId && enabled),
  })
}
export function useMyEventFeedback(page: number) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.myFeedback(currentUser.data?.id ?? "signed-out", page),
    queryFn: ({ signal }) => getMyEventFeedback(page, signal),
    enabled: Boolean(currentUser.data?.id),
  })
}
export function useVolunteerOpportunities(
  view: VolunteerEventView,
  search: string,
  participationFormat = "ALL"
) {
  const currentUser = useCurrentUser()
  return useInfiniteQuery({
    queryKey: eventKeys
      .opportunities(currentUser.data?.id ?? "signed-out", view, search)
      .concat(participationFormat),
    queryFn: ({ pageParam, signal }) =>
      getVolunteerOpportunities(
        search,
        view,
        pageParam,
        signal,
        participationFormat
      ),
    initialPageParam: 1,
    getNextPageParam: (lastPage) =>
      lastPage.meta.has_next ? lastPage.meta.page + 1 : undefined,
    enabled: Boolean(currentUser.data?.id),
  })
}
export function useVolunteerEventDetail(id: string) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.volunteerDetail(
      id,
      currentUser.data?.id ?? "signed-out"
    ),
    queryFn: ({ signal }) => getVolunteerEventDetail(id, signal),
    enabled: Boolean(id && currentUser.data?.id),
  })
}
export function useEventParticipants(
  id: string,
  page: number,
  search: string,
  attendance: string,
  registrationStatus: string,
  sessionId: string,
  enabled = true
) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.participants(
      id,
      currentUser.data?.id ?? "signed-out",
      page,
      search,
      attendance,
      registrationStatus,
      sessionId
    ),
    queryFn: ({ signal }) =>
      getEventParticipants(
        id,
        page,
        search,
        attendance,
        registrationStatus,
        sessionId,
        signal
      ),
    enabled: enabled && Boolean(id && currentUser.data?.id),
    // Attendance can be scanned from a volunteer's separate device. Refresh
    // the active roster so check-out times and review status stay current.
    refetchInterval: 10_000,
    refetchIntervalInBackground: false,
  })
}
export function useEventSessionAttendanceSummary(
  id: string,
  sessionId: string | null
) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.sessionAttendanceSummary(
      id,
      currentUser.data?.id ?? "signed-out",
      sessionId ?? "all-days"
    ),
    queryFn: ({ signal }) => {
      if (!sessionId) throw new Error("Choose an event day")
      return getEventSessionAttendanceSummary(id, sessionId, signal)
    },
    enabled: Boolean(id && sessionId && currentUser.data?.id),
    refetchInterval: 10_000,
    refetchIntervalInBackground: false,
  })
}
export function useEventSessionAttendanceAttachments(
  eventId: string,
  sessionId: string | null,
  enabled = true
) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.sessionAttendanceAttachments(
      eventId,
      currentUser.data?.id ?? "signed-out",
      sessionId ?? "no-day"
    ),
    queryFn: ({ signal }) => {
      if (!sessionId) throw new Error("Choose an event day")
      return getEventSessionAttendanceAttachments(eventId, sessionId, signal)
    },
    enabled: Boolean(eventId && sessionId && currentUser.data?.id && enabled),
  })
}
export function useEventParticipant(eventId: string, registrationId: string) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.participant(
      eventId,
      currentUser.data?.id ?? "signed-out",
      registrationId
    ),
    queryFn: ({ signal }) =>
      getEventParticipant(eventId, registrationId, signal),
    enabled: Boolean(eventId && registrationId && currentUser.data?.id),
  })
}
export function useEventAttendanceQrs(
  id: string,
  userId: string | undefined,
  enabled: boolean
) {
  return useQuery({
    queryKey: eventKeys.attendanceQrs(id, userId ?? "signed-out"),
    queryFn: ({ signal }) => getEventAttendanceQrs(id, signal),
    enabled: Boolean(id && userId && enabled),
  })
}
export function useEventOptions() {
  return useQuery({
    queryKey: eventKeys.options,
    queryFn: ({ signal }) => getEventOptions(signal),
    staleTime: 5 * 60 * 1000,
  })
}
export function useEventSubmissionPolicy(
  userId: string | undefined,
  enabled: boolean
) {
  return useQuery({
    queryKey: eventKeys.submissionPolicy(userId ?? "signed-out"),
    queryFn: ({ signal }) => getEventSubmissionPolicy(signal),
    enabled: Boolean(userId && enabled),
    staleTime: 5 * 60 * 1000,
  })
}
