"use client"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft,
  CalendarDays,
  Download,
  FileImage,
  FileText,
  Megaphone,
  Paperclip,
  Pencil,
  Send,
  Users,
} from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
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
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  announcementAction,
  attachmentDownload,
  openTrustedDownload,
  updateAnnouncement,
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

  const groups = [
    { label: "Roles", items: roles },
    { label: "Dzongkhags", items: locations },
    { label: "Schools / Institutions", items: organizations },
  ].filter((group) => group.items.length)

  return groups.length ? (
    <div className="space-y-3">
      {groups.map((group) => (
        <div key={group.label}>
          <p className="mb-2 text-xs font-medium text-muted-foreground">
            {group.label}
          </p>
          <div className="flex flex-wrap gap-2">
            {group.items.map((item) => (
              <Badge
                key={item.id}
                variant="secondary"
                className="h-7 px-3 font-normal"
              >
                {item.name}
              </Badge>
            ))}
          </div>
        </div>
      ))}
    </div>
  ) : (
    <p className="text-sm text-muted-foreground">No audience selected.</p>
  )
}

function PublicationItem({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-1.5 text-sm font-medium [overflow-wrap:anywhere]">
        {value}
      </dd>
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
  const manager = access.can("announcements.read")
  const [editing, setEditing] = useState(false)
  const [title, setTitle] = useState("")
  const [content, setContent] = useState("")
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [confirmPublish, setConfirmPublish] = useState(false)

  const download = useMutation({
    mutationFn: async (attachmentId: string) =>
      attachmentDownload(announcementId, attachmentId),
    onSuccess: (data) => openTrustedDownload(data.download_url),
    onError: (error) => toast.error(error.message),
  })
  const save = useMutation({
    mutationFn: async () => {
      if (!query.data) throw new Error("Announcement is unavailable.")
      if (query.data.status !== "DRAFT") {
        throw new Error("Only draft announcements can be edited.")
      }
      const nextErrors: Record<string, string> = {}
      const trimmedTitle = title.trim()
      const hasContent = content.trim().length > 0
      if (!trimmedTitle && !hasContent) {
        nextErrors.form =
          "Enter a title or some content before saving this draft."
      }
      setErrors(nextErrors)
      if (Object.keys(nextErrors).length) {
        throw new Error("Please correct the highlighted fields.")
      }
      return updateAnnouncement(announcementId, {
        title: trimmedTitle,
        content,
        target_all: query.data.target_all ?? true,
        role_ids: query.data.roles.map((item) => item.id),
        location_ids: query.data.locations.map((item) => item.id),
        organization_ids: query.data.organizations.map((item) => item.id),
      })
    },
    onSuccess: async () => {
      setEditing(false)
      setErrors({})
      toast.success("Draft saved.")
      await queryClient.invalidateQueries({ queryKey: announcementKeys.all })
    },
    onError: (error) => toast.error(error.message),
  })

  const lifecycle = useMutation({
    mutationFn: () => announcementAction(announcementId, "publish"),
    onSuccess: async () => {
      setConfirmPublish(false)
      setEditing(false)
      toast.success("Announcement published.")
      await queryClient.invalidateQueries({ queryKey: announcementKeys.all })
    },
    onError: (error) => toast.error(error.message),
  })

  if (query.isPending)
    return (
      <main className="mx-auto w-full max-w-5xl space-y-5 p-5 sm:p-7 lg:p-8">
        <Skeleton className="h-8 w-28" />
        <Skeleton className="h-16 w-full max-w-md" />
        <Skeleton className="h-[560px] w-full" />
      </main>
    )
  if (query.isError)
    return (
      <main className="mx-auto w-full max-w-5xl p-5 sm:p-7 lg:p-8">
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
  const busy = save.isPending || lifecycle.isPending
  const publishMethod =
    record.publish_method === "NOW"
      ? "Publish Now"
      : record.publish_method === "SCHEDULED"
        ? "Scheduled"
        : "—"
  const primaryDateLabel = !manager
    ? "Published"
    : record.published_at
      ? "Published Date"
      : record.scheduled_at
        ? "Scheduled Date"
        : "Created Date"
  const primaryDate = formatAnnouncementDate(
    record.published_at ?? record.scheduled_at ?? record.created_at,
    true
  )

  return (
    <main className="mx-auto w-full max-w-5xl p-5 sm:p-7 lg:p-8">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/announcements" />}
        variant="outline"
        size="sm"
      >
        <ArrowLeft className="size-4" />
        Back to Announcements
      </Button>

      <div className="mt-5 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <PageTitle icon={Megaphone}>
            {manager ? "Announcement Details" : "Announcement"}
          </PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {manager
              ? "Review the announcement, audience, attachments, and publication information."
              : "Read the announcement and view any attached files."}
          </p>
        </div>
        {record.status === "DRAFT" && !editing && (
          <div className="flex flex-wrap gap-2">
            {access.can("announcements.update") && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  setTitle(record.title)
                  setContent(record.content)
                  setErrors({})
                  setEditing(true)
                }}
              >
                <Pencil className="size-4" /> Edit
              </Button>
            )}
            {access.can("announcements.publish") && (
              <Button
                size="sm"
                disabled={busy}
                onClick={() => setConfirmPublish(true)}
              >
                <Send className="size-4" /> Publish
              </Button>
            )}
          </div>
        )}
      </div>

      <Card className="mt-5 gap-0 py-0">
        <header className="border-b px-5 py-5 sm:px-6">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            {manager ? (
              <>
                <AnnouncementStatusBadge status={record.status} />
                <span className="text-xs text-muted-foreground">
                  {primaryDateLabel}: {primaryDate}
                </span>
              </>
            ) : (
              <time
                className="text-sm text-muted-foreground"
                dateTime={record.published_at ?? undefined}
              >
                Published {formatAnnouncementDate(record.published_at)}
              </time>
            )}
          </div>
          {editing ? (
            <div className="mt-4 grid gap-2">
              <Label htmlFor="edit-announcement-title">
                Announcement Title
              </Label>
              <Input
                id="edit-announcement-title"
                value={title}
                maxLength={200}
                onChange={(event) => {
                  setTitle(event.target.value)
                  setErrors((current) => ({ ...current, title: "", form: "" }))
                }}
                aria-invalid={Boolean(errors.title)}
                className="bg-background"
              />
              {errors.title && (
                <p className="text-sm text-destructive">{errors.title}</p>
              )}
            </div>
          ) : (
            <h2 className="mt-3 text-xl leading-tight font-semibold tracking-tight [overflow-wrap:anywhere] sm:text-2xl">
              {record.title || "Untitled draft"}
            </h2>
          )}
        </header>

        <CardContent className="p-0">
          <section
            className="px-5 py-5 sm:px-6"
            aria-labelledby="announcement-content-heading"
          >
            <h3
              id="announcement-content-heading"
              className="text-sm font-semibold"
            >
              Description
            </h3>
            <div className="mt-3 max-w-3xl">
              {editing ? (
                <div className="grid gap-2">
                  <p className="text-xs text-muted-foreground">
                    Enter at least a title or content to save this draft.
                  </p>
                  <Label
                    htmlFor="edit-announcement-content"
                    className="sr-only"
                  >
                    Announcement Description
                  </Label>
                  <Textarea
                    id="edit-announcement-content"
                    value={content}
                    maxLength={100000}
                    rows={7}
                    onChange={(event) => {
                      setContent(event.target.value)
                      setErrors((current) => ({
                        ...current,
                        form: "",
                      }))
                    }}
                    className="resize-y bg-background"
                  />
                  {errors.form && (
                    <p className="text-sm text-destructive" role="alert">
                      {errors.form}
                    </p>
                  )}
                  <div className="mt-2 flex flex-wrap justify-end gap-2">
                    <Button
                      variant="outline"
                      disabled={save.isPending}
                      onClick={() => {
                        setEditing(false)
                        setTitle(record.title)
                        setContent(record.content)
                        setErrors({})
                      }}
                    >
                      Cancel
                    </Button>
                    <Button
                      disabled={save.isPending}
                      onClick={() => save.mutate()}
                    >
                      {save.isPending ? "Saving…" : "Save Draft"}
                    </Button>
                  </div>
                </div>
              ) : record.content ? (
                <div
                  className="prose prose-sm dark:prose-invert max-w-none [overflow-wrap:anywhere] whitespace-pre-wrap text-foreground [&_a]:text-primary-button [&_a]:underline [&_blockquote]:border-l-2 [&_blockquote]:pl-4 [&_h1]:text-xl [&_h2]:text-lg [&_h3]:text-base [&_ol]:list-decimal [&_ol]:pl-6 [&_ul]:list-disc [&_ul]:pl-6"
                  dangerouslySetInnerHTML={{ __html: record.content }}
                />
              ) : (
                <p className="text-sm text-muted-foreground">
                  No description provided.
                </p>
              )}
            </div>
          </section>

          {manager && (
            <div className="grid border-t md:grid-cols-2">
              <section
                className="px-5 py-5 sm:px-6 md:border-r"
                aria-labelledby="target-audience-heading"
              >
                <h3
                  id="target-audience-heading"
                  className="flex items-center gap-2 text-sm font-semibold"
                >
                  <Users className="size-4 text-muted-foreground" />
                  Target Audience
                </h3>
                <div className="mt-4">
                  <AudienceBadges
                    targetAll={record.target_all ?? false}
                    roles={record.roles}
                    locations={record.locations}
                    organizations={record.organizations}
                  />
                </div>
              </section>

              <section
                className="border-t px-5 py-5 sm:px-6 md:border-t-0"
                aria-labelledby="publication-details-heading"
              >
                <h3
                  id="publication-details-heading"
                  className="flex items-center gap-2 text-sm font-semibold"
                >
                  <CalendarDays className="size-4 text-muted-foreground" />
                  Publication Details
                </h3>
                <dl className="mt-4 grid gap-4 sm:grid-cols-2">
                  <PublicationItem
                    label="Status"
                    value={
                      record.status.charAt(0) +
                      record.status.slice(1).toLowerCase()
                    }
                  />
                  <PublicationItem
                    label="Publish Method"
                    value={publishMethod}
                  />
                  <PublicationItem
                    label={primaryDateLabel}
                    value={primaryDate}
                  />
                  <PublicationItem
                    label="Last Updated"
                    value={formatAnnouncementDate(record.updated_at, true)}
                  />
                </dl>
              </section>
            </div>
          )}

          <section
            className="border-t px-5 py-5 sm:px-6"
            aria-labelledby="attachments-heading"
          >
            <h3
              id="attachments-heading"
              className="flex items-center gap-2 text-sm font-semibold"
            >
              <Paperclip className="size-4 text-muted-foreground" />
              Attachments
              {record.attachments.length > 0 && (
                <span className="font-normal text-muted-foreground">
                  ({record.attachments.length})
                </span>
              )}
            </h3>
            {record.attachments.length ? (
              <ul className="mt-4 grid gap-3 md:grid-cols-2">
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
                No attachments added.
              </p>
            )}
          </section>
        </CardContent>
      </Card>

      <AlertDialog open={confirmPublish} onOpenChange={setConfirmPublish}>
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Publish Announcement?</AlertDialogTitle>
            <AlertDialogDescription>
              The announcement will become visible to its selected audience.
            </AlertDialogDescription>
            <div className="mt-5 flex justify-end gap-2">
              <Button
                variant="outline"
                onClick={() => setConfirmPublish(false)}
              >
                Cancel
              </Button>
              <Button disabled={busy} onClick={() => lifecycle.mutate()}>
                {busy ? "Publishing…" : "Publish"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
