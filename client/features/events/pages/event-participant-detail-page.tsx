"use client"

import { StatusBadge } from "@/components/ui/status-badge"

import { useEffect, useState } from "react"
import Link from "next/link"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft,
  CalendarDays,
  Check,
  Clock3,
  LogIn,
  LogOut,
  UserRound,
} from "lucide-react"
import { toast } from "sonner"

import { PageTitle } from "@/components/page-title"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { updateParticipantAttendance } from "@/features/events/api/events-api"
import {
  useEvent,
  useEventParticipant,
  invalidateEventParticipation,
} from "@/features/events/hooks/use-events"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { userInitials } from "@/features/users/lib/user-identity"
import {
  getParticipantServiceHours,
  reviewServiceHours,
  serviceHourKeys,
} from "@/features/service-hours/api"

function dateLabel(value: string | null) {
  return value
    ? new Date(value).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "Not recorded"
}

function genderLabel(value: string | null) {
  switch (value) {
    case "FEMALE":
      return "Female"
    case "MALE":
      return "Male"
    case "OTHER":
      return "Other"
    default:
      return "Not specified"
  }
}

function eventTimeLabel(value: string | null, timeZone: string) {
  if (!value) return "Not recorded"
  try {
    return new Intl.DateTimeFormat(undefined, {
      timeStyle: "short",
      timeZone,
    }).format(new Date(value))
  } catch {
    return dateLabel(value)
  }
}

function attendanceWeekKey(value: string | Date) {
  const date =
    value instanceof Date ? new Date(value) : new Date(`${value}T12:00:00Z`)
  const mondayOffset = (date.getUTCDay() + 6) % 7
  date.setUTCDate(date.getUTCDate() - mondayOffset)
  return date.toISOString().slice(0, 10)
}

function attendanceWeekLabel(weekKey: string) {
  const start = new Date(`${weekKey}T12:00:00Z`)
  const end = new Date(start)
  end.setUTCDate(end.getUTCDate() + 6)
  const startLabel = start.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  })
  const endLabel = end.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  })
  return `${startLabel} – ${endLabel}`
}

type AttendanceDayStatus =
  "REVIEW_REQUIRED" | "NOT_MARKED" | "PRESENT" | "ABSENT"

function safeAvatarUrl(value: string | null) {
  if (!value) return undefined
  try {
    const url = new URL(value)
    if (
      !url.username &&
      !url.password &&
      (url.protocol === "https:" ||
        (process.env.NODE_ENV === "development" && url.protocol === "http:"))
    ) {
      return url.toString()
    }
  } catch {
    // Invalid URLs fall back to initials.
  }
  return undefined
}

const STAFF_HINT =
  "Taking part as staff, not counted as a volunteer in programme reports"

export function EventParticipantDetailPage({
  eventId,
  registrationId,
}: {
  eventId: string
  registrationId: string
}) {
  return (
    <PermissionGate permissions={["events.read", "registrations.read"]}>
      <ParticipantDetailContent
        eventId={eventId}
        registrationId={registrationId}
      />
    </PermissionGate>
  )
}

