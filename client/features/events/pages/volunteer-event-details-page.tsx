"use client"

import { EventBannerBackground } from "@/features/events/components/event-banner-background"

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
  Share2,
  UserRound,
} from "lucide-react"
import { toast } from "sonner"
import { ApiError } from "@/lib/api/http"

import { PageTitle } from "@/components/page-title"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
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
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { Progress } from "@/components/ui/progress"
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
  submitEventFeedback,
  type EventAttendanceScanResult,
} from "@/features/events/api/events-api"
import {
  invalidateEventParticipation,
  useVolunteerEventDetail,
} from "@/features/events/hooks/use-events"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { validateDownloadUrl } from "@/features/management/lib/workflow"
import type { EventCatalogItem } from "@/features/events/api/events-api"
import { formatEventDate } from "@/features/events/lib/event-time"
import { getMeetingLinkDetails } from "@/features/events/lib/meeting-link"
import {
  decodeAttendanceQrToken,
  type AttendanceQrIntent,
} from "@/features/events/lib/attendance-qr"
import {
  EVENT_FEEDBACK_WORD_LIMITS,
  feedbackWordCount,
} from "@/features/events/lib/event-feedback"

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

function hasFeedbackAnswer(value: unknown) {
  return (
    value !== undefined &&
    value !== null &&
    value !== "" &&
    (!Array.isArray(value) || value.length > 0)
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
  const access = usePermissions()
  const onboarding = useMyOnboarding()
  const [requirementsOpen, setRequirementsOpen] = useState(false)
  const queryClient = useQueryClient()
  const user = useCurrentUser()
  const query = useVolunteerEventDetail(eventId)
  const event = query.data
  const [clockNow, setClockNow] = useState(() => Date.now())
  useEffect(() => {
    if (!event?.registration_closes_at) return
    const interval = window.setInterval(() => setClockNow(Date.now()), 1000)
    return () => window.clearInterval(interval)
  }, [event?.registration_closes_at])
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
  const [feedbackDraft, setFeedbackDraft] = useState<string | undefined>()
  const [customFeedbackAnswers, setCustomFeedbackAnswers] = useState<
    Record<string, unknown>
  >({})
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
  const feedbackMutation = useMutation({
    mutationFn: (submission: Parameters<typeof submitEventFeedback>[1]) =>
      submitEventFeedback(eventId, submission),
    onSuccess: async () => {
      toast.success("Your feedback was saved.")
      await queryClient.invalidateQueries({
        queryKey: eventKeys.volunteerDetail(
          eventId,
          user.data?.id ?? "signed-out"
        ),
      })
      await queryClient.invalidateQueries({
        queryKey: eventKeys.myFeedback(user.data?.id ?? "signed-out", 1),
      })
    },
    onError: (error: Error) => toast.error(error.message),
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
    access.can("registrations.create") &&
    participated &&
    completed &&
    !event.current_user_attendance_review_required
  const canGetCertificate =
    event.certificate_release_enabled &&
    registered &&
    (participated || event.current_user_has_certificate) &&
    completed &&
    event.cancelled_at === null
  const canViewFeedback =
    canGiveFeedback || event.current_user_feedback !== null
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
  const attendanceStatus = attendanceScanResult ?? attendanceStatusQuery.data
  const checkedInAt = attendanceStatus?.check_in_at ?? null
  const checkedOutAt = attendanceStatus?.check_out_at ?? null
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
  const feedbackValue =
    feedbackDraft ?? event.current_user_feedback?.content ?? ""
  const feedbackQuestions = event.feedback_questions ?? []
  const requiredFeedbackQuestions = feedbackQuestions.filter(
    (question) => question.required
  )
  const answeredRequiredFeedbackCount = requiredFeedbackQuestions.filter(
    (question) => hasFeedbackAnswer(customFeedbackAnswers[question.id])
  ).length

  function saveFeedback(formEvent: FormEvent<HTMLFormElement>) {
    formEvent.preventDefault()
    const content = feedbackValue.trim()
    if (
      feedbackWordCount(content) > EVENT_FEEDBACK_WORD_LIMITS.additionalComment
    ) {
      toast.error("Additional comments must be 300 words or fewer.")
      return
    }
    const questions = event?.feedback_questions ?? []
    const unansweredRequired = questions.find((question) => {
      const answer = customFeedbackAnswers[question.id]
      return (
        question.required &&
        (answer === undefined ||
          answer === null ||
          answer === "" ||
          (Array.isArray(answer) && answer.length === 0))
      )
    })
    if (unansweredRequired) {
      toast.error(`Answer "${unansweredRequired.prompt}" before submitting.`)
      return
    }
    feedbackMutation.mutate({
      content: content || null,
      custom_answers: customFeedbackAnswers,
    })
  }

  function submitWithdrawal(formEvent: FormEvent<HTMLFormElement>) {
    formEvent.preventDefault()
    const reason = withdrawalReason.trim()
    if (reason.length < 3) {
      toast.error("Please provide a reason of at least 3 characters.")
      return
    }
    registrationMutation.mutate({ action: "WITHDRAW", reason })
  }

  async function shareEvent() {
    if (!event) return
    const url = window.location.href
    try {
      if (navigator.share) {
        await navigator.share({
          title: event.title,
          text: `View ${event.title} on VMIS`,
          url,
        })
      } else {
        await navigator.clipboard.writeText(url)
        toast.success("Event link copied.")
      }
    } catch (error) {
      if (error instanceof Error && error.name === "AbortError") return
      toast.error("Could not share the event link.")
    }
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
          "Your attendance is confirmed, but the event organizer hasn’t issued your certificate yet. Certificates are issued after your service hours are verified."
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
      link.download = `${safeEventTitle}-certificate.pdf`
      document.body.append(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        setCertificateNotIssued(true)
        setCertificateError(
          "Your attendance is confirmed, but the event organizer hasn’t issued your certificate yet. Certificates are issued after your service hours are verified."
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
        className="relative h-48 overflow-hidden rounded-xl border"
      >
        <EventBannerBackground imageUrl={bannerQuery.data?.download_url} />
      </section>

      <Card>
        <CardContent className="flex flex-wrap items-start justify-between gap-4 p-5 sm:p-6">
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
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="mt-3 gap-2"
            onClick={() => void shareEvent()}
          >
            <Share2 className="size-4" />
            Share event
          </Button>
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
                      : attendanceIntent?.action === "CHECK_IN"
                        ? "Check in to this event"
                        : "Check out from this event"}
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
                  <p className="text-muted-foreground">
                    Remember to check out before you leave.
                  </p>
                </div>
                {attendanceActionError && (
                  <p role="alert" className="text-sm text-destructive">
                    {attendanceActionError}
                  </p>
                )}
                {attendanceIntent?.action === "CHECK_OUT" && (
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
            ) : attendanceIntent?.action === "CHECK_OUT" ? (
              <p className="text-sm text-muted-foreground">
                Check in first, then scan the check-out code when you leave.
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

        <aside className="space-y-4 lg:sticky lg:top-5">
          <Card>
            <CardHeader>
              <CardTitle>
                {canGiveFeedback ? "Your participation" : "Join this event"}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <ParticipantAvatars
                count={event.registered_count}
                urls={event.participant_avatar_urls}
              />
              {canGiveFeedback ? (
                <div>
                  <p className="font-medium">
                    {event.current_user_feedback
                      ? "Feedback submitted"
                      : "Attendance confirmed"}
                  </p>
                  <p className="text-sm text-muted-foreground">
                    {event.current_user_feedback
                      ? "Your response is shown below."
                      : "Your attendance is confirmed. Share your experience below."}
                  </p>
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
                  {access.can("registrations.create") &&
                    registrationOpen &&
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
                  The event organizer can issue your certificate after your
                  attendance and service hours are verified.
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
                          A4 {certificate.orientation.toLowerCase()} / Your
                          certificate
                        </DialogDescription>
                      </DialogHeader>
                      <div className="[container-type:size] flex min-h-0 flex-1 items-center justify-center overflow-hidden p-6">
                        <div
                          className="@container/certificate w-full min-w-0"
                          style={{
                            width: `min(100cqw, calc(100cqh * ${certificate.orientation === "LANDSCAPE" ? "297 / 210" : "210 / 297"}))`,
                          }}
                        >
                          <iframe
                            title="Certificate PDF preview"
                            src={certificatePreviewUrl}
                            className="block w-full border-0"
                            style={{
                              aspectRatio:
                                certificate.orientation === "LANDSCAPE"
                                  ? "297 / 210"
                                  : "210 / 297",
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
      {canViewFeedback && (
        <section
          id="participation-feedback"
          aria-labelledby="participation-feedback-title"
          className="mx-auto w-full max-w-[900px] scroll-mt-5 space-y-5"
        >
          <div className="space-y-1">
            <h2
              id="participation-feedback-title"
              className="text-xl font-semibold"
            >
              {event.current_user_feedback
                ? "Your submitted feedback"
                : "Event feedback"}
            </h2>
            <p className="text-sm text-muted-foreground">
              Your response is visible to event administrators.
            </p>
          </div>
          {event.current_user_feedback ? (
            <Card>
              <CardContent>
                <Accordion>
                  <AccordionItem value="submitted-answers" className="border-0">
                    <AccordionTrigger className="py-0">
                      View submitted answers
                    </AccordionTrigger>
                    <AccordionContent className="pt-4 pb-0">
                      <div className="space-y-4">
                        {(event.feedback_questions ?? []).length > 0 && (
                          <div className="space-y-3">
                            {(event.feedback_questions ?? []).map(
                              (question) => {
                                const answer =
                                  event.current_user_feedback?.custom_answers?.[
                                    question.id
                                  ]
                                return (
                                  <div
                                    key={question.id}
                                    className="rounded-lg border bg-card p-5"
                                  >
                                    <p className="text-sm font-medium">
                                      {question.prompt}
                                    </p>
                                    <p className="mt-1 text-sm text-muted-foreground">
                                      {Array.isArray(answer)
                                        ? answer.join(", ")
                                        : typeof answer === "boolean"
                                          ? answer
                                            ? "Yes"
                                            : "No"
                                          : answer === undefined
                                            ? "No answer"
                                            : question.response_type ===
                                                "RATING"
                                              ? `${String(answer)}/${question.rating_max}`
                                              : String(answer)}
                                    </p>
                                  </div>
                                )
                              }
                            )}
                          </div>
                        )}
                        {event.current_user_feedback.content ? (
                          <div className="rounded-lg bg-muted p-4 text-sm whitespace-pre-wrap">
                            {event.current_user_feedback.content}
                          </div>
                        ) : (
                          <p className="text-sm text-muted-foreground">
                            No additional comment provided.
                          </p>
                        )}
                        <p className="text-xs text-muted-foreground">
                          Last submitted{" "}
                          {formatEventDate(
                            event.current_user_feedback.submitted_at,
                            event.timezone_name
                          )}
                        </p>
                      </div>
                    </AccordionContent>
                  </AccordionItem>
                </Accordion>
              </CardContent>
            </Card>
          ) : (
            <form className="space-y-4" onSubmit={saveFeedback}>
              {requiredFeedbackQuestions.length > 0 && (
                <div className="space-y-2">
                  <p className="text-sm text-muted-foreground">
                    {answeredRequiredFeedbackCount} of{" "}
                    {requiredFeedbackQuestions.length} required questions
                    answered
                  </p>
                  <Progress
                    value={
                      (answeredRequiredFeedbackCount /
                        requiredFeedbackQuestions.length) *
                      100
                    }
                    aria-label="Required feedback questions answered"
                  />
                </div>
              )}
              <div className="min-w-0 space-y-4">
                {feedbackQuestions.map((question, index) => {
                  const value = customFeedbackAnswers[question.id]
                  return (
                    <Card key={question.id}>
                      <CardContent className="px-5 py-1 sm:px-6 sm:py-2">
                        <fieldset className="w-full min-w-0 space-y-4">
                          <legend className="w-full max-w-full [overflow-wrap:anywhere]">
                            <span className="block text-xs text-muted-foreground">
                              Question {index + 1}
                              {question.required
                                ? " · Required"
                                : " · Optional"}
                            </span>
                            <span
                              id={`event-feedback-question-${question.id}`}
                              className="mt-2 block text-sm leading-6 font-semibold"
                            >
                              {question.prompt}
                            </span>
                          </legend>
                          {question.response_type === "RATING" ? (
                            <RadioGroup
                              aria-label={question.prompt}
                              value={
                                typeof value === "number" ? String(value) : ""
                              }
                              disabled={feedbackMutation.isPending}
                              onValueChange={(rating) =>
                                setCustomFeedbackAnswers((current) => ({
                                  ...current,
                                  [question.id]: Number(rating),
                                }))
                              }
                              className={
                                question.rating_max === 10
                                  ? "mx-auto w-fit grid-cols-5 gap-1 sm:grid-cols-10 sm:gap-2"
                                  : "mx-auto flex w-fit max-w-full flex-wrap justify-center gap-1 sm:gap-2"
                              }
                            >
                              {Array.from(
                                { length: question.rating_max },
                                (_, index) => index + 1
                              ).map((rating) => (
                                <Label
                                  key={rating}
                                  className="flex min-h-12 w-9 cursor-pointer flex-col items-center justify-center gap-2 text-sm font-normal text-muted-foreground has-[[data-checked]]:font-medium has-[[data-checked]]:text-foreground has-[[data-disabled]]:cursor-not-allowed has-[[data-disabled]]:opacity-50 sm:w-11"
                                >
                                  <span aria-hidden="true">{rating}</span>
                                  <RadioGroupItem
                                    value={String(rating)}
                                    aria-label={`${rating} out of ${question.rating_max}`}
                                  />
                                </Label>
                              ))}
                            </RadioGroup>
                          ) : question.response_type === "YES_NO" ? (
                            <RadioGroup
                              aria-label={question.prompt}
                              value={
                                typeof value === "boolean" ? String(value) : ""
                              }
                              onValueChange={(choice) =>
                                setCustomFeedbackAnswers((current) => ({
                                  ...current,
                                  [question.id]: choice === "true",
                                }))
                              }
                              className="flex flex-wrap gap-x-4 gap-y-2"
                            >
                              {[true, false].map((choice) => (
                                <label
                                  key={String(choice)}
                                  className="inline-flex items-center gap-2 text-sm"
                                >
                                  <RadioGroupItem value={String(choice)} />
                                  {choice ? "Yes" : "No"}
                                </label>
                              ))}
                            </RadioGroup>
                          ) : question.response_type === "SINGLE_CHOICE" ? (
                            <RadioGroup
                              aria-label={question.prompt}
                              value={typeof value === "string" ? value : ""}
                              onValueChange={(choice) =>
                                setCustomFeedbackAnswers((current) => ({
                                  ...current,
                                  [question.id]: choice,
                                }))
                              }
                              className="grid min-w-0 gap-2"
                            >
                              {question.options.map((option) => (
                                <label
                                  key={option}
                                  className="flex min-w-0 items-center gap-3 rounded-md px-2 py-2 text-sm [overflow-wrap:anywhere] hover:bg-muted/40"
                                >
                                  <RadioGroupItem
                                    value={option}
                                    className="mt-0.5"
                                  />
                                  <span className="min-w-0">{option}</span>
                                </label>
                              ))}
                            </RadioGroup>
                          ) : question.response_type === "MULTIPLE_CHOICE" ? (
                            <div className="grid min-w-0 gap-2">
                              {question.options.map((option) => {
                                const selected =
                                  Array.isArray(value) && value.includes(option)
                                return (
                                  <label
                                    key={option}
                                    className="flex min-w-0 items-center gap-3 rounded-md px-2 py-2 text-sm hover:bg-muted/40"
                                  >
                                    <Checkbox
                                      className="mt-0.5 shrink-0"
                                      checked={selected}
                                      onCheckedChange={(checked) =>
                                        setCustomFeedbackAnswers((current) => {
                                          const previous = Array.isArray(
                                            current[question.id]
                                          )
                                            ? (current[question.id] as string[])
                                            : []
                                          return {
                                            ...current,
                                            [question.id]:
                                              checked === true
                                                ? [...previous, option]
                                                : previous.filter(
                                                    (item) => item !== option
                                                  ),
                                          }
                                        })
                                      }
                                    />
                                    <span className="min-w-0 [overflow-wrap:anywhere] break-words">
                                      {option}
                                    </span>
                                  </label>
                                )
                              })}
                            </div>
                          ) : question.response_type === "SHORT_TEXT" ? (
                            <div className="space-y-1">
                              <Input
                                value={typeof value === "string" ? value : ""}
                                maxLength={8000}
                                placeholder="Your answer"
                                aria-labelledby={`event-feedback-question-${question.id}`}
                                onChange={(change) => {
                                  if (
                                    feedbackWordCount(change.target.value) <=
                                    EVENT_FEEDBACK_WORD_LIMITS.shortAnswer
                                  ) {
                                    setCustomFeedbackAnswers((current) => ({
                                      ...current,
                                      [question.id]: change.target.value,
                                    }))
                                  }
                                }}
                              />
                              <p className="text-right text-xs text-muted-foreground">
                                Word count:{" "}
                                {feedbackWordCount(
                                  typeof value === "string" ? value : ""
                                )}{" "}
                                / {EVENT_FEEDBACK_WORD_LIMITS.shortAnswer} words
                              </p>
                            </div>
                          ) : (
                            <div className="space-y-1">
                              <Textarea
                                value={typeof value === "string" ? value : ""}
                                maxLength={30000}
                                rows={3}
                                placeholder="Your answer"
                                aria-labelledby={`event-feedback-question-${question.id}`}
                                onChange={(change) => {
                                  if (
                                    feedbackWordCount(change.target.value) <=
                                    EVENT_FEEDBACK_WORD_LIMITS.paragraphAnswer
                                  ) {
                                    setCustomFeedbackAnswers((current) => ({
                                      ...current,
                                      [question.id]: change.target.value,
                                    }))
                                  }
                                }}
                              />
                              <p className="text-right text-xs text-muted-foreground">
                                Word count:{" "}
                                {feedbackWordCount(
                                  typeof value === "string" ? value : ""
                                )}{" "}
                                / {EVENT_FEEDBACK_WORD_LIMITS.paragraphAnswer}{" "}
                                words
                              </p>
                            </div>
                          )}
                        </fieldset>
                      </CardContent>
                    </Card>
                  )
                })}
                <Card>
                  <CardContent className="space-y-3 px-5 sm:px-6">
                    <Label htmlFor="volunteer-event-feedback">
                      Additional comment{" "}
                      <span className="text-muted-foreground">(optional)</span>
                    </Label>
                    <Textarea
                      id="volunteer-event-feedback"
                      value={feedbackValue}
                      maxLength={30000}
                      rows={4}
                      placeholder="Share anything else you'd like the organizers to know."
                      onChange={(change) => {
                        if (
                          feedbackWordCount(change.target.value) <=
                          EVENT_FEEDBACK_WORD_LIMITS.additionalComment
                        ) {
                          setFeedbackDraft(change.target.value)
                        }
                      }}
                    />
                    <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
                      <span className="text-xs text-muted-foreground">
                        Word count: {feedbackWordCount(feedbackValue)} /{" "}
                        {EVENT_FEEDBACK_WORD_LIMITS.additionalComment} words
                      </span>
                      <Button
                        type="submit"
                        loading={feedbackMutation.isPending}
                        disabled={(event.feedback_questions ?? []).some(
                          (question) =>
                            question.required &&
                            !hasFeedbackAnswer(
                              customFeedbackAnswers[question.id]
                            )
                        )}
                      >
                        Submit feedback
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              </div>
            </form>
          )}
        </section>
      )}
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
