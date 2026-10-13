"use client"

import { useQuery } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  eventKeys,
  getEvent,
  getEventCalendar,
  getEventReport,
  getEventFeedback,
  getMyEventFeedback,
  getMyEventParticipation,
  getEventAttendanceQrs,
  getEventOptions,
  getEventSubmissionPolicy,
  getEventSummary,
  getEvents,
  getEventParticipants,
  getVolunteerEventDetail,
  getVolunteerOpportunities,
  type EventFilters,
  type EventCalendarRange,
  type EventParticipationPeriod,
  type VolunteerEventView,
} from "@/features/events/api/events-api"

export function useEvents(filters: EventFilters) {
  return useQuery({
    queryKey: eventKeys.list(filters),
    queryFn: ({ signal }) => getEvents(filters, signal),
  })
}
export function useMyEventParticipation(
  period: EventParticipationPeriod,
  search: string
) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.myParticipation(
      currentUser.data?.id ?? "signed-out",
      period,
      search
    ),
    queryFn: ({ signal }) => getMyEventParticipation(period, search, signal),
    enabled: Boolean(currentUser.data?.id),
  })
}
export function useEventSummary() {
  return useQuery({
    queryKey: eventKeys.summary,
    queryFn: ({ signal }) => getEventSummary(signal),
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
export function useEventFeedback(
  id: string,
  userId: string | undefined,
  page: number,
  enabled: boolean
) {
  return useQuery({
    queryKey: eventKeys.feedback(id, userId ?? "signed-out", page),
    queryFn: ({ signal }) => getEventFeedback(id, page, signal),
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
  search: string
) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.opportunities(
      currentUser.data?.id ?? "signed-out",
      view,
      search
    ),
    queryFn: ({ signal }) => getVolunteerOpportunities(search, view, signal),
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
  attendance: string
) {
  const currentUser = useCurrentUser()
  return useQuery({
    queryKey: eventKeys.participants(
      id,
      currentUser.data?.id ?? "signed-out",
      page,
      search,
      attendance
    ),
    queryFn: ({ signal }) =>
      getEventParticipants(id, page, search, attendance, signal),
    enabled: Boolean(id && currentUser.data?.id),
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
