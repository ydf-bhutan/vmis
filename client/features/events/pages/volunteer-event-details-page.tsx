"use client"

import { StatusBadge } from "@/components/ui/status-badge"

import Link from "next/link"
import { useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  CalendarDays,
  Download,
  Eye,
  FileText,
  MapPin,
  Share2,
  Star,
} from "lucide-react"
import { toast } from "sonner"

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
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { ParticipationNotice } from "@/features/registration/components/participation-notice"
import {
  cancelMyEventRegistration,
  downloadMyEventCertificate,
  eventKeys,
  getEventAttachmentDownloadUrl,
  getMyEventCertificate,
  registerForEvent,
  submitEventFeedback,
} from "@/features/events/api/events-api"
import { useVolunteerEventDetail } from "@/features/events/hooks/use-events"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { validateDownloadUrl } from "@/features/management/lib/workflow"
import type { EventCatalogItem } from "@/features/events/api/events-api"
import { formatEventDate } from "@/features/events/lib/event-time"

const feedbackRatingFields = [
  { key: "overall_rating", label: "Overall experience" },
  { key: "organization_rating", label: "Event planning" },
  { key: "relevance_rating", label: "Relevance of the activities" },
  { key: "safety_rating", label: "Feeling safe and supported" },
] as const
type FeedbackRatingKey = (typeof feedbackRatingFields)[number]["key"]

function CatalogBadges({ items }: { items: EventCatalogItem[] }) {
  return items.length ? (
    <div className="flex flex-wrap gap-2">
      {items.map((item) => (
        <Badge key={item.id} variant="outline">
          {item.name}
        </Badge>
      ))}
    </div>
  ) : (
    <span className="text-sm text-muted-foreground">None selected</span>
  )
}

export function VolunteerEventDetailsPage({ eventId }: { eventId: string }) {
  return (
    <PermissionGate permissions="activities.read">
      <VolunteerEventDetailsContent eventId={eventId} />
    </PermissionGate>
  )
}

