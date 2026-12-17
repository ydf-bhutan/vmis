"use client"

import { EventBannerBackground } from "@/features/events/components/event-banner-background"

import { StatusBadge } from "@/components/ui/status-badge"

import Image from "next/image"
import { useState } from "react"
import { EmptyState } from "@/components/empty-state"
import type { EventStatus } from "@/features/events/api/events-api"
import type { EventDetailsTabsContext } from "./event-details-tabs-context"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { TabsContent } from "@/components/ui/tabs"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  CalendarDays,
  CalendarX2,
  Check,
  Clock3,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleX,
  Download,
  FileText,
  MapPin,
  QrCode,
  UsersRound,
} from "lucide-react"
import type { EventCatalogItem } from "@/features/events/api/events-api"

function CatalogBadges({ items }: { items: EventCatalogItem[] }) {
  if (!items.length)
    return <span className="text-sm text-muted-foreground">None selected</span>
  return (
    <div className="flex flex-wrap gap-2">
      {items.map((item) => (
        <Badge key={item.id} variant="secondary">
          {item.name}
        </Badge>
      ))}
    </div>
  )
}

function safeDownloadFilename(value: string) {
  const filename = value
    .normalize("NFKC")
    .replace(/[\u0000-\u001f\u007f<>:"/\\|?*]+/g, "-")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/^[. ]+|[. ]+$/g, "")
    .slice(0, 140)
    .replace(/[. ]+$/g, "")
  return filename || "Event attendance"
}

export function EventDetailsOverviewTab({
  context,
}: {
  context: EventDetailsTabsContext
}) {
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(
    null
  )
  const {
    event,
    bannerImageUrl,
    formatDate,
    label,
    access,
    attendanceQrs,
    downloadingAttachmentId,
    downloadAttachment,
    reviewPending,
    onApprove,
    onReject,
    onCancel,
  } = context
  const qrSessions = attendanceQrs.data?.sessions ?? []
  const selectedSessionIndex = Math.max(
    0,
    qrSessions.findIndex((session) => session.session_id === selectedSessionId)
  )
  const selectedQrSession = qrSessions[selectedSessionIndex]
  const selectedSessionDefinition = event.sessions.find(
    (session) => session.id === selectedQrSession?.session_id
  )
  const selectedSessionDate = selectedQrSession
    ? new Date(
        `${selectedQrSession.session_date}T12:00:00Z`
      ).toLocaleDateString("en-US", { dateStyle: "full", timeZone: "UTC" })
    : ""
  const selectedSessionShortDate = selectedQrSession
    ? new Date(
        `${selectedQrSession.session_date}T12:00:00Z`
      ).toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        timeZone: "UTC",
      })
    : ""
  const selectedDayNumber =
    (selectedSessionDefinition?.session_order ?? selectedSessionIndex) + 1
  const selectedSessionOptionLabel = `Day ${selectedDayNumber} · ${selectedSessionShortDate}`
  const selectedSessionLabel = `Day ${selectedDayNumber} - ${selectedSessionDate}`
  const singleSessionLabel = event.start_at
    ? `Day 1 - ${new Intl.DateTimeFormat("en-US", {
        dateStyle: "full",
        timeZone: event.timezone_name,
      }).format(new Date(event.start_at))}`
    : event.title
  const selectedSessionTime = selectedSessionDefinition
    ? `${new Intl.DateTimeFormat("en-US", { hour: "numeric", minute: "2-digit", timeZone: event.timezone_name }).format(new Date(selectedSessionDefinition.start_at))}–${new Intl.DateTimeFormat("en-US", { hour: "numeric", minute: "2-digit", timeZone: event.timezone_name }).format(new Date(selectedSessionDefinition.end_at))}`
    : ""
  const hasReviewRecord = event.approval_status !== "NOT_SUBMITTED"
  // One two-column grid for the summary cards: Schedule, Location,
  // Requirements, optional Impact, Audience, optional Description. A card
  // that would sit alone in the last row spans it, so no row has a gap.
  const hasImpact =
    event.focus_areas.length > 0 ||
    event.sdgs.length > 0 ||
    event.gnh_pillars.length > 0
  const descriptionSpansRow = !hasImpact
  const audienceSpansRow = hasImpact && !event.description
  return (
    <TabsContent value="details" className="space-y-5">
      <section
        aria-label="Event banner"
        className="relative isolate min-h-44 overflow-hidden rounded-xl border"
      >
        <EventBannerBackground
          imageUrl={bannerImageUrl}
          theme={event.banner_theme}
          seed={event.title}
        />
      </section>
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between gap-3 space-y-0">
            <CardTitle className="flex items-center gap-2">
              <CalendarDays className="size-4" />
              Schedule
            </CardTitle>
            <StatusBadge>
              {context.eventStatusLabel(context.status)}
            </StatusBadge>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div>
              <p className="text-xs text-muted-foreground">Starts</p>
              <p className="mt-1">{formatDate(event.start_at)}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Ends</p>
              <p className="mt-1">{formatDate(event.end_at)}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Volunteer hours</p>
              <p className="mt-1">
                {event.service_hours !== null
                  ? `${event.service_hours} hours`
                  : "Not set"}
              </p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">
                Registration deadline
              </p>
              <p className="mt-1">{formatDate(event.registration_closes_at)}</p>
              {event.registration_scheduled_closes_at && (
                <p className="mt-1 text-sm text-muted-foreground">
                  Closed early. The original deadline was{" "}
                  {formatDate(event.registration_scheduled_closes_at)}.
                </p>
              )}
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Format</p>
              <p className="mt-1">{label(event.participation_format)}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Time zone</p>
              <p className="mt-1">{event.timezone_name}</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <MapPin className="size-4" />
              Location
            </CardTitle>
          </CardHeader>
          <CardContent>
            {event.venue_name ? (
              <div
                className="break-words whitespace-pre-wrap [&_a]:text-primary [&_a]:underline [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
                dangerouslySetInnerHTML={{ __html: event.venue_name }}
              />
            ) : (
              <p>
                {event.participation_format === "VIRTUAL"
                  ? "Online"
                  : "Not provided"}
              </p>
            )}
            {event.participation_format !== "IN_PERSON" &&
              event.meeting_platform && (
                <div className="mt-4 space-y-2">
                  <p className="text-sm text-muted-foreground">
                    Meeting platform
                  </p>
                  <p>
                    {event.meeting_platform === "OTHER"
                      ? event.meeting_platform_name || "Other platform"
                      : event.meeting_platform === "GOOGLE_MEET"
                        ? "Google Meet"
                        : "Zoom"}
                  </p>
                  {event.meeting_link && (
                    <Button
                      variant="outline"
                      nativeButton={false}
                      render={
                        <a
                          href={event.meeting_link}
                          target="_blank"
                          rel="noopener noreferrer"
                        />
                      }
                    >
                      Open meeting link
                    </Button>
                  )}
                </div>
              )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <UsersRound className="size-4" />
              Volunteer requirements
            </CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div>
              <p className="text-xs text-muted-foreground">
                Volunteer capacity
              </p>
              <p className="mt-1">{event.capacity ?? "Unlimited"}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Eligible gender</p>
              <p className="mt-1">{label(event.allowed_gender)}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Age range</p>
              <p className="mt-1">
                {event.min_age ?? "No minimum"} –{" "}
                {event.max_age ?? "No maximum"}
              </p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Allowance</p>
              <p className="mt-1">
                {event.allowance_provided
                  ? event.allowance_amount !== null &&
                    event.allowance_payment_basis
                    ? `Nu. ${Number(event.allowance_amount).toLocaleString()} ${
                        {
                          FIXED_AMOUNT: "fixed amount",
                          PER_DAY: "per day",
                          PER_HOUR: "per hour",
                        }[event.allowance_payment_basis]
                      }`
                    : "Provided"
                  : "Not provided"}
              </p>
            </div>
            {event.required_skills.length > 0 && (
              <div className="sm:col-span-2">
                <p className="mb-2 text-xs text-muted-foreground">
                  Required skills
                </p>
                <CatalogBadges items={event.required_skills} />
              </div>
            )}
          </CardContent>
        </Card>
        {(event.focus_areas.length > 0 ||
          event.sdgs.length > 0 ||
          event.gnh_pillars.length > 0) && (
          <Card>
            <CardHeader>
              <CardTitle>Impact alignment</CardTitle>
              <CardDescription>
                Frameworks connected to this event.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {event.focus_areas.length > 0 && (
                <div>
                  <p className="mb-2 text-xs text-muted-foreground">
                    Focus areas
                  </p>
                  <CatalogBadges items={event.focus_areas} />
                </div>
              )}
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
                    GNH pillars
                  </p>
                  <CatalogBadges items={event.gnh_pillars} />
                </div>
              )}
            </CardContent>
          </Card>
        )}
        <Card className={audienceSpansRow ? "md:col-span-2" : undefined}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Clock3 className="size-4" />
              {hasReviewRecord ? "Audience and approval" : "Audience"}
            </CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div className={!hasReviewRecord ? "sm:col-span-2" : undefined}>
              <p className="text-xs text-muted-foreground">Visibility</p>
              <p className="mt-1">
                {event.visibility_scope === "ALL_VOLUNTEERS"
                  ? "All volunteers"
                  : "Restricted"}
              </p>
            </div>
            {event.visibility_scope === "RESTRICTED" && (
              <>
                <div>
                  <p className="text-xs text-muted-foreground">
                    Selected Organizations / Institutions
                  </p>
                  <p className="mt-1">
                    {event.audience_organizations
                      .map((item) => item.name)
                      .join(", ") || "None"}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">
                    Selected Dzongkhags
                  </p>
                  <p className="mt-1">
                    {event.audience_dzongkhags
                      .map((item) => item.name)
                      .join(", ") || "None"}
                  </p>
                </div>
              </>
            )}
            {hasReviewRecord && (
              <div>
                <p className="text-xs text-muted-foreground">Approval</p>
                <StatusBadge>{label(event.approval_status)}</StatusBadge>
              </div>
            )}
            {event.approval_comment && (
              <div className="sm:col-span-2">
                <p className="text-xs text-muted-foreground">Review comment</p>
                <p className="mt-1">{event.approval_comment}</p>
              </div>
            )}
            {event.cancellation_reason && (
              <div className="sm:col-span-2">
                <p className="text-xs text-muted-foreground">
                  Cancellation reason
                </p>
                <p className="mt-1">{event.cancellation_reason}</p>
              </div>
            )}
          </CardContent>
        </Card>
        {event.description && (
          <Card className={descriptionSpansRow ? "md:col-span-2" : undefined}>
            <CardHeader>
              <CardTitle>Description</CardTitle>
            </CardHeader>
            <CardContent>
              {event.description ? (
                <div
                  className="break-words whitespace-pre-wrap [&_a]:text-primary [&_a]:underline [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
                  dangerouslySetInnerHTML={{ __html: event.description }}
                />
              ) : (
                <p>No description provided.</p>
              )}
            </CardContent>
          </Card>
        )}
      </div>
      {event.status === "PENDING_APPROVAL" && access.can("events.approve") && (
        <Card>
          <CardHeader>
            <CardTitle>Event review</CardTitle>
            <CardDescription>
              Review the submitted event and approve it for publication or
              return it to the organiser with a reason.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap justify-end gap-2">
            <Button disabled={reviewPending} onClick={onApprove}>
              <Check className="size-4" aria-hidden="true" />
              Approve event
            </Button>
            <DropdownMenu>
              <DropdownMenuTrigger
                render={<Button variant="outline" disabled={reviewPending} />}
              >
                Other actions
                <ChevronDown className="size-4" aria-hidden="true" />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="min-w-48">
                <DropdownMenuItem variant="destructive" onClick={onReject}>
                  <CircleX className="size-4" aria-hidden="true" />
                  Reject with reason
                </DropdownMenuItem>
                {access.can("events.cancel") && (
                  <DropdownMenuItem variant="destructive" onClick={onCancel}>
                    <CalendarX2 className="size-4" aria-hidden="true" />
                    Cancel event
                  </DropdownMenuItem>
                )}
              </DropdownMenuContent>
            </DropdownMenu>
          </CardContent>
        </Card>
      )}
      {(["OPEN", "FULL", "COMPLETED"] as EventStatus[]).includes(
        event.status
      ) && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <QrCode className="size-4" />
              Attendance QR codes
            </CardTitle>
            <CardDescription>
              Scan with a phone camera to open the event day. Volunteers confirm
              check-in or check-out on the event page.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {attendanceQrs.isPending ? (
              <div className="grid gap-4 sm:grid-cols-2">
                <Skeleton className="h-64 w-full" />
                <Skeleton className="h-64 w-full" />
              </div>
            ) : attendanceQrs.isError ? (
              <p className="text-sm text-destructive">
                Could not load attendance QR codes.{" "}
                {attendanceQrs.error.message}
              </p>
            ) : attendanceQrs.data ? (
              attendanceQrs.data.sessions.length ? (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3">
                    <div className="min-w-0">
                      <h3 className="font-medium">
                        Day {selectedDayNumber} of {qrSessions.length}
                      </h3>
                      <p className="text-sm text-muted-foreground">
                        {selectedSessionDate}
                        {selectedSessionTime ? ` · ${selectedSessionTime}` : ""}
                        {` · ${selectedSessionDefinition?.service_hours ?? 0} credited volunteer hours`}
                      </p>
                    </div>
                    <div className="flex min-w-0 items-center gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        aria-label="Previous day"
                        disabled={selectedSessionIndex === 0}
                        onClick={() =>
                          setSelectedSessionId(
                            qrSessions[selectedSessionIndex - 1].session_id
                          )
                        }
                      >
                        <ChevronLeft className="size-4" />
                      </Button>
                      <Select
                        value={selectedQrSession.session_id}
                        onValueChange={(value) =>
                          setSelectedSessionId(value ?? null)
                        }
                      >
                        <SelectTrigger
                          aria-label="Choose event day"
                          className="w-[min(20rem,calc(100vw-10rem))]"
                        >
                          <SelectValue placeholder="Choose day">
                            {selectedSessionOptionLabel}
                          </SelectValue>
                        </SelectTrigger>
                        <SelectContent>
                          {qrSessions.map((session, index) => {
                            const sessionDefinition = event.sessions.find(
                              (row) => row.id === session.session_id
                            )
                            const sessionDate = new Date(
                              `${session.session_date}T12:00:00Z`
                            ).toLocaleDateString("en-US", {
                              weekday: "short",
                              month: "short",
                              day: "numeric",
                              year: "numeric",
                              timeZone: "UTC",
                            })
                            const dayNumber =
                              (sessionDefinition?.session_order ?? index) + 1
                            return (
                              <SelectItem
                                key={session.session_id}
                                value={session.session_id}
                              >
                                Day {dayNumber} · {sessionDate}
                              </SelectItem>
                            )
                          })}
                        </SelectContent>
                      </Select>
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        aria-label="Next day"
                        disabled={
                          selectedSessionIndex === qrSessions.length - 1
                        }
                        onClick={() =>
                          setSelectedSessionId(
                            qrSessions[selectedSessionIndex + 1].session_id
                          )
                        }
                      >
                        <ChevronRight className="size-4" />
                      </Button>
                    </div>
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    {(
                      [
                        ["Check-in", selectedQrSession.check_in],
                        ["Check-out", selectedQrSession.check_out],
                      ] as const
                    ).map(([name, code]) => {
                      const filename = `${selectedSessionLabel} - ${name}`
                      return (
                        <div
                          key={`${selectedQrSession.session_id}-${name}`}
                          className="flex flex-col items-center gap-3 rounded-lg border p-4 text-center"
                        >
                          <h4 className="font-medium">{name}</h4>
                          <Image
                            src={code.image_data_url}
                            alt={`${name} QR code for ${event.title} on ${selectedQrSession.session_date}`}
                            width={220}
                            height={220}
                            unoptimized
                            className="size-56 max-w-full"
                          />
                          <div className="flex flex-wrap justify-center gap-2">
                            <Button
                              variant="outline"
                              size="sm"
                              nativeButton={false}
                              render={
                                <a
                                  href={code.image_data_url}
                                  download={`${filename}.png`}
                                />
                              }
                              className="gap-2"
                            >
                              <Download className="size-4" />
                              Download PNG
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              nativeButton={false}
                              render={
                                <a
                                  href={code.pdf_data_url}
                                  download={`${filename}.pdf`}
                                />
                              }
                              className="gap-2"
                            >
                              <Download className="size-4" />
                              Download PDF
                            </Button>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2">
                  {(
                    [
                      ["Check-in", attendanceQrs.data.check_in],
                      ["Check-out", attendanceQrs.data.check_out],
                    ] as const
                  ).map(([name, code]) => {
                    const filename = safeDownloadFilename(
                      `${singleSessionLabel} - ${name}`
                    )
                    return (
                      <div
                        key={name}
                        className="flex flex-col items-center gap-3 rounded-lg border p-4 text-center"
                      >
                        <h3 className="font-medium">{name}</h3>
                        <Image
                          src={code.image_data_url}
                          alt={`${name} QR code for ${event.title}`}
                          width={220}
                          height={220}
                          unoptimized
                          className="size-56 max-w-full"
                        />
                        <div className="flex flex-wrap justify-center gap-2">
                          <Button
                            variant="outline"
                            size="sm"
                            nativeButton={false}
                            render={
                              <a
                                href={code.image_data_url}
                                download={`${filename}.png`}
                              />
                            }
                            className="gap-2"
                          >
                            <Download className="size-4" />
                            Download PNG
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            nativeButton={false}
                            render={
                              <a
                                href={code.pdf_data_url}
                                download={`${filename}.pdf`}
                              />
                            }
                            className="gap-2"
                          >
                            <Download className="size-4" />
                            Download PDF
                          </Button>
                        </div>
                      </div>
                    )
                  })}
                </div>
              )
            ) : null}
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
            {event.attachments.length ? (
              <ul className="space-y-2">
                {event.attachments.map((file) => (
                  <li
                    key={file.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-md border p-3 text-sm"
                  >
                    <span>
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
            ) : (
              <EmptyState
                title="No attachments yet"
                description="Files added to this event will appear here."
                className="py-8 sm:py-8"
              />
            )}
          </CardContent>
        </Card>
      )}
    </TabsContent>
  )
}
