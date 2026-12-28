"use client"

import { useRouter } from "next/navigation"
import { showScheduleConflict } from "@/features/events/lib/event-form-errors"

import { EventBannerBackground } from "@/features/events/components/event-banner-background"
import { EventShareButton } from "@/features/events/components/event-share-button"
import { eventSharePath } from "@/features/events/lib/event-share"

import { StatusBadge } from "@/components/ui/status-badge"

import Link from "next/link"
import { useEffect, useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  MapPin,
  UserRound,
} from "lucide-react"
import { toast } from "sonner"
import { ApiError } from "@/lib/api/http"

import { PageTitle } from "@/components/page-title"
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
import {
  Avatar,
  AvatarFallback,
  AvatarGroup,
  AvatarGroupCount,
  AvatarImage,
} from "@/components/ui/avatar"
import { Button, buttonVariants } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import {
  ParticipationNotice,
  ParticipationRequirementsDialog,
} from "@/features/registration/components/participation-notice"
import { useMyOnboarding } from "@/features/registration/hooks/use-my-onboarding"
import {
  cancelMyEventRegistration,
  downloadMyEventCertificate,
  eventKeys,
  getEventAttachmentDownloadUrl,
  getMyEventAttendanceStatus,
  getMyEventCertificate,
  previewMyEventCertificate,
  registerForEvent,
  joinEventWaitlist,
  scanEventAttendance,
  type EventAttendanceScanResult,
} from "@/features/events/api/events-api"
import {
  invalidateEventParticipation,
  useVolunteerEventDetail,
} from "@/features/events/hooks/use-events"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { validateDownloadUrl } from "@/features/management/lib/workflow"
import type { EventCatalogItem } from "@/features/events/api/events-api"
import {
  canSubmitEventFeedback,
  volunteerEventFeedbackPath,
} from "@/features/events/lib/event-feedback"
import { formatEventDate } from "@/features/events/lib/event-time"
import { getMeetingLinkDetails } from "@/features/events/lib/meeting-link"
import {
  decodeAttendanceQrToken,
  type AttendanceQrIntent,
} from "@/features/events/lib/attendance-qr"
function ParticipantAvatars({
  count,
  urls = [],
}: {
  count: number
  urls?: string[]
}) {
  if (!count) return null
  const visible = Math.min(count, 3)
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b pb-3">
      <AvatarGroup aria-hidden="true">
        {Array.from({ length: visible }, (_, index) => {
          let src: string | undefined
          if (urls[index]) {
            try {
              src = validateDownloadUrl(urls[index])
            } catch {
              // Keep the anonymous fallback if the image URL cannot be displayed.
            }
          }
          return (
            <Avatar key={index}>
              {src && (
                <AvatarImage src={src} alt="" referrerPolicy="no-referrer" />
              )}
              <AvatarFallback>
                <UserRound className="size-4" />
              </AvatarFallback>
            </Avatar>
          )
        })}
        {count > visible && (
          <AvatarGroupCount className="text-xs font-medium">
            +{count - visible}
          </AvatarGroupCount>
        )}
      </AvatarGroup>
      <p className="text-sm text-muted-foreground">
        {count.toLocaleString()} {count === 1 ? "person" : "people"} registered
      </p>
    </div>
  )
}

function CatalogBadges({ items }: { items: EventCatalogItem[] }) {
  return items.length ? (
    <div className="flex min-w-0 flex-wrap gap-2">
      {items.map((item) => (
        <Badge
          key={item.id}
          variant="outline"
          className="h-auto max-w-full min-w-0 leading-snug break-words whitespace-normal"
        >
          {item.name}
        </Badge>
      ))}
    </div>
  ) : (
    <span className="text-sm text-muted-foreground">None selected</span>
  )
}

function registrationCountdown(value: string | null, now: number) {
  if (!value) return null
  const deadline = new Date(value).getTime()
  if (!Number.isFinite(deadline)) return null
  const remainingMs = deadline - now
  if (remainingMs <= 0) return null
  const totalSeconds = Math.floor(remainingMs / 1000)
  return {
    days: Math.floor(totalSeconds / 86_400),
    hours: Math.floor((totalSeconds % 86_400) / 3_600),
    minutes: Math.floor((totalSeconds % 3_600) / 60),
    seconds: totalSeconds % 60,
  }
}

export function VolunteerEventDetailsPage({
  eventId,
  attendanceToken,
}: {
  eventId: string
  attendanceToken?: string
}) {
  return (
    <PermissionGate permissions="activities.read">
      <VolunteerEventDetailsContent
        key={eventId}
        eventId={eventId}
        attendanceToken={attendanceToken}
      />
    </PermissionGate>
  )
}

