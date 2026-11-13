"use client"

import { StatusBadge } from "@/components/ui/status-badge"

import { useState } from "react"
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
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import {
  eventKeys,
  updateParticipantAttendance,
} from "@/features/events/api/events-api"
import {
  useEvent,
  useEventParticipant,
} from "@/features/events/hooks/use-events"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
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
  const [pendingReviewAction, setPendingReviewAction] = useState<
    "PRESENT" | "ABSENT" | null
  >(null)
  const [rejectionNote, setRejectionNote] = useState("")
  const eventQuery = useEvent(eventId)
  const participantQuery = useEventParticipant(eventId, registrationId)
  const queryClient = useQueryClient()
  const access = usePermissions()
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
  const canRecord = access.can("checkins.record")
  const eventAllowsAttendance =
    event?.status === "OPEN" || event?.status === "FULL"
  const canResolveReview =
    event?.status === "COMPLETED" &&
    Boolean(participant?.attendance_review_required)
  const canVerifyHours = access.can("hours.verify")
  const serviceHourRecord = serviceHoursQuery.data
  const eventHasEnded =
    event?.status === "COMPLETED" || event?.status === "ARCHIVED"
  const refreshHours = async () => {
    await Promise.all([
      queryClient.invalidateQueries({
        queryKey: serviceHourKeys.participant(eventId, registrationId),
      }),
      queryClient.invalidateQueries({ queryKey: ["service-hours", "my"] }),
    ])
  }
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
      action: "CHECK_IN" | "CHECK_OUT" | "PRESENT" | "ABSENT" | "NOT_MARKED"
    ) => updateParticipantAttendance(eventId, registrationId, action),
    onSuccess: async (_updated, action) => {
      setPendingReviewAction(null)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: eventKeys.all }),
        queryClient.invalidateQueries({
          queryKey: serviceHourKeys.participant(eventId, registrationId),
        }),
        queryClient.invalidateQueries({ queryKey: ["service-hours", "my"] }),
      ])
      toast.success(
        action === "CHECK_IN"
          ? "Volunteer checked in."
          : action === "CHECK_OUT"
            ? "Volunteer checked out."
            : `Attendance marked ${action.toLowerCase().replaceAll("_", " ")}.`
      )
    },
    onError: (error: Error) =>
      toast.error(error.message || "Could not update attendance."),
  })
  const statusValue = participant?.attendance_review_required
    ? "REVIEW_REQUIRED"
    : participant?.attendance_status

  return (
    <section className="mx-auto w-full max-w-[1500px] min-w-0 space-y-5 p-5 sm:p-7 lg:p-8">
      <Button
        variant="outline"
        nativeButton={false}
        render={<Link href={`/dashboard/events/${eventId}/participants`} />}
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
                  ? "Both check-in and check-out are recorded, but this record is still flagged for review. Refresh the page; if it remains flagged, resolve it as Present or Absent."
                  : "This volunteer has no check-out record. Review the available details, then confirm Present or Absent."}
              </AlertDescription>
            </Alert>
          )}

          <div className="grid gap-4 xl:grid-cols-2">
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
                    <p className="font-medium">{participant.volunteer_name}</p>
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
                      {participant.gender || "Not specified"}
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
                  {canRecord &&
                    participant.status === "REGISTERED" &&
                    (eventAllowsAttendance || canResolveReview) && (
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
                          <SelectItem value="ABSENT">
                            {participant.attendance_review_required
                              ? "Confirm absent"
                              : "Absent"}
                          </SelectItem>
                        </SelectContent>
                      </Select>
                    )}
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="min-w-0 space-y-1">
                    <p className="text-sm text-muted-foreground">Checked in</p>
                    <p className="font-medium break-words">
                      {dateLabel(participant.check_in_at)}
                    </p>
                  </div>
                  <div className="min-w-0 space-y-1">
                    <p className="text-sm text-muted-foreground">Checked out</p>
                    <p className="font-medium break-words">
                      {dateLabel(participant.check_out_at)}
                    </p>
                  </div>
                </div>
                {canRecord &&
                  participant.status === "REGISTERED" &&
                  eventAllowsAttendance && (
                    <div className="flex flex-wrap gap-2 border-t pt-4">
                      <Button
                        variant="outline"
                        disabled={
                          attendanceMutation.isPending ||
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
                  !canResolveReview &&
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
                        {serviceHourRecord.source === "MANUAL"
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
                {canVerifyHours && serviceHourRecord?.status === "PENDING" && (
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
