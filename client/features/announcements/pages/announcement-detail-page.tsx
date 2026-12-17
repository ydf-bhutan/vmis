"use client"

import { useEffect, useRef, useState, type ReactNode } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft,
  CalendarDays,
  Megaphone,
  Paperclip,
  Pencil,
  Send,
  Trash2,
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
import { Skeleton } from "@/components/ui/skeleton"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  announcementAction,
  deleteAnnouncement,
} from "../api/announcements-api"
import { AnnouncementAttachments } from "../components/announcement-attachments"
import { AnnouncementReaders } from "../components/announcement-readers"
import { AnnouncementStatusBadge } from "../components/status-badge"
import {
  announcementKeys,
  useAnnouncement,
  useMarkAnnouncementRead,
} from "../hooks/use-announcements"
import { formatAnnouncementDate } from "../lib/format"
import type { AudienceReference } from "../types/announcement"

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
        All users
      </Badge>
    )

  const groups = [
    { label: "Roles", items: roles },
    { label: "Dzongkhags", items: locations },
    { label: "Organizations / Institutions", items: organizations },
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

function PublicationItem({
  label,
  value,
}: {
  label: string
  value: ReactNode
}) {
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
  const [confirmPublish, setConfirmPublish] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleteError, setDeleteError] = useState("")

  const markRead = useMarkAnnouncementRead()
  const recorded = useRef<string | null>(null)
  const unread = query.data?.is_unread === true
  useEffect(() => {
    // Opening the announcement is reading it. Record it once per visit.
    if (!unread || recorded.current === announcementId) return
    recorded.current = announcementId
    markRead.mutate(announcementId)
  }, [unread, announcementId, markRead])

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
      toast.success("Announcement published.")
      await queryClient.invalidateQueries({ queryKey: announcementKeys.all })
    },
    onError: (error) => toast.error(error.message),
  })

  if (query.isPending)
    return (
      <main className="w-full p-5 sm:p-7 lg:p-8">
        <div className="mx-auto w-full max-w-[900px] space-y-5">
          <Skeleton className="h-9 w-24" />
          <Skeleton className="h-16 w-full max-w-md" />
          <Skeleton className="h-[560px] w-full" />
        </div>
      </main>
    )
  if (query.isError)
    return (
      <main className="w-full p-5 sm:p-7 lg:p-8">
        <div
          role="alert"
          className="mx-auto w-full max-w-[900px] rounded-lg border bg-card p-5"
        >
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
  const busy = lifecycle.isPending || deletion.isPending
  const canEdit =
    manager &&
    record.status !== "ARCHIVED" &&
    access.can("announcements.update") &&
    (record.status === "DRAFT" || access.can("announcements.publish"))
  const publishMethod =
    record.publish_method === "NOW"
      ? "Published immediately"
      : record.publish_method === "SCHEDULED"
        ? "Scheduled"
        : "—"
  const primaryDateLabel = !manager
    ? "Published"
    : record.published_at
      ? "Published"
      : record.scheduled_at
        ? "Scheduled for"
        : "Created"
  const primaryDate = formatAnnouncementDate(
    record.published_at ?? record.scheduled_at ?? record.created_at,
    true
  )
  const pin = record.is_pinned
    ? record.pinned_until
      ? `Until ${formatAnnouncementDate(record.pinned_until)}`
      : "Until unpinned"
    : "Not pinned"

  return (
    <main className="w-full p-5 sm:p-7 lg:p-8">
      <div className="mx-auto w-full max-w-[900px]">
        <Button
          nativeButton={false}
          render={<Link href="/dashboard/announcements" />}
          variant="outline"
        >
          <ArrowLeft className="size-4" />
          Back
        </Button>

        <div className="mt-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <PageTitle icon={Megaphone}>
              {manager ? "Announcement details" : "Announcement"}
            </PageTitle>
            <p className="mt-1 text-sm text-muted-foreground">
              {manager
                ? "Review the announcement, its audience, attachments and publication."
                : "Read the announcement and view any attached files."}
            </p>
          </div>
          {manager && (
            <div className="flex flex-wrap gap-2">
              {canEdit && (
                <Button
                  variant="outline"
                  size="sm"
                  disabled={busy}
                  nativeButton={false}
                  render={
                    <Link href={`/dashboard/announcements/${record.id}/edit`} />
                  }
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

        <Card className="mt-6 gap-0 py-0">
          <header className="border-b px-5 py-5 sm:px-6">
            <div className="flex min-w-0 flex-wrap items-center gap-2">
              {manager ? (
                <>
                  <AnnouncementStatusBadge status={record.status} />
                  <span className="text-xs text-muted-foreground">
                    {primaryDateLabel} {primaryDate}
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
              {record.is_pinned && <Badge variant="outline">Pinned</Badge>}
              {record.edited_at && (
                <Badge
                  variant="outline"
                  title={`Edited ${formatAnnouncementDate(record.edited_at, true)}`}
                >
                  Edited
                </Badge>
              )}
            </div>
            <h2 className="mt-3 text-xl leading-tight font-semibold tracking-tight [overflow-wrap:anywhere] sm:text-2xl">
              {record.title || "Untitled draft"}
            </h2>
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
                {record.content ? (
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
                    Audience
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
                    Publication
                  </h3>
                  <dl className="mt-4 grid gap-4 sm:grid-cols-2">
                    <PublicationItem
                      label="Publish method"
                      value={publishMethod}
                    />
                    <PublicationItem
                      label={primaryDateLabel}
                      value={primaryDate}
                    />
                    <PublicationItem label="Pinned" value={pin} />
                    <PublicationItem
                      label="Last updated"
                      value={formatAnnouncementDate(record.updated_at, true)}
                    />
                    {record.read_count !== null && (
                      <PublicationItem
                        label="Read by"
                        value={
                          <AnnouncementReaders
                            announcementId={record.id}
                            readCount={record.read_count}
                          />
                        }
                      />
                    )}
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
              <AnnouncementAttachments
                announcementId={record.id}
                attachments={record.attachments}
              />
            </section>
          </CardContent>
        </Card>
      </div>

      <AlertDialog open={confirmPublish} onOpenChange={setConfirmPublish}>
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Publish announcement?</AlertDialogTitle>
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
                {lifecycle.isPending ? "Publishing…" : "Publish"}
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
