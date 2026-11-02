"use client"

import { useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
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
  Trash2,
  Users,
} from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { DescriptionEditor } from "@/components/description-editor"
import { cleanDescription } from "@/lib/description"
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
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  announcementAction,
  deleteAnnouncement,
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
  const router = useRouter()
  const queryClient = useQueryClient()
  const access = usePermissions()
  const manager = access.can("announcements.read")
  const [editing, setEditing] = useState(false)
  const [title, setTitle] = useState("")
  const [content, setContent] = useState("")
  const [editingVersion, setEditingVersion] = useState<string>()
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [confirmPublish, setConfirmPublish] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleteError, setDeleteError] = useState("")

  const download = useMutation({
    mutationFn: async (attachmentId: string) =>
      attachmentDownload(announcementId, attachmentId),
    onSuccess: (data) => openTrustedDownload(data.download_url),
    onError: (error) => toast.error(error.message),
  })
  const save = useMutation({
    mutationFn: async () => {
      if (!query.data) throw new Error("Announcement is unavailable.")
      const nextErrors: Record<string, string> = {}
      const trimmedTitle = title.trim()
      const hasContent = cleanDescription(content).text.trim().length > 0
      if (content.length > 100000)
        nextErrors.content = "Use a shorter description."
      if (!trimmedTitle && !hasContent) {
        nextErrors.form =
          "Enter a title or some content before saving this draft."
      }
      if (query.data.status !== "DRAFT" && trimmedTitle.length < 3)
        nextErrors.title = "Title must contain at least 3 characters."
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
        expected_updated_at: editingVersion,
      })
    },
    onSuccess: async () => {
      setEditing(false)
      setErrors({})
      toast.success("Announcement updated.")
      await queryClient.invalidateQueries({ queryKey: announcementKeys.all })
    },
    onError: (error) => {
      setErrors((current) => ({ ...current, form: error.message }))
      toast.error(error.message)
    },
  })

  const deletion = useMutation({
    mutationFn: () => deleteAnnouncement(announcementId),
    onSuccess: async () => {
      await queryClient.cancelQueries({ queryKey: announcementKeys.all })
      queryClient.removeQueries({
        predicate: ({ queryKey }) =>
          queryKey[0] === "announcements" &&
          queryKey[2] === "detail" &&
          queryKey[3] === announcementId,
      })
      router.replace("/dashboard/announcements")
      await queryClient.invalidateQueries({ queryKey: announcementKeys.all })
      toast.success("Announcement deleted.")
    },
    onError: (error) => {
      setDeleteError(error.message)
      toast.error(error.message)
    },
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
      <main className="mx-auto w-full max-w-6xl space-y-5 p-5 sm:p-7 lg:p-8">
        <Skeleton className="h-8 w-28" />
        <Skeleton className="h-16 w-full max-w-md" />
        <Skeleton className="h-[560px] w-full" />
      </main>
    )
  if (query.isError)
    return (
      <main className="mx-auto w-full max-w-6xl p-5 sm:p-7 lg:p-8">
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
  const busy = save.isPending || lifecycle.isPending || deletion.isPending
  const canEdit =
    manager &&
    record.status !== "ARCHIVED" &&
    access.can("announcements.update") &&
    (record.status === "DRAFT" || access.can("announcements.publish"))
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
    <main className="mx-auto w-full max-w-6xl p-5 sm:p-7 lg:p-8">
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
        {!editing && manager && (
          <div className="flex flex-wrap gap-2">
            {canEdit && (
              <Button
                variant="outline"
                size="sm"
                disabled={busy}
                onClick={() => {
                  setTitle(record.title)
                  setContent(record.content)
                  setEditingVersion(record.updated_at)
                  setErrors({})
                  setEditing(true)
                }}
              >
                <Pencil className="size-4" /> Edit
              </Button>
            )}
            {record.status === "DRAFT" &&
              access.can("announcements.publish") && (
                <Button
                  size="sm"
                  disabled={busy}
                  onClick={() => setConfirmPublish(true)}
                >
                  <Send className="size-4" /> Publish
                </Button>
              )}
            {access.can("announcements.delete") && (
              <Button
                variant="ghost"
                size="sm"
                disabled={busy}
                onClick={() => {
                  setDeleteError("")
                  setConfirmDelete(true)
                }}
              >
                <Trash2 aria-hidden="true" /> Delete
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
            {record.edited_at && (
              <Badge
                variant="outline"
                title={`Edited ${formatAnnouncementDate(record.edited_at, true)}`}
              >
                Edited
              </Badge>
            )}
          </div>
          {editing ? (
            <div className="mt-4 grid gap-2">
              <Label htmlFor="edit-announcement-title">
                Announcement Title
                {record.status !== "DRAFT" && (
                  <span aria-hidden="true"> *</span>
                )}
              </Label>
              <Input
                id="edit-announcement-title"
                value={title}
                disabled={save.isPending}
                maxLength={200}
                onChange={(event) => {
                  setTitle(event.target.value)
                  setErrors((current) => ({ ...current, title: "", form: "" }))
                }}
                aria-invalid={Boolean(errors.title)}
                aria-required={record.status !== "DRAFT"}
                aria-describedby={
                  errors.title ? "edit-announcement-title-error" : undefined
                }
                className="bg-background"
              />
              {errors.title && (
                <p
                  id="edit-announcement-title-error"
                  role="alert"
                  className="text-sm text-destructive"
                >
                  {errors.title}
                </p>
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
            <div className="mt-3 w-full min-w-0">
              {editing ? (
                <div className="grid gap-2">
                  <p className="text-xs text-muted-foreground">
                    {record.status === "PUBLISHED"
                      ? "Changes will be visible to readers as soon as you save."
                      : record.status === "SCHEDULED"
                        ? "The announcement will keep its scheduled publication time."
                        : "Enter at least a title or content to save this draft."}
                  </p>
                  <Label
                    id="edit-announcement-content-label"
                    htmlFor="edit-announcement-content"
                    className="sr-only"
                  >
                    Announcement Description
                  </Label>
                  <DescriptionEditor
                    id="edit-announcement-content"
                    labelId="edit-announcement-content-label"
                    errorId="edit-announcement-content-error"
                    initialHtml={content}
                    invalid={Boolean(errors.content)}
                    required={false}
                    placeholder="Add a description…"
                    disabled={save.isPending}
                    onChange={(html) => {
                      setContent(html)
                      setErrors((current) => ({
                        ...current,
                        form: "",
                        content: "",
                      }))
                    }}
                    editorClassName="min-h-40"
                  />
                  {errors.content && (
                    <p
                      id="edit-announcement-content-error"
                      role="alert"
                      className="text-sm text-destructive"
                    >
                      {errors.content}
                    </p>
                  )}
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
                      {save.isPending
                        ? "Saving…"
                        : record.status === "DRAFT"
                          ? "Save Draft"
                          : "Save changes"}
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
      <AlertDialog
        open={confirmDelete}
        onOpenChange={(open) => {
          if (!deletion.isPending) setConfirmDelete(open)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Delete announcement?</AlertDialogTitle>
            <AlertDialogDescription>
              “{record.title || "Untitled draft"}” will be removed from the
              announcement list and will no longer be available to readers.
            </AlertDialogDescription>
            {deleteError && (
              <p role="alert" className="mt-3 text-sm text-destructive">
                {deleteError}
              </p>
            )}
            <div className="mt-5 flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={deletion.isPending}
                onClick={() => setConfirmDelete(false)}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={deletion.isPending}
                onClick={() => deletion.mutate()}
              >
                {deletion.isPending ? "Deleting…" : "Delete announcement"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