function ParticipantDetailContent({
  eventId,
  registrationId,
}: {
  eventId: string
  registrationId: string
}) {
  const [currentTime, setCurrentTime] = useState<number | null>(null)
  useEffect(() => {
    const updateCurrentTime = () => setCurrentTime(Date.now())
    updateCurrentTime()
    const intervalId = window.setInterval(updateCurrentTime, 30_000)
    return () => window.clearInterval(intervalId)
  }, [])

  const [pendingReviewAction, setPendingReviewAction] = useState<
    "PRESENT" | "ABSENT" | null
  >(null)
  const [attendanceDayFilter, setAttendanceDayFilter] = useState<
    "ALL" | AttendanceDayStatus
  >("ALL")
  const [expandedAttendanceWeeks, setExpandedAttendanceWeeks] = useState<
    string[] | null
  >(null)
  const [rejectionNote, setRejectionNote] = useState("")
  const eventQuery = useEvent(eventId)
  const participantQuery = useEventParticipant(eventId, registrationId)
  const queryClient = useQueryClient()
  const access = usePermissions()
  const currentUser = useCurrentUser()
  const participant = participantQuery.data
  const event = eventQuery.data
  const serviceHoursQuery = useQuery({
    queryKey: serviceHourKeys.participant(eventId, registrationId),
    queryFn: ({ signal }) =>
      getParticipantServiceHours(eventId, registrationId, signal),
    enabled: Boolean(
      eventId && registrationId && access.can("registrations.read")
    ),
  })
  const canManageEvent = Boolean(
    event &&
    (event.can_co_manage ||
      currentUser.data?.id === event.created_by_user_id ||
      access.can("events.manage_all"))
  )
  const canRecord = canManageEvent && access.can("checkins.record")
  const eventAllowsAttendance =
    (event?.status === "OPEN" || event?.status === "FULL") &&
    currentTime !== null &&
    Boolean(event.start_at && Date.parse(event.start_at) <= currentTime)
  const canCorrectAttendance = event?.status === "COMPLETED"
  // Finalized events (stored as ARCHIVED) have locked service hours.
  const canVerifyHours =
    canManageEvent && access.can("hours.verify") && event?.status !== "ARCHIVED"
  const serviceHourRecord = serviceHoursQuery.data
  const eventHasEnded =
    event?.status === "COMPLETED" || event?.status === "ARCHIVED"
  const refreshHours = () => invalidateEventParticipation(queryClient, eventId)
  const serviceHoursReviewMutation = useMutation({
    mutationFn: ({
      decision,
      note,
    }: {
      decision: "VERIFIED" | "REJECTED"
      note?: string
    }) => reviewServiceHours(eventId, registrationId, decision, note),
    onSuccess: async (_row, variables) => {
      await refreshHours()
      setRejectionNote("")
      toast.success(
        variables.decision === "VERIFIED"
          ? "Volunteer hours verified."
          : "Volunteer hours returned for follow-up."
      )
    },
    onError: (error: Error) =>
      toast.error(error.message || "Could not review volunteer hours."),
  })

  const attendanceMutation = useMutation({
    mutationFn: (
      input:
        | "CHECK_IN"
        | "CHECK_OUT"
        | "PRESENT"
        | "ABSENT"
        | "NOT_MARKED"
        | {
            action: "PRESENT" | "ABSENT" | "NOT_MARKED"
            sessionId: string
          }
    ) =>
      updateParticipantAttendance(
        eventId,
        registrationId,
        typeof input === "string" ? input : input.action,
        typeof input === "string" ? undefined : input.sessionId
      ),
    onSuccess: async (_updated, action) => {
      setPendingReviewAction(null)
      await refreshHours()
      const actionLabel = typeof action === "string" ? action : action.action
      toast.success(
        actionLabel === "CHECK_IN"
          ? "Volunteer checked in."
          : actionLabel === "CHECK_OUT"
            ? "Volunteer checked out."
            : `Attendance marked ${actionLabel.toLowerCase().replaceAll("_", " ")}.`
      )
    },
    onError: (error: Error) =>
      toast.error(error.message || "Could not update attendance."),
  })
  const statusValue = participant?.attendance_review_required
    ? "REVIEW_REQUIRED"
    : participant?.attendance_status
  const allAttendanceSessions = event?.sessions ?? []
  const attendanceStatusForSession = (
    sessionId: string
  ): AttendanceDayStatus => {
    const attendance = participant?.session_attendance.find(
      (row) => row.session_id === sessionId
    )
    if (attendance?.attendance_review_required) return "REVIEW_REQUIRED"
    return attendance?.attendance_status ?? "NOT_MARKED"
  }
  const attendanceStatusCounts = allAttendanceSessions.reduce(
    (counts, session) => {
      counts[attendanceStatusForSession(session.id)] += 1
      return counts
    },
    {
      REVIEW_REQUIRED: 0,
      NOT_MARKED: 0,
      PRESENT: 0,
      ABSENT: 0,
    }
  )
  const filteredAttendanceSessions = allAttendanceSessions.filter(
    (session) =>
      attendanceDayFilter === "ALL" ||
      attendanceStatusForSession(session.id) === attendanceDayFilter
  )
  const attendanceWeekGroups = filteredAttendanceSessions.reduce<
    { key: string; sessions: typeof allAttendanceSessions }[]
  >((groups, session) => {
    const key = attendanceWeekKey(session.session_date)
    const group = groups.find((item) => item.key === key)
    if (group) group.sessions.push(session)
    else groups.push({ key, sessions: [session] })
    return groups
  }, [])
  const defaultAttendanceWeek =
    attendanceWeekGroups.find((group) =>
      group.sessions.some(
        (session) =>
          attendanceWeekKey(session.session_date) ===
          attendanceWeekKey(new Date())
      )
    )?.key ?? attendanceWeekGroups[0]?.key
  return (
    <section className="mx-auto w-full max-w-[1500px] min-w-0 space-y-5 p-5 sm:p-7 lg:p-8">
      <Button
        variant="outline"
        nativeButton={false}
        render={<Link href={`/dashboard/events/${eventId}?tab=participants`} />}
        className="gap-2"
      >
        <ArrowLeft className="size-4" />
        Back to participants
      </Button>

      {eventQuery.isPending || participantQuery.isPending ? (
        <div className="space-y-3">
          <Skeleton className="h-8 w-72" />
          <Skeleton className="h-36 w-full" />
          <Skeleton className="h-48 w-full" />
        </div>
      ) : eventQuery.isError ||
        participantQuery.isError ||
        !event ||
        !participant ? (
        <div role="alert" className="rounded-xl border bg-card p-5">
          <p>
            {eventQuery.error?.message ||
              participantQuery.error?.message ||
              "Could not load participant details."}
          </p>
          <Button
            className="mt-3"
            variant="outline"
            onClick={() => {
              void eventQuery.refetch()
              void participantQuery.refetch()
            }}
          >
            Retry
          </Button>
        </div>
      ) : (
        <>
          <div>
            <PageTitle icon={UserRound}>{participant.volunteer_name}</PageTitle>
            <p className="mt-1 text-sm text-muted-foreground">{event.title}</p>
          </div>

          {participant.attendance_review_required && (
            <Alert>
              <Clock3 />
              <AlertTitle>Attendance needs review</AlertTitle>
              <AlertDescription>
                {participant.check_out_at
                  ? "Check-in and check-out were recorded. Review the scans, then confirm Present or Absent."
                  : "This volunteer has no check-out record. Review the available details, then confirm Present or Absent."}
              </AlertDescription>
            </Alert>
          )}

          <div className="space-y-4">
            <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.3fr)_minmax(18rem,0.7fr)]">
              <Card className="border border-border shadow-none ring-0">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <UserRound className="size-4" /> Volunteer details
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-5">
                  <div className="flex items-center gap-4">
                    <Avatar className="size-14">
                      {safeAvatarUrl(participant.avatar_url) && (
                        <AvatarImage
                          src={safeAvatarUrl(participant.avatar_url)}
                          alt={`${participant.volunteer_name} avatar`}
                          referrerPolicy="no-referrer"
                        />
                      )}
                      <AvatarFallback>
                        {userInitials(participant.volunteer_name)}
                      </AvatarFallback>
                    </Avatar>
                    <div className="min-w-0">
                      <p className="flex flex-wrap items-center gap-2 font-medium">
                        {participant.volunteer_name}
                        {participant.participation_basis === "STAFF" && (
                          <Badge variant="outline" title={STAFF_HINT}>
                            Staff
                          </Badge>
                        )}
                      </p>
                      <p className="text-sm break-all text-muted-foreground">
                        {participant.email}
                      </p>
                    </div>
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="min-w-0 space-y-1">
                      <p className="text-sm text-muted-foreground">Phone</p>
                      <p className="font-medium break-words">
                        {participant.phone || "Not provided"}
                      </p>
                    </div>
                    <div className="min-w-0 space-y-1">
                      <p className="text-sm text-muted-foreground">Gender</p>
                      <p className="font-medium break-words">
                        {genderLabel(participant.gender)}
                      </p>
                    </div>
                    <div className="min-w-0 space-y-1">
                      <p className="text-sm text-muted-foreground">
                        Registration status
                      </p>
                      <p className="font-medium break-words">
                        {participant.status === "REGISTERED"
                          ? "Registered"
                          : "Withdrawn"}
                      </p>
                    </div>
                    <div className="min-w-0 space-y-1">
                      <p className="text-sm text-muted-foreground">
                        Registered on
                      </p>
                      <p className="font-medium break-words">
                        {dateLabel(participant.registered_at)}
                      </p>
                    </div>
                  </div>
                  {participant.status === "CANCELLED" && (
                    <div className="space-y-4 rounded-lg border bg-muted/20 p-4">
                      <div className="min-w-0 space-y-1">
                        <p className="text-sm text-muted-foreground">
                          Withdrawn on
                        </p>
                        <p className="font-medium break-words">
                          {dateLabel(participant.cancelled_at)}
                        </p>
                      </div>
                      <div className="min-w-0 space-y-1">
                        <p className="text-sm text-muted-foreground">
                          Withdrawal reason
                        </p>
                        <p className="font-medium break-words whitespace-pre-wrap">
                          {participant.cancellation_reason?.trim() ||
                            "No reason was provided."}
                        </p>
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>
              <Card className="border border-border shadow-none ring-0">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Clock3 className="size-4" />
                    Volunteer hours
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  {serviceHoursQuery.isPending ? (
                    <Skeleton className="h-14 w-full" />
                  ) : serviceHoursQuery.isError ? (
                    <p className="text-sm text-muted-foreground">
                      Volunteer-hour details could not be loaded.
                    </p>
                  ) : serviceHourRecord ? (
                    <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-muted/50 p-3">
                      <div>
                        <p className="font-medium">
                          {serviceHourRecord.hours} hours
                        </p>
                        <p className="text-sm text-muted-foreground">
                          {serviceHourRecord.source === "EVENT_CREDIT"
                            ? "Assigned hours from confirmed sessions"
                            : serviceHourRecord.source === "MANUAL"
                              ? "Entered manually"
                              : "Calculated from check-in and check-out"}
                        </p>
                      </div>
                      <StatusBadge>
                        {serviceHourRecord.status === "PENDING"
                          ? "Awaiting verification"
                          : serviceHourRecord.status === "VERIFIED"
                            ? "Verified"
                            : "Rejected"}
                      </StatusBadge>
                    </div>
                  ) : (
                    <p className="text-sm text-muted-foreground">
                      No volunteer hours have been submitted for this event yet.
                    </p>
                  )}
                  {serviceHourRecord?.counts_toward_total === false && (
                    <p className="text-sm text-muted-foreground">
                      This person is an administrator, so these hours are kept
                      for certificates but do not count toward their total or
                      badges.
                    </p>
                  )}
                  {serviceHourRecord?.review_note && (
                    <p className="text-sm text-muted-foreground">
                      Review note: {serviceHourRecord.review_note}
                    </p>
                  )}
                  {eventHasEnded &&
                    participant.attendance_status === "PRESENT" &&
                    (!participant.check_in_at || !participant.check_out_at) &&
                    !serviceHourRecord && (
                      <p className="border-t pt-4 text-sm text-muted-foreground">
                        Once attendance is confirmed as Present, the full
                        scheduled event hours will be verified automatically.
                      </p>
                    )}
                  {canVerifyHours &&
                    serviceHourRecord?.status === "PENDING" && (
                      <div className="space-y-3 border-t pt-4">
                        <h3 className="font-medium">Review submitted hours</h3>
                        <div className="flex flex-wrap gap-2">
                          <Button
                            disabled={serviceHoursReviewMutation.isPending}
                            onClick={() =>
                              serviceHoursReviewMutation.mutate({
                                decision: "VERIFIED",
                              })
                            }
                          >
                            Verify {serviceHourRecord.hours} hours
                          </Button>
                          <Button
                            variant="outline"
                            disabled={
                              serviceHoursReviewMutation.isPending ||
                              rejectionNote.trim().length < 3
                            }
                            onClick={() =>
                              serviceHoursReviewMutation.mutate({
                                decision: "REJECTED",
                                note: rejectionNote,
                              })
                            }
                          >
                            Return for correction
                          </Button>
                        </div>
                        <Textarea
                          value={rejectionNote}
                          onChange={(e) => setRejectionNote(e.target.value)}
                          placeholder="Add a reason before returning hours for correction"
                          aria-label="Reason for rejecting volunteer hours"
                        />
                      </div>
                    )}
                </CardContent>
              </Card>
            </div>

            <Card className="border border-border shadow-none ring-0">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <CalendarDays className="size-4" /> Attendance
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="space-y-2">
                    <p className="text-sm text-muted-foreground">
                      Attendance status
                    </p>
                    <StatusBadge>
                      {participant.status === "CANCELLED"
                        ? "Withdrawn"
                        : participant.attendance_review_required
                          ? "Needs review"
                          : participant.attendance_status === "NOT_MARKED"
                            ? "Not marked"
                            : participant.attendance_status === "PRESENT"
                              ? "Present"
                              : "Absent"}
                    </StatusBadge>
                  </div>
                  {event.sessions.length === 0 &&
                    canRecord &&
                    participant.status === "REGISTERED" &&
                    (eventAllowsAttendance || canCorrectAttendance) && (
                      <Select
                        items={[
                          ...(participant.attendance_review_required
                            ? [
                                {
                                  value: "REVIEW_REQUIRED",
                                  label: "Needs review",
                                },
                              ]
                            : []),
                          ...(!participant.attendance_review_required &&
                          eventAllowsAttendance
                            ? [{ value: "NOT_MARKED", label: "Not marked" }]
                            : []),
                          {
                            value: "PRESENT",
                            label: participant.attendance_review_required
                              ? "Confirm present"
                              : "Present",
                          },
                          {
                            value: "ABSENT",
                            label: participant.attendance_review_required
                              ? "Confirm absent"
                              : "Absent",
                          },
                        ]}
                        value={statusValue}
                        disabled={attendanceMutation.isPending}
                        onValueChange={(value) => {
                          if (
                            value === "PRESENT" ||
                            value === "ABSENT" ||
                            value === "NOT_MARKED"
                          ) {
                            if (
                              participant.attendance_review_required &&
                              (value === "PRESENT" || value === "ABSENT")
                            ) {
                              setPendingReviewAction(value)
                            } else {
                              attendanceMutation.mutate(value)
                            }
                          }
                        }}
                      >
                        <SelectTrigger
                          aria-label="Change attendance status"
                          className="w-48"
                        >
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {participant.attendance_review_required && (
                            <SelectItem value="REVIEW_REQUIRED" disabled>
                              Needs review
                            </SelectItem>
                          )}
                          {!participant.attendance_review_required &&
                            eventAllowsAttendance && (
                              <SelectItem value="NOT_MARKED">
                                Not marked
                              </SelectItem>
                            )}
                          <SelectItem value="PRESENT">
                            {participant.attendance_review_required
                              ? "Confirm present"
                              : "Present"}
                          </SelectItem>
                          <SelectItem value="ABSENT" disabled={!eventHasEnded}>
                            {participant.attendance_review_required
                              ? "Confirm absent"
                              : "Absent"}
                          </SelectItem>
                        </SelectContent>
                      </Select>
                    )}
                </div>
                {event.sessions.length === 0 && (
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="min-w-0 space-y-1">
                      <p className="text-sm text-muted-foreground">
                        Checked in
                      </p>
                      <p className="font-medium break-words">
                        {dateLabel(participant.check_in_at)}
                      </p>
                    </div>
                    <div className="min-w-0 space-y-1">
                      <p className="text-sm text-muted-foreground">
                        Checked out
                      </p>
                      <p className="font-medium break-words">
                        {dateLabel(participant.check_out_at)}
                      </p>
                    </div>
                  </div>
                )}
                {event.sessions.length > 0 && (
                  <div className="space-y-4 border-t pt-4">
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                      <div>
                        <h3 className="font-medium">Attendance by day</h3>
                        <p className="text-sm text-muted-foreground">
                          Showing {filteredAttendanceSessions.length} of{" "}
                          {allAttendanceSessions.length} event days
                        </p>
                      </div>
                      <Select
                        items={[
                          {
                            value: "ALL",
                            label: `All days (${allAttendanceSessions.length})`,
                          },
                          {
                            value: "REVIEW_REQUIRED",
                            label: `Needs review (${attendanceStatusCounts.REVIEW_REQUIRED})`,
                          },
                          {
                            value: "NOT_MARKED",
                            label: `Not marked (${attendanceStatusCounts.NOT_MARKED})`,
                          },
                          {
                            value: "PRESENT",
                            label: `Present (${attendanceStatusCounts.PRESENT})`,
                          },
                          {
                            value: "ABSENT",
                            label: `Absent (${attendanceStatusCounts.ABSENT})`,
                          },
                        ]}
                        value={attendanceDayFilter}
                        onValueChange={(value) => {
                          if (
                            value !== "ALL" &&
                            value !== "REVIEW_REQUIRED" &&
                            value !== "NOT_MARKED" &&
                            value !== "PRESENT" &&
                            value !== "ABSENT"
                          )
                            return
                          setAttendanceDayFilter(value)
                          const matchingSessions = allAttendanceSessions.filter(
                            (session) =>
                              value === "ALL" ||
                              attendanceStatusForSession(session.id) === value
                          )
                          const matchingWeeks = [
                            ...new Set(
                              matchingSessions.map((session) =>
                                attendanceWeekKey(session.session_date)
                              )
                            ),
                          ]
                          const currentWeek = attendanceWeekKey(new Date())
                          setExpandedAttendanceWeeks(
                            value === "ALL"
                              ? [
                                  matchingWeeks.includes(currentWeek)
                                    ? currentWeek
                                    : matchingWeeks[0],
                                ].filter((key): key is string => Boolean(key))
                              : matchingWeeks.slice(0, 1)
                          )
                        }}
                      >
                        <SelectTrigger
                          aria-label="Filter attendance days by status"
                          className="w-full sm:w-56"
                        >
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="ALL">
                            All days ({allAttendanceSessions.length})
                          </SelectItem>
                          <SelectItem value="REVIEW_REQUIRED">
                            Needs review (
                            {attendanceStatusCounts.REVIEW_REQUIRED})
                          </SelectItem>
                          <SelectItem value="NOT_MARKED">
                            Not marked ({attendanceStatusCounts.NOT_MARKED})
                          </SelectItem>
                          <SelectItem value="PRESENT">
                            Present ({attendanceStatusCounts.PRESENT})
                          </SelectItem>
                          <SelectItem value="ABSENT">
                            Absent ({attendanceStatusCounts.ABSENT})
                          </SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    {attendanceWeekGroups.length > 0 ? (
                      <Accordion
                        className="rounded-lg border px-3 sm:px-4"
                        multiple
                        value={
                          expandedAttendanceWeeks ??
                          (defaultAttendanceWeek ? [defaultAttendanceWeek] : [])
                        }
                        onValueChange={setExpandedAttendanceWeeks}
                      >
                        {attendanceWeekGroups.map((group) => {
                          const reviewCount = group.sessions.filter(
                            (session) =>
                              attendanceStatusForSession(session.id) ===
                              "REVIEW_REQUIRED"
                          ).length
                          return (
                            <AccordionItem key={group.key} value={group.key}>
                              <AccordionTrigger className="hover:no-underline">
                                <span className="flex min-w-0 flex-1 flex-col gap-1 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
                                  <span>
                                    Week of {attendanceWeekLabel(group.key)}
                                  </span>
                                  <span className="text-xs font-normal text-muted-foreground">
                                    {group.sessions.length} event days
                                    {reviewCount > 0
                                      ? ` · ${reviewCount} need review`
                                      : ""}
                                  </span>
                                </span>
                              </AccordionTrigger>
                              <AccordionContent>
                                <div className="divide-y">
                                  {group.sessions.map((session) => {
                                    const attendance =
                                      participant.session_attendance.find(
                                        (row) => row.session_id === session.id
                                      )
                                    const status =
                                      attendance?.attendance_status ??
                                      "NOT_MARKED"
                                    const sessionHasStarted =
                                      currentTime !== null &&
                                      currentTime >=
                                        new Date(session.start_at).getTime()
                                    const sessionHasEnded =
                                      currentTime !== null &&
                                      currentTime >=
                                        new Date(session.end_at).getTime()
                                    return (
                                      <div
                                        key={session.id}
                                        className="grid gap-3 py-3 first:pt-0 last:pb-1 sm:grid-cols-[minmax(0,1fr)_11rem] sm:items-center"
                                      >
                                        <div className="min-w-0 space-y-1">
                                          <div className="flex flex-wrap items-center gap-2">
                                            <p className="leading-5 font-medium">
                                              Day {session.session_order + 1} ·{" "}
                                              {new Date(
                                                `${session.session_date}T12:00:00Z`
                                              ).toLocaleDateString(undefined, {
                                                weekday: "short",
                                                month: "short",
                                                day: "numeric",
                                                year: "numeric",
                                                timeZone: "UTC",
                                              })}
                                            </p>
                                            <StatusBadge>
                                              {attendance?.attendance_review_required
                                                ? "Needs review"
                                                : status === "PRESENT"
                                                  ? "Present"
                                                  : status === "ABSENT"
                                                    ? "Absent"
                                                    : "Not marked"}
                                            </StatusBadge>
                                          </div>
                                          <p className="text-sm text-muted-foreground">
                                            {eventTimeLabel(
                                              session.start_at,
                                              event.timezone_name
                                            )}{" "}
                                            –{" "}
                                            {eventTimeLabel(
                                              session.end_at,
                                              event.timezone_name
                                            )}{" "}
                                            · {session.service_hours} credited
                                            hours
                                          </p>
                                          <p className="text-sm text-muted-foreground">
                                            Check-in:{" "}
                                            {eventTimeLabel(
                                              attendance?.check_in_at ?? null,
                                              event.timezone_name
                                            )}{" "}
                                            · Check-out:{" "}
                                            {eventTimeLabel(
                                              attendance?.check_out_at ?? null,
                                              event.timezone_name
                                            )}
                                          </p>
                                          {attendance?.review_note && (
                                            <p className="text-sm text-muted-foreground">
                                              Coordinator note:{" "}
                                              {attendance.review_note}
                                            </p>
                                          )}
                                        </div>
                                        {canRecord &&
                                          participant.status === "REGISTERED" &&
                                          (eventAllowsAttendance ||
                                            event.status === "COMPLETED") && (
                                            <Select
                                              items={[
                                                {
                                                  value: "NOT_MARKED",
                                                  label: "Not marked",
                                                },
                                                {
                                                  value: "PRESENT",
                                                  label: "Present",
                                                },
                                                {
                                                  value: "ABSENT",
                                                  label: "Absent",
                                                },
                                              ]}
                                              value={status}
                                              disabled={
                                                attendanceMutation.isPending ||
                                                !sessionHasStarted
                                              }
                                              onValueChange={(value) => {
                                                if (
                                                  value === "NOT_MARKED" ||
                                                  value === "PRESENT" ||
                                                  value === "ABSENT"
                                                ) {
                                                  attendanceMutation.mutate({
                                                    action: value,
                                                    sessionId: session.id,
                                                  })
                                                }
                                              }}
                                            >
                                              <SelectTrigger
                                                aria-label={`Attendance for day ${session.session_order + 1}`}
                                                className="w-full sm:w-44"
                                              >
                                                <SelectValue />
                                              </SelectTrigger>
                                              <SelectContent>
                                                <SelectItem
                                                  value="NOT_MARKED"
                                                  disabled={
                                                    !eventAllowsAttendance
                                                  }
                                                >
                                                  Not marked
                                                </SelectItem>
                                                <SelectItem value="PRESENT">
                                                  Present
                                                </SelectItem>
                                                <SelectItem
                                                  value="ABSENT"
                                                  disabled={!sessionHasEnded}
                                                >
                                                  Absent
                                                </SelectItem>
                                              </SelectContent>
                                            </Select>
                                          )}
                                      </div>
                                    )
                                  })}
                                </div>
                              </AccordionContent>
                            </AccordionItem>
                          )
                        })}
                      </Accordion>
                    ) : (
                      <p className="rounded-lg border p-4 text-sm text-muted-foreground">
                        No event days match this attendance status.
                      </p>
                    )}
                  </div>
                )}
                {event.sessions.length === 0 &&
                  canRecord &&
                  participant.status === "REGISTERED" &&
                  eventAllowsAttendance && (
                    <div className="flex flex-wrap gap-2 border-t pt-4">
                      <Button
                        variant="outline"
                        disabled={
                          attendanceMutation.isPending ||
                          participant.attendance_review_required ||
                          serviceHourRecord?.status === "VERIFIED" ||
                          Boolean(participant.check_in_at)
                        }
                        onClick={() => attendanceMutation.mutate("CHECK_IN")}
                      >
                        <LogIn className="size-4" />
                        {participant.check_in_at
                          ? "Checked in"
                          : "Record check-in"}
                      </Button>
                      <Button
                        variant="outline"
                        disabled={
                          attendanceMutation.isPending ||
                          participant.attendance_review_required ||
                          serviceHourRecord?.status === "VERIFIED" ||
                          !participant.check_in_at ||
                          Boolean(participant.check_out_at)
                        }
                        onClick={() => attendanceMutation.mutate("CHECK_OUT")}
                      >
                        <LogOut className="size-4" />
                        {participant.check_out_at
                          ? "Checked out"
                          : "Record check-out"}
                      </Button>
                    </div>
                  )}
                {!canRecord && (
                  <p className="border-t pt-4 text-sm text-muted-foreground">
                    You can view this attendance record but do not have
                    permission to change it.
                  </p>
                )}
                {participant.status === "CANCELLED" && (
                  <p className="border-t pt-4 text-sm text-muted-foreground">
                    Withdrawn registrations are excluded from attendance
                    actions.
                  </p>
                )}
                {!eventAllowsAttendance &&
                  !canCorrectAttendance &&
                  participant.status === "REGISTERED" && (
                    <p className="border-t pt-4 text-sm text-muted-foreground">
                      Attendance changes are closed for this event.
                    </p>
                  )}
                {eventAllowsAttendance &&
                  !participant.attendance_review_required &&
                  participant.check_in_at &&
                  participant.check_out_at && (
                    <p className="flex items-center gap-2 border-t pt-4 text-sm text-muted-foreground">
                      <Check className="size-4" /> Check-in and check-out have
                      both been recorded.
                    </p>
                  )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
      <AlertDialog
        open={pendingReviewAction !== null}
        onOpenChange={(open) => {
          if (!open && !attendanceMutation.isPending)
            setPendingReviewAction(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              Confirm attendance as {pendingReviewAction?.toLowerCase()}?
            </AlertDialogTitle>
            <AlertDialogDescription>
              This review decision is final. After you mark this participant
              Present or Absent, the attendance record cannot be changed again.
            </AlertDialogDescription>
            <div className="flex justify-end gap-2">
              <AlertDialogCancel
                render={
                  <Button
                    type="button"
                    variant="outline"
                    disabled={attendanceMutation.isPending}
                  />
                }
              >
                Go back
              </AlertDialogCancel>
              <Button
                disabled={!pendingReviewAction || attendanceMutation.isPending}
                onClick={() => {
                  if (pendingReviewAction)
                    attendanceMutation.mutate(pendingReviewAction)
                }}
              >
                {attendanceMutation.isPending
                  ? "Saving…"
                  : `Confirm ${pendingReviewAction?.toLowerCase()}`}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </section>
  )
}
