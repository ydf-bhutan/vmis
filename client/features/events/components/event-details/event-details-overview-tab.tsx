"use client"

import { StatusBadge } from "@/components/ui/status-badge"

import Image from "next/image"
import { EmptyState } from "@/components/empty-state"
import type { EventStatus } from "@/features/events/api/events-api"
import type { EventDetailsTabsContext } from "./event-details-tabs-context"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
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
  CalendarDays,
  Clock3,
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

export function EventDetailsOverviewTab({
  context,
}: {
  context: EventDetailsTabsContext
}) {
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
  } = context
  const hasReviewRecord = event.approval_status !== "NOT_SUBMITTED"
  return (
    <TabsContent value="details" className="space-y-5">
      <section
        aria-label="Event banner"
        className="relative isolate flex min-h-44 items-end overflow-hidden rounded-xl border bg-gradient-to-br from-orange-50 via-amber-100 to-orange-200 bg-cover bg-center p-5 sm:p-7"
        style={
          bannerImageUrl
            ? {
                backgroundImage: `linear-gradient(90deg, rgba(255,255,255,.94), rgba(255,255,255,.35)), url("${bannerImageUrl}")`,
              }
            : undefined
        }
      >
        <div
          aria-hidden="true"
          className="absolute inset-x-0 bottom-0 z-0 h-2/3 bg-gradient-to-r from-orange-600/70 via-orange-400/25 to-transparent [clip-path:polygon(0_20%,24%_42%,52%_100%,78%_35%,100%_0,100%_100%,0_100%)]"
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
              <p className="mt-1">{event.capacity ?? "Not specified"}</p>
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
            <div className="sm:col-span-2">
              <p className="mb-2 text-xs text-muted-foreground">
                Required skills
              </p>
              <CatalogBadges items={event.required_skills} />
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Impact alignment</CardTitle>
            <CardDescription>
              Frameworks connected to this event.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="mb-2 text-xs text-muted-foreground">Focus areas</p>
              <CatalogBadges items={event.focus_areas} />
            </div>
            <div>
              <p className="mb-2 text-xs text-muted-foreground">
                Sustainable Development Goals
              </p>
              <CatalogBadges items={event.sdgs} />
            </div>
            <div>
              <p className="mb-2 text-xs text-muted-foreground">GNH pillars</p>
              <CatalogBadges items={event.gnh_pillars} />
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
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
        <Card>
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
              Approve event
            </Button>
            <Button
              variant="destructive"
              disabled={reviewPending}
              onClick={onReject}
            >
              Reject with reason
            </Button>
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
              Event-specific codes for volunteer check-in and check-out.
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
              <div className="grid gap-4 sm:grid-cols-2">
                {(
                  [
                    ["Check-in", attendanceQrs.data.check_in],
                    ["Check-out", attendanceQrs.data.check_out],
                  ] as const
                ).map(([name, code]) => (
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
                            download={`event-${event.id}-${name.toLowerCase().replaceAll(" ", "-")}.png`}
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
                            download={`event-${event.id}-${name.toLowerCase().replaceAll(" ", "-")}.pdf`}
                          />
                        }
                        className="gap-2"
                      >
                        <Download className="size-4" />
                        Download PDF
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            ) : null}
          </CardContent>
        </Card>
      )}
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
    </TabsContent>
  )
}