function VolunteerEventDetailsContent({
  eventId,
  attendanceToken,
}: {
  eventId: string
  attendanceToken?: string
}) {
  const router = useRouter()
  const access = usePermissions()
  const onboarding = useMyOnboarding()
  const [requirementsOpen, setRequirementsOpen] = useState(false)
  const queryClient = useQueryClient()
  const user = useCurrentUser()
  const query = useVolunteerEventDetail(eventId)
  const event = query.data
  const [clockNow, setClockNow] = useState(() => Date.now())
  useEffect(() => {
    if (!event?.registration_closes_at && !attendanceToken) return
    const interval = window.setInterval(() => setClockNow(Date.now()), 1000)
    return () => window.clearInterval(interval)
  }, [event?.registration_closes_at, attendanceToken])
  const meetingPreview = event?.meeting_link
    ? getMeetingLinkDetails(event.meeting_link)
    : null
  const bannerQuery = useQuery({
    queryKey: [
      "events",
      "banner",
      eventId,
      user.data?.id ?? "signed-out",
      query.data?.banner_image?.id,
    ],
    queryFn: () =>
      getEventAttachmentDownloadUrl(eventId, query.data!.banner_image!.id),
    enabled: Boolean(query.data?.banner_image?.id),
  })
  const [certificate, setCertificate] = useState<Awaited<
    ReturnType<typeof getMyEventCertificate>
  > | null>(null)
  const [certificateLoading, setCertificateLoading] = useState(false)
  const [certificateDownloading, setCertificateDownloading] = useState(false)
  const [certificateError, setCertificateError] = useState("")
  const [certificateNotIssued, setCertificateNotIssued] = useState(false)
  const [certificatePreviewOpen, setCertificatePreviewOpen] = useState(false)
  const [certificatePreviewUrl, setCertificatePreviewUrl] = useState<
    string | null
  >(null)
  const [downloadingAttachmentId, setDownloadingAttachmentId] = useState<
    string | null
  >(null)
  const [withdrawDialogOpen, setWithdrawDialogOpen] = useState(false)
  const [withdrawalReason, setWithdrawalReason] = useState("")
  const intent = attendanceToken
    ? decodeAttendanceQrToken(attendanceToken)
    : null
  const attendanceIntent = intent?.eventId === eventId ? intent : null
  const attendanceIntentError =
    attendanceToken && !attendanceIntent
      ? "This attendance link is invalid or belongs to another event. Scan the event QR code again."
      : ""
  const [attendanceScanResult, setAttendanceScanResult] =
    useState<EventAttendanceScanResult | null>(null)
  const [attendanceActionError, setAttendanceActionError] = useState("")
  const attendanceStatusQuery = useQuery({
    queryKey: [
      "events",
      "attendance-status",
      eventId,
      attendanceIntent?.sessionId ?? "single-session",
      user.data?.id ?? "signed-out",
    ],
    queryFn: ({ signal }) =>
      getMyEventAttendanceStatus(
        eventId,
        attendanceIntent?.sessionId ?? undefined,
        signal
      ),
    enabled: Boolean(
      attendanceIntent &&
      event?.current_user_registration_status === "REGISTERED" &&
      user.data?.id
    ),
    retry: false,
  })
  useEffect(
    () => () => {
      if (certificatePreviewUrl) URL.revokeObjectURL(certificatePreviewUrl)
    },
    [certificatePreviewUrl]
  )
  const registrationMutation = useMutation({
    mutationFn: async (
      input:
        | { action: "REGISTER" }
        | { action: "WAITLIST" }
        | { action: "LEAVE_WAITLIST" }
        | { action: "WITHDRAW"; reason: string }
    ) => {
      if (input.action === "REGISTER") return registerForEvent(eventId)
      if (input.action === "WAITLIST") return joinEventWaitlist(eventId)
      if (input.action === "LEAVE_WAITLIST") {
        await cancelMyEventRegistration(eventId)
        return { status: "LEFT_WAITLIST" as const }
      }
      await cancelMyEventRegistration(eventId, input.reason)
      return { status: "WITHDRAWN" as const }
    },
    onSuccess: async (result, input) => {
      toast.success(
        input.action === "REGISTER"
          ? "Your registration is confirmed."
          : input.action === "WAITLIST"
            ? result.status === "WAITLISTED"
              ? "You joined the event waitlist."
              : "A place was available, so your registration is confirmed."
            : input.action === "LEAVE_WAITLIST"
              ? "You left the event waitlist."
              : "You withdrew from the event."
      )
      if (input.action === "WITHDRAW") {
        setWithdrawDialogOpen(false)
        setWithdrawalReason("")
      }
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: async (error: Error, input) => {
      if (
        input.action === "REGISTER" &&
        error instanceof ApiError &&
        error.status === 403
      ) {
        const result = await onboarding.refetch()
        if (result.data && !result.data.volunteer.eligible_for_participation) {
          setRequirementsOpen(true)
          return
        }
      }
      if (showScheduleConflict(error, router.push)) return
      toast.error(error.message)
    },
  })
  const attendanceMutation = useMutation({
    mutationFn: (intent: AttendanceQrIntent) =>
      scanEventAttendance(intent.payload),
    onSuccess: async (result) => {
      setAttendanceScanResult(result)
      setAttendanceActionError("")
      toast.success(
        result.action === "CHECK_IN"
          ? "You’re checked in. Remember to check out before leaving."
          : "You’re checked out. Your attendance has been recorded."
      )
      window.history.replaceState(null, "", window.location.pathname)
      await invalidateEventParticipation(queryClient, eventId)
    },
    onError: (error: Error) => setAttendanceActionError(error.message),
  })
  if (query.isPending)
    return (
      <main className="mx-auto max-w-5xl space-y-4 p-5 sm:p-8">
        <Skeleton className="h-10 w-40" />
        <Skeleton className="h-48 w-full" />
        <Skeleton className="h-96 w-full" />
      </main>
    )
  if (query.isError || !event) {
    const unavailable =
      !query.isError ||
      (query.error instanceof ApiError &&
        (query.error.status === 403 || query.error.status === 404))
    return (
      <main className="mx-auto w-full max-w-5xl space-y-6 p-5 sm:p-8">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/volunteer-events" />}
        >
          <ArrowLeft aria-hidden="true" />
          Back to events
        </Button>
        <div>
          <PageTitle icon={CalendarDays}>Event details</PageTitle>
        </div>
        <Card>
          <CardContent className="flex flex-col items-start gap-4 py-2">
            <div className="flex size-10 items-center justify-center rounded-lg bg-muted text-muted-foreground">
              <CalendarDays className="size-5" aria-hidden="true" />
            </div>
            <div className="space-y-1.5">
              <h2 className="text-base font-semibold">
                {unavailable ? "Event unavailable" : "Could not load event"}
              </h2>
              <p className="max-w-xl text-sm leading-6 text-muted-foreground">
                {unavailable
                  ? "This event may have been removed or you may no longer have access to it."
                  : "There was a problem loading this event. Try again."}
              </p>
            </div>
            {unavailable ? (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/volunteer-events" />}
              >
                Discover events
              </Button>
            ) : (
              <Button onClick={() => void query.refetch()}>Try again</Button>
            )}
          </CardContent>
        </Card>
      </main>
    )
  }

  const registered = event.current_user_registration_status === "REGISTERED"
  const waitlisted = event.current_user_registration_status === "WAITLISTED"
  const participated =
    registered && event.current_user_attendance_status === "PRESENT"
  const completed = event.status === "COMPLETED" || event.status === "ARCHIVED"
  const canGiveFeedback =
    access.can("registrations.create") && canSubmitEventFeedback(event)
  const canGetCertificate = event.current_user_has_certificate
  const canViewFeedback =
    canGiveFeedback || Boolean(event.current_user_feedback)
  const eventStatusLabel =
    participated && completed
      ? "Participated"
      : registered
        ? "Registered"
        : waitlisted
          ? "Waitlisted"
          : event.current_user_registration_status === "CANCELLED"
            ? "Withdrawn"
            : event.status === "COMPLETED" || event.status === "ARCHIVED"
              ? "Completed"
              : event.status === "FULL"
                ? "Full"
                : "Registration open"
  const attendanceSession = attendanceIntent?.sessionId
    ? event.sessions.find(
        (session) => session.id === attendanceIntent.sessionId
      )
    : null
  const attendanceSessionLabel = attendanceSession
    ? `Day ${attendanceSession.session_order + 1} · ${new Date(`${attendanceSession.session_date}T12:00:00Z`).toLocaleDateString(undefined, { dateStyle: "full", timeZone: "UTC" })}`
    : "Event attendance"
  const attendanceSchedule =
    event.sessions.length > 0 ? attendanceSession : event
  const attendanceStartsAt = attendanceSchedule?.start_at
  const attendanceEndsAt = attendanceSchedule?.end_at
  const isCheckoutQr = attendanceIntent?.action === "CHECK_OUT"
  const attendanceStatus = attendanceScanResult ?? attendanceStatusQuery.data
  const checkedInAt = attendanceStatus?.check_in_at ?? null
  const checkedOutAt = attendanceStatus?.check_out_at ?? null
  const hourMs = 60 * 60 * 1000
  const scanLeadMs = checkedInAt ? hourMs : 30 * 60 * 1000
  const attendanceOpensAt = attendanceStartsAt
    ? new Date(Date.parse(attendanceStartsAt) - scanLeadMs).toISOString()
    : null
  const attendanceOpensLater =
    attendanceOpensAt && clockNow < Date.parse(attendanceOpensAt)
  const checkoutDeadline = attendanceEndsAt
    ? new Date(Date.parse(attendanceEndsAt) + 3 * hourMs).toISOString()
    : null
  const attendanceClosesAt = checkedInAt ? checkoutDeadline : attendanceEndsAt
  const attendanceClosed =
    event.status === "ARCHIVED" ||
    (attendanceClosesAt && clockNow > Date.parse(attendanceClosesAt))
  const registrationOpen =
    (event.status === "OPEN" || event.status === "FULL") &&
    Boolean(
      event.registration_closes_at &&
      new Date(event.registration_closes_at) >= new Date()
    ) &&
    Boolean(event.end_at && new Date(event.end_at) > new Date())
  const canWithdraw =
    access.can("registrations.cancel") &&
    (registered || waitlisted) &&
    !participated &&
    (!event.start_at || new Date(event.start_at) > new Date())
  const spotsLeft =
    event.capacity === null
      ? null
      : Math.max(event.capacity - event.registered_count, 0)
  const countdown = registrationCountdown(
    event.registration_closes_at,
    clockNow
  )
  function submitWithdrawal(formEvent: FormEvent<HTMLFormElement>) {
    formEvent.preventDefault()
    const reason = withdrawalReason.trim()
    if (reason.length < 3) {
      toast.error("Please provide a reason of at least 3 characters.")
      return
    }
    registrationMutation.mutate({ action: "WITHDRAW", reason })
  }

  async function showCertificate() {
    if (certificate && certificatePreviewUrl) {
      setCertificatePreviewOpen(true)
      return
    }
    setCertificateLoading(true)
    setCertificateError("")
    setCertificateNotIssued(false)
    try {
      const [data, previewPdf] = await Promise.all([
        getMyEventCertificate(eventId),
        previewMyEventCertificate(eventId),
      ])
      setCertificatePreviewUrl(URL.createObjectURL(previewPdf))
      setCertificate(data)
      setCertificatePreviewOpen(true)
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        setCertificateNotIssued(true)
        setCertificateError(
          "This certificate is currently unavailable. Reload the event for the latest status."
        )
      } else {
        setCertificateError(
          error instanceof Error
            ? error.message
            : "Could not load the certificate."
        )
      }
    } finally {
      setCertificateLoading(false)
    }
  }

  async function downloadCertificate() {
    setCertificateDownloading(true)
    try {
      const blob = await downloadMyEventCertificate(eventId)
      const objectUrl = URL.createObjectURL(blob)
      const link = document.createElement("a")
      const safeEventTitle = (event?.title || "event")
        .trim()
        .replace(/[^\w.-]+/g, "-")
      link.href = objectUrl
      link.download = certificate
        ? `Certificate-${certificate.certificate_code}.pdf`
        : `${safeEventTitle}-certificate.pdf`
      document.body.append(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        setCertificateNotIssued(true)
        setCertificateError(
          "This certificate is currently unavailable. Reload the event for the latest status."
        )
      } else {
        toast.error(
          error instanceof Error
            ? error.message
            : "Could not download the certificate."
        )
      }
    } finally {
      setCertificateDownloading(false)
    }
  }

  async function downloadAttachment(fileId: string) {
    const tab = window.open("about:blank", "_blank")
    if (!tab) {
      toast.error("Allow pop-ups to download this attachment.")
      return
    }
    tab.opener = null
    setDownloadingAttachmentId(fileId)
    try {
      const result = await getEventAttachmentDownloadUrl(eventId, fileId)
      tab.location.href = validateDownloadUrl(result.download_url)
    } catch (error) {
      tab.close()
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not download this attachment."
      )
    } finally {
      setDownloadingAttachmentId(null)
    }
  }

  return (
    <main className="mx-auto w-full max-w-5xl space-y-4 p-5 sm:p-7 lg:p-8">
      <Button
        variant="outline"
        nativeButton={false}
        render={<Link href="/dashboard/volunteer-events" />}
      >
        <ArrowLeft className="mr-2 size-4" />
        Back to events
      </Button>
      <ParticipationNotice />
      <ParticipationRequirementsDialog
        open={requirementsOpen}
        onOpenChange={setRequirementsOpen}
      />
      <section
        role="img"
        aria-label={`${event.title} event banner`}
        className="relative h-36 overflow-hidden rounded-xl border sm:h-48"
      >
        <EventBannerBackground
          imageUrl={bannerQuery.data?.download_url}
          theme={event.banner_theme}
          seed={event.title}
        />
      </section>

      <Card className="py-0">
        <CardContent className="flex flex-wrap items-start justify-between gap-4 p-4 sm:p-6">
          <div className="min-w-0">
            <PageTitle icon={CalendarDays}>{event.title}</PageTitle>
            <p className="mt-1 text-sm text-muted-foreground">
              View event details, volunteer requirements, and registration
              options.
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <StatusBadge>{eventStatusLabel}</StatusBadge>
              <Badge variant="outline">{event.event_type_name}</Badge>
              {event.visibility_scope === "ALL_VOLUNTEERS" && (
                <Badge variant="outline">National event</Badge>
              )}
            </div>
          </div>
          <EventShareButton
            path={eventSharePath(event)}
            title={event.title}
            size="sm"
            className="sm:mt-3"
          />
        </CardContent>
      </Card>

      {(attendanceIntent || attendanceIntentError) && (
        <Card aria-live="polite">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              {checkedInAt ? (
                <CheckCircle2 className="size-5" />
              ) : (
                <CalendarDays className="size-5" />
              )}
              {attendanceIntentError
                ? "Attendance link unavailable"
                : !registered
                  ? "You haven’t registered for this event"
                  : checkedOutAt
                    ? "You’re checked out"
                    : checkedInAt
                      ? "You’re checked in"
                      : attendanceClosed
                        ? "Attendance is closed"
                        : attendanceOpensLater
                          ? isCheckoutQr
                            ? "Check-out hasn’t opened yet"
                            : "Check-in hasn’t opened yet"
                          : isCheckoutQr
                            ? "Check out from this event"
                            : "Check in to this event"}
            </CardTitle>
            <CardDescription>
              {attendanceIntentError || attendanceSessionLabel}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {attendanceIntentError ? null : !registered ? (
              <p className="text-sm text-muted-foreground">
                Register for this event before using its check-in or check-out
                QR code.
              </p>
            ) : attendanceStatusQuery.isPending && !attendanceScanResult ? (
              <p role="status" className="text-sm text-muted-foreground">
                Checking your attendance…
              </p>
            ) : attendanceStatusQuery.isError && !attendanceScanResult ? (
              <p role="alert" className="text-sm text-destructive">
                We couldn’t load your attendance status. Refresh this page and
                scan the code again.
              </p>
            ) : checkedOutAt ? (
              <p className="text-sm">
                Check-out recorded at{" "}
                {formatEventDate(checkedOutAt, event.timezone_name)}.
                {attendanceStatus?.attendance_review_required &&
                  " A coordinator will review your attendance before hours are credited."}
              </p>
            ) : checkedInAt ? (
              <div className="space-y-3 text-sm">
                <div className="space-y-1">
                  <p>
                    Check-in recorded at{" "}
                    {formatEventDate(checkedInAt, event.timezone_name)}.
                  </p>
                  {attendanceClosed ? (
                    <p className="text-muted-foreground">
                      Attendance is closed. Ask the event coordinator for help
                      if you missed check-out.
                    </p>
                  ) : (
                    <p className="text-muted-foreground">
                      Scan the check-out code before you leave.
                      {checkoutDeadline && (
                        <>
                          {" "}
                          Check-out closes at{" "}
                          {formatEventDate(
                            checkoutDeadline,
                            event.timezone_name
                          )}
                          .
                        </>
                      )}
                    </p>
                  )}
                </div>
                {attendanceActionError && (
                  <p role="alert" className="text-sm text-destructive">
                    {attendanceActionError}
                  </p>
                )}
                {isCheckoutQr && !attendanceOpensLater && !attendanceClosed && (
                  <Button
                    disabled={attendanceMutation.isPending}
                    onClick={() => {
                      setAttendanceActionError("")
                      attendanceMutation.mutate(attendanceIntent)
                    }}
                  >
                    {attendanceMutation.isPending
                      ? "Recording attendance…"
                      : "Check out"}
                  </Button>
                )}
              </div>
            ) : attendanceClosed ? (
              <p className="text-sm text-muted-foreground">
                Check-in is closed. Ask the event coordinator for help if your
                attendance is missing.
              </p>
            ) : attendanceOpensLater ? (
              <p className="text-sm text-muted-foreground">
                Attendance scanning opens at{" "}
                {formatEventDate(attendanceOpensAt, event.timezone_name)}. Use
                the check-in QR code first, then scan the check-out code before
                you leave.
              </p>
            ) : isCheckoutQr ? (
              <p className="text-sm text-muted-foreground">
                Use the check-in QR code for this session first. Then scan the
                check-out code before you leave.
              </p>
            ) : attendanceIntent ? (
              <>
                <p className="text-sm text-muted-foreground">
                  Scanning opened this event. Tap below to record your
                  attendance for this session.
                </p>
                {attendanceActionError && (
                  <p role="alert" className="text-sm text-destructive">
                    {attendanceActionError}
                  </p>
                )}
                <Button
                  disabled={
                    attendanceMutation.isPending ||
                    attendanceStatusQuery.isPending ||
                    event.current_user_registration_status !== "REGISTERED"
                  }
                  onClick={() => {
                    setAttendanceActionError("")
                    attendanceMutation.mutate(attendanceIntent)
                  }}
                >
                  {attendanceMutation.isPending
                    ? "Recording attendance…"
                    : "Check in"}
                </Button>
              </>
            ) : null}
          </CardContent>
        </Card>
      )}

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.7fr)_minmax(280px,1fr)]">
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>About this event</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {event.description ? (
                <div
                  className="text-sm break-words whitespace-pre-wrap [&_a]:text-primary [&_a]:underline [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
                  dangerouslySetInnerHTML={{ __html: event.description }}
                />
              ) : null}
              <div className="text-sm">
                <p className="font-medium">Event type</p>
                <p className="text-muted-foreground">{event.event_type_name}</p>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Volunteer requirements</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div>
                <p className="text-xs text-muted-foreground">Age requirement</p>
                <p className="mt-1 text-sm">
                  {event.min_age === null && event.max_age === null
                    ? "No age restriction"
                    : `${event.min_age ?? "No minimum"}-${event.max_age ?? "No maximum"} years`}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">
                  Gender eligibility
                </p>
                <p className="mt-1 text-sm">
                  {
                    {
                      ALL: "All genders",
                      FEMALE: "Female",
                      MALE: "Male",
                      OTHER: "Other",
                      PREFER_NOT_TO_SAY: "Prefer not to say",
                    }[event.allowed_gender]
                  }
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">
                  Organization / Institution eligibility
                </p>
                <p className="mt-1 text-sm">
                  {event.visibility_scope === "ALL_VOLUNTEERS"
                    ? "All registered VMIS volunteers"
                    : [
                        ...event.audience_organizations,
                        ...event.audience_dzongkhags,
                      ]
                        .map((item) => item.name)
                        .join(", ")}
                </p>
              </div>
              {event.required_skills.length > 0 && (
                <div className="min-w-0">
                  <p className="text-xs text-muted-foreground">
                    Required skills
                  </p>
                  <div className="mt-1 min-w-0">
                    <CatalogBadges items={event.required_skills} />
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Schedule &amp; location</CardTitle>
              <CardDescription>
                Event timing, volunteer hours and meeting point.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="text-xs text-muted-foreground">Starts</p>
                  <p className="mt-1 text-sm">
                    {formatEventDate(event.start_at, event.timezone_name)}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Ends</p>
                  <p className="mt-1 text-sm">
                    {formatEventDate(event.end_at, event.timezone_name)}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">
                    Volunteer hours
                  </p>
                  <p className="mt-1 text-sm">
                    {event.service_hours !== null
                      ? `${event.service_hours} hours`
                      : "Not set"}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Format</p>
                  <p className="mt-1 text-sm">
                    {event.participation_format === "IN_PERSON"
                      ? "In person"
                      : event.participation_format === "VIRTUAL"
                        ? "Virtual"
                        : "Hybrid"}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Time zone</p>
                  <p className="mt-1 text-sm">{event.timezone_name}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">
                    Venue or meeting point
                  </p>
                  <div className="mt-1 flex items-start gap-1 text-sm">
                    <MapPin className="size-4" />
                    {event.venue_name ? (
                      <div
                        className="min-w-0 break-words whitespace-pre-wrap [&_a]:text-primary [&_a]:underline [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
                        dangerouslySetInnerHTML={{ __html: event.venue_name }}
                      />
                    ) : event.participation_format === "VIRTUAL" ? (
                      "Online"
                    ) : (
                      "Not provided"
                    )}
                  </div>
                </div>
                {event.participation_format !== "IN_PERSON" &&
                  event.meeting_platform && (
                    <div className="sm:col-span-2">
                      <p className="text-xs text-muted-foreground">
                        Online meeting
                      </p>
                      <p className="mt-1 text-sm">
                        {meetingPreview?.platform === "GOOGLE_MEET"
                          ? "Google Meet"
                          : meetingPreview?.platform === "ZOOM"
                            ? "Zoom"
                            : meetingPreview?.platformName ||
                              event.meeting_platform_name ||
                              "Online meeting"}
                      </p>
                      {event.meeting_link ? (
                        <div className="mt-3 w-full overflow-hidden rounded-lg border bg-card">
                          <div className="flex items-center gap-3 p-3">
                            <div className="flex size-12 shrink-0 items-center justify-center rounded-md bg-primary/10 text-sm font-semibold text-primary">
                              {meetingPreview?.platform === "GOOGLE_MEET"
                                ? "M"
                                : meetingPreview?.platform === "ZOOM"
                                  ? "Z"
                                  : "↗"}
                            </div>
                            <div className="min-w-0">
                              <p className="font-medium">
                                {meetingPreview?.platform === "GOOGLE_MEET"
                                  ? "Meet"
                                  : meetingPreview?.platform === "ZOOM"
                                    ? "Zoom Meetings"
                                    : meetingPreview?.platformName ||
                                      "Online meeting"}
                              </p>
                              <p className="text-sm text-muted-foreground">
                                Join this event online
                              </p>
                              <p className="truncate text-sm text-muted-foreground">
                                {meetingPreview?.domain || "Meeting link"}
                              </p>
                            </div>
                          </div>
                          <div className="flex flex-wrap items-center justify-between gap-3 border-t bg-muted/30 p-3">
                            <p className="min-w-0 text-sm font-medium">
                              {event.title}
                            </p>
                            <Button
                              size="sm"
                              nativeButton={false}
                              render={
                                <a
                                  href={event.meeting_link}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                />
                              }
                            >
                              Join meeting
                            </Button>
                          </div>
                        </div>
                      ) : event.current_user_registration_status !==
                        "REGISTERED" ? (
                        <p className="mt-1 text-sm text-muted-foreground">
                          Register to see the meeting link.
                        </p>
                      ) : null}
                    </div>
                  )}
              </div>
              <p className="rounded-lg bg-orange-50 p-3 text-sm dark:bg-orange-950/20">
                {event.service_hours !== null
                  ? `This event credits ${event.service_hours} volunteer hours when the coordinator confirms your attendance as Present.`
                  : "The organizer has not set the volunteer hours for this event yet."}
              </p>
            </CardContent>
          </Card>
          {(event.focus_areas.length > 0 ||
            event.sdgs.length > 0 ||
            event.gnh_pillars.length > 0) && (
            <Card>
              <CardHeader>
                <CardTitle>Impact alignment</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {event.sdgs.length > 0 && (
                  <div>
                    <p className="mb-2 text-xs text-muted-foreground">
                      Sustainable Development Goals
                    </p>
                    <CatalogBadges items={event.sdgs} />
                  </div>
                )}
                {event.gnh_pillars.length > 0 && (
                  <div>
                    <p className="mb-2 text-xs text-muted-foreground">
                      Gross National Happiness pillars
                    </p>
                    <CatalogBadges items={event.gnh_pillars} />
                  </div>
                )}
                {event.focus_areas.length > 0 && (
                  <div>
                    <p className="mb-2 text-xs text-muted-foreground">
                      Focus areas
                    </p>
                    <CatalogBadges items={event.focus_areas} />
                  </div>
                )}
              </CardContent>
            </Card>
          )}
          {event.attachments.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <FileText className="size-4" />
                  Attachments
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="space-y-2">
                  {event.attachments.map((file) => (
                    <li
                      key={file.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-md border p-3 text-sm"
                    >
                      <span className="min-w-0 break-all">
                        {file.original_filename}{" "}
                        <span className="text-muted-foreground">
                          ({Math.ceil((file.size_bytes ?? 0) / 1024)} KB)
                        </span>
                      </span>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={downloadingAttachmentId === file.id}
                        onClick={() => void downloadAttachment(file.id)}
                        className="gap-2"
                      >
                        <Download className="size-4" />
                        {downloadingAttachmentId === file.id
                          ? "Preparing..."
                          : "Download"}
                      </Button>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}
        </div>

        {/* Registration leads on narrow screens instead of following every
            detail section. */}
        <aside className="space-y-4 max-lg:order-first lg:sticky lg:top-5">
          <Card>
            <CardHeader>
              <CardTitle>
                {canViewFeedback ? "Your participation" : "Join this event"}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <ParticipantAvatars
                count={event.registered_count}
                urls={event.participant_avatar_urls}
              />
              {canViewFeedback ? (
                <div
                  id="participation-feedback"
                  className="scroll-mt-20 space-y-3"
                >
                  <div className="space-y-1">
                    <p className="font-medium">
                      {event.current_user_feedback
                        ? "Feedback submitted"
                        : "Attendance confirmed"}
                    </p>
                    {!event.current_user_feedback && (
                      <p className="text-sm text-muted-foreground">
                        Share what worked and what the organizers could improve.
                      </p>
                    )}
                  </div>
                  <Link
                    className={buttonVariants({
                      variant: event.current_user_feedback
                        ? "outline"
                        : "default",
                    })}
                    href={volunteerEventFeedbackPath(eventId)}
                  >
                    {event.current_user_feedback
                      ? "View submitted feedback"
                      : "Give feedback"}
                  </Link>
                </div>
              ) : registered ? (
                <>
                  <div>
                    <p className="font-medium">Registration confirmed</p>
                    <p className="text-sm text-muted-foreground">
                      {event.current_user_attendance_status === "ABSENT"
                        ? "Attendance was marked absent."
                        : event.current_user_attendance_review_required
                          ? "Your attendance is awaiting coordinator review."
                          : "Check in with the coordinator when you arrive."}
                    </p>
                  </div>
                  {canWithdraw && (
                    <Button
                      variant="destructive"
                      className="w-full"
                      disabled={registrationMutation.isPending}
                      onClick={() => setWithdrawDialogOpen(true)}
                    >
                      Withdraw
                    </Button>
                  )}
                </>
              ) : waitlisted ? (
                <>
                  <div className="space-y-2 rounded-lg border bg-muted/30 p-3">
                    <StatusBadge>Waitlisted</StatusBadge>
                    <p className="font-medium">You’re on the waitlist</p>
                    <p className="text-sm text-muted-foreground">
                      We’ll let you know when your place in this event is
                      confirmed.
                    </p>
                  </div>
                  {canWithdraw && (
                    <Button
                      variant="destructive"
                      className="w-full"
                      disabled={registrationMutation.isPending}
                      onClick={() =>
                        registrationMutation.mutate({
                          action: "LEAVE_WAITLIST",
                        })
                      }
                    >
                      Leave waitlist
                    </Button>
                  )}
                </>
              ) : (
                <>
                  <div className="flex items-center justify-between border-b pb-3">
                    <span className="font-medium">
                      {spotsLeft === null
                        ? "Registration open"
                        : `${spotsLeft} spots available`}
                    </span>
                    {(event.capacity !== null ||
                      event.registered_count === 0) && (
                      <span className="text-xs text-muted-foreground">
                        {event.registered_count === 0 && "0 registered"}
                        {event.capacity !== null &&
                          `${event.registered_count === 0 ? " · " : ""}${event.capacity} total places`}
                      </span>
                    )}
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground">
                      Registration closes
                    </p>
                    <p className="mt-1 text-sm text-foreground">
                      {formatEventDate(
                        event.registration_closes_at,
                        event.timezone_name
                      )}
                    </p>
                    <div className="mt-3 text-center">
                      <p className="text-sm font-semibold text-primary">
                        Registration countdown
                      </p>
                      {countdown ? (
                        <>
                          <div
                            className="mt-1 grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-1"
                            role="timer"
                            aria-label={
                              countdown.days +
                              " days, " +
                              countdown.hours +
                              " hours, " +
                              countdown.minutes +
                              " minutes, " +
                              countdown.seconds +
                              " seconds until registration closes"
                            }
                          >
                            <span className="text-3xl leading-none font-normal tracking-tight tabular-nums sm:text-4xl">
                              {countdown.days}
                            </span>
                            <span className="text-2xl leading-none text-muted-foreground sm:text-3xl">
                              :
                            </span>
                            <span className="text-3xl leading-none font-normal tracking-tight tabular-nums sm:text-4xl">
                              {String(countdown.hours).padStart(2, "0")}
                            </span>
                            <span className="text-2xl leading-none text-muted-foreground sm:text-3xl">
                              :
                            </span>
                            <span className="text-3xl leading-none font-normal tracking-tight tabular-nums sm:text-4xl">
                              {String(countdown.minutes).padStart(2, "0")}
                            </span>
                            <span className="text-2xl leading-none text-muted-foreground sm:text-3xl">
                              :
                            </span>
                            <span className="text-3xl leading-none font-normal tracking-tight text-destructive tabular-nums sm:text-4xl">
                              {String(countdown.seconds).padStart(2, "0")}
                            </span>
                          </div>
                          <div className="mt-1 grid grid-cols-4 text-[0.65rem] tracking-wide text-muted-foreground uppercase sm:text-xs">
                            <span>Days</span>
                            <span>Hours</span>
                            <span>Minutes</span>
                            <span>Seconds</span>
                          </div>
                        </>
                      ) : (
                        <p className="mt-1 text-sm text-muted-foreground">
                          Registration has closed
                        </p>
                      )}
                    </div>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground">
                      Volunteer compensation
                    </p>
                    <p className="mt-1 text-sm">
                      {event.allowance_provided &&
                      event.allowance_amount !== null
                        ? `Nu. ${Number(event.allowance_amount).toLocaleString()} ${event.allowance_payment_basis === "PER_DAY" ? "per day" : event.allowance_payment_basis === "PER_HOUR" ? "per hour" : ""}`
                        : "Unpaid"}
                    </p>
                  </div>
                  {event.current_user_registration_status === "CANCELLED" && (
                    <div className="space-y-2 rounded-lg border bg-muted/30 p-3">
                      <StatusBadge>Withdrawn</StatusBadge>
                      <p className="text-sm text-muted-foreground">
                        You withdrew from this event
                        {event.current_user_withdrawn_at
                          ? ` on ${formatEventDate(event.current_user_withdrawn_at, event.timezone_name)}`
                          : ""}
                        .
                      </p>
                      <p className="text-sm font-medium">Your reason</p>
                      <p className="max-h-40 overflow-y-auto text-sm break-words whitespace-pre-wrap">
                        {event.current_user_withdrawal_reason ||
                          "No reason recorded."}
                      </p>
                    </div>
                  )}
                  {registrationOpen && event.current_user_on_event_team && (
                    <p className="rounded-lg bg-muted p-3 text-sm text-muted-foreground">
                      You help run this event, so you can&apos;t register as a
                      participant.
                    </p>
                  )}
                  {registrationOpen &&
                    !event.current_user_on_event_team &&
                    event.current_user_audience_matches &&
                    !access.isLoading &&
                    !access.isError &&
                    !access.can("registrations.create") && (
                      <div className="space-y-2 rounded-lg bg-muted p-3">
                        <p className="text-sm text-muted-foreground">
                          Your account doesn&apos;t have permission to register
                          for events.
                        </p>
                        {onboarding.data?.volunteer
                          .eligible_for_participation === false && (
                          <Button
                            variant="outline"
                            onClick={() => setRequirementsOpen(true)}
                          >
                            View participation requirements
                          </Button>
                        )}
                      </div>
                    )}
                  {access.can("registrations.create") &&
                    registrationOpen &&
                    !event.current_user_on_event_team &&
                    event.current_user_audience_matches && (
                      <Button
                        className="w-full"
                        disabled={registrationMutation.isPending}
                        onClick={async () => {
                          const result = await onboarding.refetch()
                          if (!result.data) {
                            toast.error(
                              "Could not check your participation requirements. Please try again."
                            )
                            return
                          }
                          if (
                            !result.data.volunteer.eligible_for_participation
                          ) {
                            setRequirementsOpen(true)
                            return
                          }
                          registrationMutation.mutate({
                            action: spotsLeft === 0 ? "WAITLIST" : "REGISTER",
                          })
                        }}
                      >
                        {spotsLeft === 0
                          ? "Join waitlist"
                          : event.current_user_registration_status ===
                              "CANCELLED"
                            ? "Register again"
                            : "Register for event"}
                      </Button>
                    )}
                  {registrationOpen && !event.current_user_audience_matches && (
                    <p className="rounded-lg bg-muted p-3 text-sm text-muted-foreground">
                      Registration is limited to the selected audience for this
                      event.
                    </p>
                  )}
                  {!registrationOpen && (
                    <p className="rounded-lg bg-muted p-3 text-sm text-muted-foreground">
                      Registration is closed for this event.
                    </p>
                  )}
                </>
              )}
              {event.start_at && (
                <div>
                  <p className="text-xs text-muted-foreground">
                    Withdrawal deadline
                  </p>
                  <p className="mt-1 text-sm">
                    Before{" "}
                    {formatEventDate(event.start_at, event.timezone_name)}
                  </p>
                </div>
              )}
            </CardContent>
          </Card>
          {canGetCertificate && (
            <Card id="event-certificate" className="scroll-mt-5">
              <CardHeader>
                <CardTitle>Event certificate</CardTitle>
                <CardDescription>
                  Your participation certificate is ready to preview or
                  download.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {certificateError && (
                  <p
                    role={certificateNotIssued ? "status" : "alert"}
                    className={
                      certificateNotIssued
                        ? "text-sm text-muted-foreground"
                        : "text-sm text-destructive"
                    }
                  >
                    {certificateError}
                  </p>
                )}
                <Dialog
                  open={certificatePreviewOpen}
                  onOpenChange={setCertificatePreviewOpen}
                >
                  <div className="flex flex-wrap gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="icon"
                      aria-label="Preview certificate"
                      title="Preview certificate"
                      disabled={certificateLoading}
                      onClick={() => void showCertificate()}
                    >
                      <Eye aria-hidden="true" className="size-4" />
                    </Button>
                    <Button
                      type="button"
                      disabled={certificateDownloading}
                      onClick={() => void downloadCertificate()}
                    >
                      <Download className="mr-2 size-4" />
                      {certificateDownloading
                        ? "Preparing certificate..."
                        : "Download certificate"}
                    </Button>
                  </div>
                  {certificate && certificatePreviewUrl && (
                    <DialogContent className="flex h-[calc(100svh-2rem)] max-h-[1120px] w-[min(96vw,1300px)] max-w-none min-w-0 flex-col gap-0 overflow-hidden p-0 sm:max-w-none">
                      <DialogHeader className="shrink-0 border-b p-4 pr-12">
                        <DialogTitle>Certificate preview</DialogTitle>
                        <DialogDescription>
                          Certificate ID {certificate.certificate_code}
                        </DialogDescription>
                      </DialogHeader>
                      <div className="[container-type:size] flex min-h-0 flex-1 items-center justify-center overflow-hidden p-6">
                        <div
                          className="@container/certificate w-full min-w-0"
                          style={{
                            width: "min(100cqw, calc(100cqh * 297 / 210))",
                          }}
                        >
                          <iframe
                            title="Certificate PDF preview"
                            src={certificatePreviewUrl}
                            className="block w-full border-0"
                            style={{
                              aspectRatio: "297 / 210",
                            }}
                          />
                        </div>
                      </div>
                    </DialogContent>
                  )}
                </Dialog>
              </CardContent>
            </Card>
          )}
        </aside>
      </div>
      <AlertDialog
        open={withdrawDialogOpen}
        onOpenChange={(open) => {
          if (!registrationMutation.isPending) setWithdrawDialogOpen(open)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Withdraw from this event?</AlertDialogTitle>
            <AlertDialogDescription>
              Your place will be released. Please provide a reason for
              withdrawing.
            </AlertDialogDescription>
            <form className="space-y-4" onSubmit={submitWithdrawal}>
              <div className="space-y-2">
                <Label htmlFor="event-withdrawal-reason">
                  Reason for withdrawal *
                </Label>
                <Textarea
                  id="event-withdrawal-reason"
                  value={withdrawalReason}
                  onChange={(change) =>
                    setWithdrawalReason(change.target.value)
                  }
                  placeholder="Tell the organizer why you can no longer attend."
                  rows={4}
                  maxLength={2000}
                  required
                  minLength={3}
                  aria-describedby="event-withdrawal-reason-hint"
                />
                <p
                  id="event-withdrawal-reason-hint"
                  className="text-xs text-muted-foreground"
                >
                  {withdrawalReason.trim().length}/2000 characters (minimum 3)
                </p>
              </div>
              <p role="alert" className="text-sm text-destructive">
                {registrationMutation.isError
                  ? registrationMutation.error.message
                  : ""}
              </p>
              <div className="flex justify-end gap-2">
                <AlertDialogCancel
                  render={
                    <Button
                      type="button"
                      variant="outline"
                      disabled={registrationMutation.isPending}
                      onClick={() => setWithdrawDialogOpen(false)}
                    />
                  }
                >
                  Keep registration
                </AlertDialogCancel>
                <Button
                  type="submit"
                  variant="destructive"
                  disabled={
                    registrationMutation.isPending ||
                    withdrawalReason.trim().length < 3
                  }
                >
                  {registrationMutation.isPending
                    ? "Withdrawing..."
                    : "Confirm withdrawal"}
                </Button>
              </div>
            </form>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
