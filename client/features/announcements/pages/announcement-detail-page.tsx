"use client"

import { useState } from "react"
import type { ReactNode } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Archive, ArrowLeft, Download, FileImage, FileText } from "lucide-react"
import { toast } from "sonner"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  announcementAction,
  attachmentDownload,
  openTrustedDownload,
} from "../api/announcements-api"
import { AnnouncementStatusBadge } from "../components/status-badge"
import { announcementKeys, useAnnouncement } from "../hooks/use-announcements"
import { formatAnnouncementDate } from "../lib/format"
import type { AudienceReference } from "../types/announcement"

function formatFileSize(bytes: number) {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

function AudienceBadges({
  targetAll,
  roles,
  locations,
  organizations,
}: {
  targetAll: boolean
  roles: AudienceReference[]
  locations: AudienceReference[]
  organizations: AudienceReference[]
}) {
  if (targetAll)
    return (
      <Badge variant="secondary" className="h-7 px-3 font-normal">
        All Users
      </Badge>
    )

  const audience = [...roles, ...locations, ...organizations]
  return audience.length ? (
    <div className="flex flex-wrap gap-2">
      {audience.map((item) => (
        <Badge
          key={`${item.code ?? "audience"}-${item.id}`}
          variant="secondary"
          className="h-7 px-3 font-normal"
        >
          {item.name}
        </Badge>
      ))}
    </div>
  ) : (
    <p className="text-sm text-muted-foreground">No audience selected.</p>
  )
}

function PublicationItem({
  label,
  children,
}: {
  label: string
  children: ReactNode
}) {
  return (
    <div className="min-w-0 px-4 py-3 first:pl-0 sm:border-l sm:first:border-l-0 lg:px-5">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-1.5 truncate text-sm font-medium">{children}</dd>
    </div>
  )
}

export function AnnouncementDetailPage({
  announcementId,
}: {
  announcementId: string
}) {
  const query = useAnnouncement(announcementId)
  const queryClient = useQueryClient()
  const access = usePermissions()
  const [confirmArchive, setConfirmArchive] = useState(false)

  const download = useMutation({
    mutationFn: async (attachmentId: string) =>
      attachmentDownload(announcementId, attachmentId),
    onSuccess: (data) => openTrustedDownload(data.download_url),
    onError: (error) => toast.error(error.message),
  })
  const archive = useMutation({
    mutationFn: () => announcementAction(announcementId, "archive"),
    onSuccess: async () => {
      setConfirmArchive(false)
      toast.success("Announcement archived.")
      await queryClient.invalidateQueries({ queryKey: announcementKeys.all })
    },
    onError: (error) => toast.error(error.message),
  })

  if (query.isPending)
    return (
      <main className="mx-auto w-full max-w-[1200px] space-y-5 p-5 sm:p-7 lg:p-8">
        <Skeleton className="h-8 w-28" />
        <Skeleton className="h-16 w-full max-w-md" />
        <Skeleton className="h-[560px] w-full" />
      </main>
    )
  if (query.isError)
    return (
      <main className="mx-auto w-full max-w-[1200px] p-5 sm:p-7 lg:p-8">
        <div role="alert" className="rounded-lg border bg-card p-5">
          <p>{query.error.message}</p>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() => void query.refetch()}
          >
            Retry
          </Button>
        </div>
      </main>
    )

  const record = query.data
  const publishMethod =
    record.publish_method === "NOW"
      ? "Publish Now"
      : record.publish_method === "SCHEDULED"
        ? "Scheduled"
        : "—"

  return (
    <main className="mx-auto w-full max-w-[1200px] p-5 sm:p-7 lg:p-8">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/announcements" />}
        variant="outline"
        size="sm"
      >
        <ArrowLeft className="size-4" />
        Back
      </Button>

      <div className="mt-5 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
            Announcement Details
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            View the full announcement information.
          </p>
        </div>
        {record.status === "PUBLISHED" &&
          access.can("announcements.archive") && (
            <Button
              variant="destructive"
              onClick={() => setConfirmArchive(true)}
              className="self-start sm:self-auto"
            >
              <Archive className="size-4" />
              Archive Announcement
            </Button>
          )}
      </div>

      <Card className="mt-5 gap-0 py-0">
        <header className="border-b px-5 py-5 sm:px-7 sm:py-6">
          <div className="flex min-w-0 flex-wrap items-center gap-3">
            <h2 className="text-xl font-semibold tracking-tight sm:text-2xl">
              {record.title || "Untitled draft"}
            </h2>
            <AnnouncementStatusBadge status={record.status} />
          </div>
        </header>

        <CardContent className="space-y-7 px-5 py-6 sm:px-7 sm:py-7">
          <section aria-labelledby="announcement-content-heading">
            <h3 id="announcement-content-heading" className="font-semibold">
              Content
            </h3>
            <div className="mt-3 rounded-lg border bg-muted/35 p-4 sm:p-5">
              {record.content ? (
                <div
                  className="prose prose-sm dark:prose-invert max-w-none whitespace-pre-wrap text-foreground [&_a]:text-primary-button [&_a]:underline [&_blockquote]:border-l-2 [&_blockquote]:pl-4 [&_h1]:text-xl [&_h2]:text-lg [&_h3]:text-base [&_ol]:list-decimal [&_ol]:pl-6 [&_ul]:list-disc [&_ul]:pl-6"
                  dangerouslySetInnerHTML={{ __html: record.content }}
                />
              ) : (
                <p className="text-sm text-muted-foreground">
                  No description provided.
                </p>
              )}
            </div>
          </section>

          <section aria-labelledby="target-audience-heading">
            <h3 id="target-audience-heading" className="font-semibold">
              Target Audience
            </h3>
            <div className="mt-3">
              <AudienceBadges
                targetAll={record.target_all}
                roles={record.roles}
                locations={record.locations}
                organizations={record.organizations}
              />
            </div>
          </section>

          <section aria-labelledby="attachments-heading">
            <h3 id="attachments-heading" className="font-semibold">
              Attachments
            </h3>
            {record.attachments.length ? (
              <ul className="mt-3 grid gap-3 md:grid-cols-2">
                {record.attachments.map((item) => {
                  const ImageIcon = item.mime_type.startsWith("image/")
                    ? FileImage
                    : FileText
                  return (
                    <li
                      key={item.id}
                      className="flex min-w-0 items-center gap-3 rounded-lg border bg-background p-3"
                    >
                      <span className="flex size-10 shrink-0 items-center justify-center rounded-md bg-muted text-muted-foreground">
                        <ImageIcon className="size-5" />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium">
                          {item.file_name}
                        </p>
                        <p className="mt-0.5 text-xs text-muted-foreground">
                          {formatFileSize(item.file_size)}
                        </p>
                      </div>
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`Download ${item.file_name}`}
                        title="Download attachment"
                        disabled={download.isPending}
                        onClick={() => download.mutate(item.id)}
                      >
                        <Download className="size-4" />
                      </Button>
                    </li>
                  )
                })}
              </ul>
            ) : (
              <p className="mt-3 text-sm text-muted-foreground">
                No attachments.
              </p>
            )}
          </section>

          <section aria-labelledby="publication-details-heading">
            <h3 id="publication-details-heading" className="font-semibold">
              Publication Details
            </h3>
            <dl className="mt-3 grid rounded-lg border bg-muted/20 px-4 sm:grid-cols-3">
              <PublicationItem label="Publish Method">
                {publishMethod}
              </PublicationItem>
              <PublicationItem
                label={
                  record.published_at
                    ? "Published Date"
                    : record.scheduled_at
                      ? "Scheduled Date"
                      : "Created Date"
                }
              >
                {formatAnnouncementDate(
                  record.published_at ??
                    record.scheduled_at ??
                    record.created_at,
                  true
                )}
              </PublicationItem>
              <PublicationItem label="Last Updated">
                {formatAnnouncementDate(record.updated_at, true)}
              </PublicationItem>
            </dl>
          </section>
        </CardContent>
      </Card>

      <AlertDialog
        open={confirmArchive}
        onOpenChange={(open) => !open && setConfirmArchive(false)}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Archive Announcement?</AlertDialogTitle>
            <AlertDialogDescription>
              This announcement will no longer be visible to its target
              audience.
            </AlertDialogDescription>
            <div className="mt-5 flex justify-end gap-2">
              <Button
                variant="outline"
                onClick={() => setConfirmArchive(false)}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={archive.isPending}
                onClick={() => archive.mutate()}
              >
                {archive.isPending ? "Archiving…" : "Archive Announcement"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