function VolunteerEventDetailsContent({ eventId }: { eventId: string }) {
  const access = usePermissions()
  const queryClient = useQueryClient()
  const user = useCurrentUser()
  const query = useVolunteerEventDetail(eventId)
  const event = query.data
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
  const [feedbackRatings, setFeedbackRatings] = useState<
    Record<FeedbackRatingKey, number>
  >({
    overall_rating: 0,
    organization_rating: 0,
    relevance_rating: 0,
    safety_rating: 0,
  })
  const [customFeedbackAnswers, setCustomFeedbackAnswers] = useState<
    Record<string, unknown>
  >({})
  const [certificate, setCertificate] = useState<Awaited<
    ReturnType<typeof getMyEventCertificate>
  > | null>(null)
  const [certificateLoading, setCertificateLoading] = useState(false)
  const [certificateDownloading, setCertificateDownloading] = useState(false)
  const [certificateError, setCertificateError] = useState("")
  const [certificatePreviewOpen, setCertificatePreviewOpen] = useState(false)
  const [downloadingAttachmentId, setDownloadingAttachmentId] = useState<
    string | null
  >(null)
  const [withdrawDialogOpen, setWithdrawDialogOpen] = useState(false)
  const [withdrawalReason, setWithdrawalReason] = useState("")
  const registrationMutation = useMutation({
    mutationFn: async (
      input: { action: "REGISTER" } | { action: "WITHDRAW"; reason: string }
    ) => {
      if (input.action === "REGISTER") await registerForEvent(eventId)
      else await cancelMyEventRegistration(eventId, input.reason)
    },
    onSuccess: async (_result, input) => {
      toast.success(
        input.action === "REGISTER"
          ? "Your registration is confirmed."
          : "You withdrew from the event."
      )
      if (input.action === "WITHDRAW") {
        setWithdrawDialogOpen(false)
        setWithdrawalReason("")
      }
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error: Error) => toast.error(error.message),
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
  if (query.isError || !event)
    return (
      <main className="mx-auto max-w-5xl p-5 sm:p-8">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/volunteer-events" />}
        >
          Back to events
        </Button>
        <p role="alert" className="mt-5 text-destructive">
          {query.error?.message ||
            "This event is unavailable or outside your audience."}
        </p>
      </main>
    )

  const registered = event.current_user_registration_status === "REGISTERED"
  const participated =
    registered && event.current_user_attendance_status === "PRESENT"
  const completed = event.status === "COMPLETED" || event.status === "ARCHIVED"
  const canGiveFeedback =
    access.can("registrations.create") && participated && completed
  const canGetCertificate =
    event.certificate_release_enabled &&
    registered &&
    participated &&
    completed &&
    event.cancelled_at === null
  const canViewFeedback =
    canGiveFeedback || event.current_user_feedback !== null
  const eventStatusLabel =
    participated && completed
      ? "Participated"
      : registered
        ? "Registered"
        : event.current_user_registration_status === "CANCELLED"
          ? "Withdrawn"
          : event.status === "COMPLETED" || event.status === "ARCHIVED"
            ? "Completed"
            : event.status === "FULL"
              ? "Full"
              : "Registration open"
  const registrationOpen =
    event.status === "OPEN" &&
    Boolean(
      event.registration_closes_at &&
      new Date(event.registration_closes_at) >= new Date()
    ) &&
    Boolean(event.start_at && new Date(event.start_at) > new Date())
  const canWithdraw =
    access.can("registrations.cancel") &&
    registered &&
    !participated &&
    (!event.start_at || new Date(event.start_at) > new Date())
  const spotsLeft =
    event.capacity === null
      ? null
      : Math.max(event.capacity - event.registered_count, 0)
  const feedbackValue =
    feedbackDraft ?? event.current_user_feedback?.content ?? ""

  function saveFeedback(formEvent: FormEvent<HTMLFormElement>) {
    formEvent.preventDefault()
    const content = feedbackValue.trim()
    if (feedbackRatingFields.some((field) => !feedbackRatings[field.key])) {
      toast.error("Choose a rating for each question before submitting.")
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
      toast.error(`Answer “${unansweredRequired.prompt}” before submitting.`)
      return
    }
    feedbackMutation.mutate({
      ...feedbackRatings,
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
    if (certificate) {
      setCertificatePreviewOpen(true)
      return
    }
    setCertificateLoading(true)
    setCertificateError("")
    try {
      const data = await getMyEventCertificate(eventId)
      setCertificate(data)
      setCertificatePreviewOpen(true)
    } catch (error) {
      setCertificateError(
        error instanceof Error
          ? error.message
          : "Could not load the certificate."
      )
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
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not download the certificate."
      )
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
        ← Back to events
      </Button>
      <ParticipationNotice />
      <section
        role="img"
        aria-label={`${event.title} event banner`}
        className="relative h-48 overflow-hidden rounded-xl border bg-gradient-to-br from-orange-50 via-amber-100 to-orange-200 bg-cover bg-center"
        style={
          bannerQuery.data?.download_url
            ? {
                backgroundImage: `linear-gradient(90deg, rgba(255,255,255,.94), rgba(255,255,255,.35)), url("${bannerQuery.data.download_url}")`,
              }
            : undefined
        }
      >
        <div className="absolute inset-x-0 bottom-0 h-2/3 bg-gradient-to-r from-orange-600/70 via-orange-400/25 to-transparent [clip-path:polygon(0_20%,24%_42%,52%_100%,78%_35%,100%_0,100%_100%,0_100%)]" />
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
              ) : (
                <p className="text-sm">No description provided.</p>
              )}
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
                    : `${event.min_age ?? "No minimum"}–${event.max_age ?? "No maximum"} years`}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">
                  Gender eligibility
                </p>
                <p className="mt-1 text-sm">
                  {event.allowed_gender === "ALL"
                    ? "All genders"
                    : event.allowed_gender}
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
              <div>
                <p className="text-xs text-muted-foreground">Required skills</p>
                <div className="mt-1">
                  <CatalogBadges items={event.required_skills} />
                </div>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Schedule &amp; location</CardTitle>
              <CardDescription>Event timing and meeting point.</CardDescription>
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
                  <p className="text-xs text-muted-foreground">Format</p>
                  <p className="mt-1 text-sm">
                    {event.participation_format.replaceAll("_", " ")}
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
              </div>
              <p className="rounded-lg bg-orange-50 p-3 text-sm dark:bg-orange-950/20">
                Volunteer hours are added to your portfolio after attendance is
                recorded and verified by the coordinator.
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Impact alignment</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <p className="mb-2 text-xs text-muted-foreground">
                  Sustainable Development Goals
                </p>
                <CatalogBadges items={event.sdgs} />
              </div>
              <div>
                <p className="mb-2 text-xs text-muted-foreground">
                  Gross National Happiness pillars
                </p>
                <CatalogBadges items={event.gnh_pillars} />
              </div>
              <div>
                <p className="mb-2 text-xs text-muted-foreground">
                  Focus areas
                </p>
                <CatalogBadges items={event.focus_areas} />
              </div>
            </CardContent>
          </Card>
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
                          ? "Preparing…"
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
                          ? "Your check-in is awaiting coordinator review because no check-out was recorded."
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
              ) : (
                <>
                  <div className="flex items-center justify-between border-b pb-3">
                    <span className="font-medium">
                      {spotsLeft === null
                        ? "Registration open"
                        : `${spotsLeft} spots available`}
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {event.registered_count} registered
                      {event.capacity === null
                        ? ""
                        : ` · ${event.capacity} total places`}
                    </span>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground">
                      Registration closes
                    </p>
                    <p className="mt-1 text-sm text-primary">
                      {formatEventDate(
                        event.registration_closes_at,
                        event.timezone_name
                      )}
                    </p>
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
                        disabled={
                          registrationMutation.isPending || spotsLeft === 0
                        }
                        onClick={() =>
                          registrationMutation.mutate({ action: "REGISTER" })
                        }
                      >
                        {event.current_user_registration_status === "CANCELLED"
                          ? "Register again"
                          : "Register for event"}
                      </Button>
                    )}
                  {registrationOpen && !event.current_user_audience_matches && (
                    <p className="rounded-lg bg-muted p-3 text-sm text-muted-foreground">
                      Registration is limited to volunteers designated by this
                      event&apos;s Organization / Institution or Dzongkhag. You
                      can still view and save the event.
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
          {canViewFeedback && (
            <Card id="participation-feedback" className="scroll-mt-5">
              <CardHeader>
                <CardTitle>
                  {event.current_user_feedback
                    ? "Your submitted feedback"
                    : "Event feedback"}
                </CardTitle>
                <CardDescription>
                  Your response is visible to event administrators.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {event.current_user_feedback ? (
                  <div className="space-y-4">
                    <div className="grid gap-3 sm:grid-cols-2">
                      {feedbackRatingFields.map((field) => {
                        const value =
                          event.current_user_feedback?.[field.key] ?? null
                        return (
                          <div
                            key={field.key}
                            className="rounded-lg border p-3"
                          >
                            <p className="text-sm text-muted-foreground">
                              {field.label}
                            </p>
                            <div
                              className="mt-1 flex items-center gap-1"
                              aria-label={`${field.label}: ${value === null ? "not rated" : `${value} out of 5`}`}
                            >
                              {Array.from({ length: 5 }, (_, index) => (
                                <Star
                                  key={index}
                                  aria-hidden="true"
                                  className={`size-4 ${value !== null && index < value ? "fill-current text-primary" : "text-muted-foreground/40"}`}
                                />
                              ))}
                              <span className="ml-1 text-sm font-medium">
                                {value === null ? "Not rated" : `${value}/5`}
                              </span>
                            </div>
                          </div>
                        )
                      })}
                    </div>
                    {(event.feedback_questions ?? []).length > 0 && (
                      <div className="space-y-3">
                        {(event.feedback_questions ?? []).map((question) => {
                          const answer =
                            event.current_user_feedback?.custom_answers?.[
                              question.id
                            ]
                          return (
                            <div
                              key={question.id}
                              className="rounded-lg border p-3"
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
                                      : String(answer)}
                              </p>
                            </div>
                          )
                        })}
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
                  </div>
                ) : (
                  <form className="space-y-4" onSubmit={saveFeedback}>
                    <p className="text-sm text-muted-foreground">
                      Rate each item below using stars. One star means poor;
                      five stars means excellent. Your answers are shared with
                      event administrators.
                    </p>
                    <div className="grid min-w-0 gap-2">
                      {feedbackRatingFields.map((field) => (
                        <fieldset
                          key={field.key}
                          className="min-w-0 space-y-2 rounded-lg border p-3"
                        >
                          <legend className="max-w-full text-sm font-medium [overflow-wrap:anywhere]">
                            {field.label}{" "}
                            <span className="text-destructive">*</span>
                          </legend>
                          <div
                            role="radiogroup"
                            aria-label={field.label}
                            className="flex flex-wrap items-center gap-1"
                          >
                            {Array.from(
                              { length: 5 },
                              (_, index) => index + 1
                            ).map((rating) => (
                              <Button
                                key={rating}
                                type="button"
                                variant="ghost"
                                size="icon-sm"
                                role="radio"
                                aria-label={`${rating} of 5 for ${field.label}`}
                                aria-checked={
                                  feedbackRatings[field.key] === rating
                                }
                                onClick={() =>
                                  setFeedbackRatings((current) => ({
                                    ...current,
                                    [field.key]: rating,
                                  }))
                                }
                              >
                                <Star
                                  aria-hidden="true"
                                  className={
                                    feedbackRatings[field.key] >= rating
                                      ? "fill-current text-primary"
                                      : "text-muted-foreground"
                                  }
                                />
                              </Button>
                            ))}
                            {feedbackRatings[field.key] > 0 && (
                              <span className="ml-1 text-xs text-muted-foreground">
                                {feedbackRatings[field.key]}/5
                              </span>
                            )}
                          </div>
                        </fieldset>
                      ))}
                      {(event.feedback_questions ?? []).map((question) => {
                        const value = customFeedbackAnswers[question.id]
                        return (
                          <fieldset
                            key={question.id}
                            className="min-w-0 space-y-2 rounded-lg border p-3"
                          >
                            <legend className="max-w-full text-sm font-medium [overflow-wrap:anywhere] break-words">
                              {question.prompt}{" "}
                              {question.required ? (
                                <span className="text-destructive">*</span>
                              ) : (
                                <span className="text-muted-foreground">
                                  (optional)
                                </span>
                              )}
                            </legend>
                            {question.response_type === "RATING" ? (
                              <div
                                role="radiogroup"
                                aria-label={question.prompt}
                                className="flex flex-wrap items-center gap-1"
                              >
                                {Array.from(
                                  { length: 5 },
                                  (_, index) => index + 1
                                ).map((rating) => (
                                  <Button
                                    key={rating}
                                    type="button"
                                    variant="ghost"
                                    size="icon-sm"
                                    role="radio"
                                    aria-label={`${rating} of 5`}
                                    aria-checked={value === rating}
                                    onClick={() =>
                                      setCustomFeedbackAnswers((current) => ({
                                        ...current,
                                        [question.id]: rating,
                                      }))
                                    }
                                  >
                                    <Star
                                      aria-hidden="true"
                                      className={
                                        typeof value === "number" &&
                                        value >= rating
                                          ? "fill-current text-primary"
                                          : "text-muted-foreground"
                                      }
                                    />
                                  </Button>
                                ))}
                                {typeof value === "number" && (
                                  <span className="ml-1 text-xs text-muted-foreground">
                                    {value}/5
                                  </span>
                                )}
                              </div>
                            ) : question.response_type === "YES_NO" ? (
                              <RadioGroup
                                aria-label={question.prompt}
                                value={
                                  typeof value === "boolean"
                                    ? String(value)
                                    : ""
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
                                    className="flex min-w-0 items-start gap-2 rounded-md border p-2 text-sm [overflow-wrap:anywhere]"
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
                                    Array.isArray(value) &&
                                    value.includes(option)
                                  return (
                                    <label
                                      key={option}
                                      className="flex min-w-0 items-start gap-2 text-sm"
                                    >
                                      <Checkbox
                                        className="mt-0.5 shrink-0"
                                        checked={selected}
                                        onCheckedChange={(checked) =>
                                          setCustomFeedbackAnswers(
                                            (current) => {
                                              const previous = Array.isArray(
                                                current[question.id]
                                              )
                                                ? (current[
                                                    question.id
                                                  ] as string[])
                                                : []
                                              return {
                                                ...current,
                                                [question.id]:
                                                  checked === true
                                                    ? [...previous, option]
                                                    : previous.filter(
                                                        (item) =>
                                                          item !== option
                                                      ),
                                              }
                                            }
                                          )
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
                              <Input
                                value={typeof value === "string" ? value : ""}
                                maxLength={500}
                                placeholder="Your answer"
                                onChange={(change) =>
                                  setCustomFeedbackAnswers((current) => ({
                                    ...current,
                                    [question.id]: change.target.value,
                                  }))
                                }
                              />
                            ) : (
                              <Textarea
                                value={typeof value === "string" ? value : ""}
                                maxLength={2000}
                                rows={3}
                                placeholder="Your answer"
                                onChange={(change) =>
                                  setCustomFeedbackAnswers((current) => ({
                                    ...current,
                                    [question.id]: change.target.value,
                                  }))
                                }
                              />
                            )}
                          </fieldset>
                        )
                      })}
                      <div className="space-y-2">
                        <Label htmlFor="volunteer-event-feedback">
                          Additional comment{" "}
                          <span className="text-muted-foreground">
                            (optional)
                          </span>
                        </Label>
                        <Textarea
                          id="volunteer-event-feedback"
                          value={feedbackValue}
                          maxLength={2000}
                          rows={4}
                          placeholder="Share anything else you’d like the organizers to know."
                          onChange={(change) =>
                            setFeedbackDraft(change.target.value)
                          }
                        />
                        <div className="flex items-center justify-between gap-3">
                          <span className="text-xs text-muted-foreground">
                            {feedbackValue.length}/2000 characters
                          </span>
                          <Button
                            type="submit"
                            loading={feedbackMutation.isPending}
                            disabled={feedbackRatingFields.some(
                              (field) => !feedbackRatings[field.key]
                            )}
                          >
                            Submit feedback
                          </Button>
                        </div>
                      </div>
                    </div>
                  </form>
                )}
                {event.current_user_feedback && (
                  <p className="mb-3 text-xs text-muted-foreground">
                    Last submitted{" "}
                    {formatEventDate(
                      event.current_user_feedback.submitted_at,
                      event.timezone_name
                    )}
                  </p>
                )}
              </CardContent>
            </Card>
          )}
        </aside>
      </div>
      {canGetCertificate && (
        <Card id="event-certificate" className="scroll-mt-5">
          <CardHeader>
            <CardTitle>Event certificate</CardTitle>
            <CardDescription>
              Your certificate is available because your attendance was
              confirmed.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {certificateError && (
              <p role="alert" className="text-sm text-destructive">
                {certificateError}
              </p>
            )}
            <Dialog
              open={certificatePreviewOpen}
              onOpenChange={setCertificatePreviewOpen}
            >
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  disabled={certificateLoading}
                  onClick={() => void showCertificate()}
                >
                  <Eye className="mr-2 size-4" />
                  {certificateLoading ? "Loading…" : "Preview certificate"}
                </Button>
                <Button
                  disabled={certificateDownloading}
                  onClick={() => void downloadCertificate()}
                >
                  <Download className="mr-2 size-4" />
                  {certificateDownloading
                    ? "Preparing certificate…"
                    : "Download certificate"}
                </Button>
              </div>
              {certificate && (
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
                        title="Certificate preview"
                        srcDoc={certificate.preview_html}
                        sandbox=""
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
                    ? "Withdrawing…"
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
