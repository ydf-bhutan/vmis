"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import { Badge } from "@/components/ui/badge"
import Link from "next/link"
import { useState, type FormEvent } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { CalendarDays, Download, Eye, FileText, MapPin } from "lucide-react"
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
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { ParticipationNotice } from "@/features/registration/components/participation-notice"
import {
  cancelMyEventRegistration,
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

function formatDate(value: string | null) {
  if (!value) return "Not scheduled"
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime())
    ? "Not scheduled"
    : parsed.toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
}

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
  const [feedbackDraft, setFeedbackDraft] = useState<string | undefined>()
  const [certificate, setCertificate] = useState<Awaited<
    ReturnType<typeof getMyEventCertificate>
  > | null>(null)
  const [certificateLoading, setCertificateLoading] = useState(false)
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
    mutationFn: (content: string) => submitEventFeedback(eventId, content),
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
    registered && participated && completed && event.cancelled_at === null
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
    if (!content) {
      toast.error("Write your feedback before submitting.")
      return
    }
    feedbackMutation.mutate(content)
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

  async function printCertificate() {
    try {
      const data = certificate ?? (await getMyEventCertificate(eventId))
      setCertificate(data)
      setCertificatePreviewOpen(true)
      window.setTimeout(() => window.print(), 250)
    } catch (error) {
      setCertificateError(
        error instanceof Error
          ? error.message
          : "Could not load the certificate."
      )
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
      <section className="relative flex min-h-48 items-end overflow-hidden rounded-xl border bg-gradient-to-br from-orange-50 via-amber-100 to-orange-200 p-6 sm:p-8">
        <div className="absolute inset-x-0 bottom-0 h-2/3 bg-gradient-to-r from-orange-600/80 via-orange-400/25 to-transparent [clip-path:polygon(0_20%,24%_42%,52%_100%,78%_35%,100%_0,100%_100%,0_100%)]" />
        <div className="relative">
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
      </section>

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
                  Organization eligibility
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
                  <p className="mt-1 text-sm">{formatDate(event.start_at)}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Ends</p>
                  <p className="mt-1 text-sm">{formatDate(event.end_at)}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Format</p>
                  <p className="mt-1 text-sm">
                    {event.participation_format.replaceAll("_", " ")}
                  </p>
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
                <>
                  <p className="text-sm text-muted-foreground">
                    Your attendance is confirmed. Share how the event went.
                  </p>
                  {!event.current_user_feedback && (
                    <Button
                      className="w-full"
                      nativeButton={false}
                      render={<a href="#participation-feedback" />}
                    >
                      Feedback
                    </Button>
                  )}
                </>
              ) : registered ? (
                <>
                  <div>
                    <p className="font-medium">Registration confirmed</p>
                    <p className="text-sm text-muted-foreground">
                      {event.current_user_attendance_status === "ABSENT"
                        ? "Attendance was marked absent."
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
                      {formatDate(event.registration_closes_at)}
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
                          ? ` on ${formatDate(event.current_user_withdrawn_at)}`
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
                      event&apos;s organization or Dzongkhag. You can still view
                      and save the event.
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
                    Before {formatDate(event.start_at)}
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
                  <div className="rounded-lg bg-muted p-4 text-sm whitespace-pre-wrap">
                    {event.current_user_feedback.content}
                  </div>
                ) : (
                  <form className="space-y-3" onSubmit={saveFeedback}>
                    <Label htmlFor="volunteer-event-feedback">
                      Your feedback *
                    </Label>
                    <Textarea
                      id="volunteer-event-feedback"
                      value={feedbackValue}
                      maxLength={2000}
                      rows={5}
                      placeholder="Tell us about your experience at this event."
                      onChange={(change) =>
                        setFeedbackDraft(change.target.value)
                      }
                    />
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-xs text-muted-foreground">
                        {feedbackValue.length}/2000
                      </span>
                      <Button
                        type="submit"
                        disabled={
                          feedbackMutation.isPending || !feedbackValue.trim()
                        }
                      >
                        {feedbackMutation.isPending
                          ? "Saving…"
                          : "Submit feedback"}
                      </Button>
                    </div>
                  </form>
                )}
                {event.current_user_feedback && (
                  <p className="mb-3 text-xs text-muted-foreground">
                    Last submitted{" "}
                    {formatDate(event.current_user_feedback.submitted_at)}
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
            <div className="flex flex-wrap gap-2 print:hidden">
              <Button
                variant="outline"
                disabled={certificateLoading}
                onClick={() => void showCertificate()}
              >
                <Eye className="mr-2 size-4" />
                {certificateLoading ? "Loading…" : "Preview certificate"}
              </Button>
              <Button
                disabled={certificateLoading}
                onClick={() => void printCertificate()}
              >
                <Download className="mr-2 size-4" />
                Download certificate
              </Button>
            </div>
            {certificatePreviewOpen && certificate && (
              <div className="event-certificate-print mx-auto max-w-3xl border-8 border-double border-primary/50 bg-card p-8 text-center sm:p-14">
                <p className="text-sm font-semibold tracking-[0.3em] text-primary uppercase">
                  VMIS · Volunteer participation
                </p>
                <h2 className="mt-8 text-3xl font-semibold sm:text-4xl">
                  Certificate of Participation
                </h2>
                <p className="mt-8 text-muted-foreground">
                  This certifies that
                </p>
                <p className="mt-2 text-2xl font-semibold">
                  {certificate.volunteer_name}
                </p>
                <p className="mx-auto mt-5 max-w-xl text-muted-foreground">
                  participated in
                </p>
                <p className="mt-2 text-xl font-semibold">
                  {certificate.event_title}
                </p>
                <p className="mt-2 text-sm text-muted-foreground">
                  {certificate.event_type_name} ·{" "}
                  {formatDate(certificate.event_start_at)}
                </p>
                <p className="mt-8 text-xs text-muted-foreground">
                  Certificate no. {certificate.certificate_number}
                </p>
              </div>
            )}
            <p className="text-xs text-muted-foreground print:hidden">
              Download opens your browser&apos;s print dialog. Choose Save as
              PDF.
            </p>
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
      <style jsx global>{`
        @media print {
          body * {
            visibility: hidden !important;
          }
          .event-certificate-print,
          .event-certificate-print * {
            visibility: visible !important;
          }
          .event-certificate-print {
            display: block !important;
            position: fixed;
            inset: 0;
            width: 100%;
            max-width: none;
            margin: 0;
            border-color: #c2410c;
            background: white;
          }
        }
      `}</style>
    </main>
  )
}
