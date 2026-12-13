"use client"

import Link from "next/link"
import { useMutation } from "@tanstack/react-query"
import {
  ArrowLeft,
  Download,
  ExternalLink,
  FileText,
  LibraryBig,
} from "lucide-react"
import { toast } from "sonner"

import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  openResourceDownload,
  resourceAttachmentDownload,
} from "../api/resources-api"
import { ResourceStatusBadge } from "../components/resource-status-badge"
import { useManagedResource } from "../hooks/use-resources"

function formatDate(value: string) {
  const [year, month, day] = value.split("-").map(Number)
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date(year, month - 1, day))
}

function formatFileSize(bytes: number) {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

function attachmentTypeLabel(mimeType: string) {
  if (mimeType === "application/pdf") return "PDF document"
  if (
    mimeType ===
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
  )
    return "Word document"
  if (
    mimeType ===
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
  )
    return "Excel spreadsheet"
  if (
    mimeType ===
    "application/vnd.openxmlformats-officedocument.presentationml.presentation"
  )
    return "PowerPoint presentation"
  if (mimeType.startsWith("video/")) return "Video file"
  if (mimeType.startsWith("audio/")) return "Audio file"
  return mimeType
}

export function ResourceDetailsPage({ resourceId }: { resourceId: string }) {
  const access = usePermissions()
  const manager = access.can("resources.read")
  const resource = useManagedResource(resourceId)
  const download = useMutation({
    mutationFn: (attachmentId: string) =>
      resourceAttachmentDownload(resourceId, attachmentId),
    onSuccess: (result) => openResourceDownload(result.download_url),
    onError: (error) => toast.error(error.message),
  })

  if (resource.isPending) {
    return (
      <main className="mx-auto w-full max-w-5xl space-y-5 p-5 sm:p-7 lg:p-8">
        <Skeleton className="h-9 w-28" />
        <Skeleton className="h-16 w-72" />
        <Skeleton className="aspect-video w-full" />
      </main>
    )
  }
  if (resource.isError) {
    return (
      <main className="mx-auto w-full max-w-5xl p-5 sm:p-7 lg:p-8">
        <Button
          nativeButton={false}
          render={<Link href="/dashboard/resources" />}
          variant="outline"
          size="sm"
        >
          <ArrowLeft className="size-4" /> Back to resources
        </Button>
        <div role="alert" className="mt-6 space-y-3">
          <p>{resource.error.message}</p>
          <Button variant="outline" onClick={() => void resource.refetch()}>
            Try again
          </Button>
        </div>
      </main>
    )
  }

  const record = resource.data
  const videoUrl = record.youtube_video_id
    ? `https://www.youtube.com/watch?v=${record.youtube_video_id}`
    : null
  const embedUrl = record.youtube_video_id
    ? `https://www.youtube-nocookie.com/embed/${record.youtube_video_id}`
    : null

  return (
    <main className="mx-auto w-full max-w-5xl space-y-7 p-5 sm:p-7 lg:p-8">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/resources" />}
        variant="outline"
        size="sm"
      >
        <ArrowLeft className="size-4" /> Back to resources
      </Button>

      <header className="space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <PageTitle icon={LibraryBig}>{record.name}</PageTitle>
          {manager && <ResourceStatusBadge status={record.status} />}
        </div>
        <p className="text-sm text-muted-foreground">
          {record.category.name} <span aria-hidden="true">·</span> Added{" "}
          {formatDate(record.resource_date)}
        </p>
      </header>

      {record.description && (
        <section aria-label="Resource description" className="space-y-2">
          <h2 className="font-semibold">About this resource</h2>
          <div
            className="prose prose-sm dark:prose-invert max-w-none text-foreground"
            dangerouslySetInnerHTML={{ __html: record.description }}
          />
        </section>
      )}

      {embedUrl && videoUrl && (
        <section aria-label="Resource video" className="space-y-3">
          <h2 className="font-semibold">Watch the video</h2>
          <div className="aspect-video w-full overflow-hidden rounded-lg bg-muted">
            <iframe
              className="size-full"
              src={embedUrl}
              title={`${record.name} video`}
              loading="lazy"
              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
              referrerPolicy="strict-origin-when-cross-origin"
              allowFullScreen
            />
          </div>
          <Button
            nativeButton={false}
            render={<a href={videoUrl} target="_blank" rel="noreferrer" />}
            variant="link"
            className="h-auto px-0"
          >
            Open video on YouTube <ExternalLink className="size-4" />
          </Button>
        </section>
      )}

      {record.learning_platform_url && (
        <section aria-label="Learning platform" className="space-y-3">
          <h2 className="font-semibold">Learning platform</h2>
          <Button
            nativeButton={false}
            role="link"
            render={
              <a
                href={record.learning_platform_url}
                target="_blank"
                rel="noopener noreferrer"
              />
            }
            variant="outline"
          >
            Visit learning platform{" "}
            <ExternalLink className="size-4" aria-hidden="true" />
          </Button>
        </section>
      )}

      {record.attachments.length > 0 && (
        <section aria-label="Resource documents" className="space-y-3">
          <h2 className="font-semibold">Documents</h2>
          <ul className="divide-y rounded-lg border bg-card">
            {record.attachments.map((attachment) => (
              <li
                key={attachment.id}
                className="flex min-w-0 items-center gap-3 px-4 py-3"
              >
                <FileText className="size-5 shrink-0 text-muted-foreground" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">
                    {attachment.file_name}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {attachmentTypeLabel(attachment.mime_type)}{" "}
                    <span aria-hidden="true">·</span>{" "}
                    {formatFileSize(attachment.file_size)}
                  </p>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={download.isPending}
                  onClick={() => download.mutate(attachment.id)}
                >
                  <Download className="size-4" /> Download
                </Button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {manager && (
        <div className="border-t pt-5">
          <p className="text-sm text-muted-foreground">
            Available to: {record.access_label}
          </p>
          {access.can("resources.update") && (
            <Button
              className="mt-3"
              nativeButton={false}
              render={<Link href={`/dashboard/resources/${record.id}/edit`} />}
              variant="outline"
            >
              Edit resource
            </Button>
          )}
        </div>
      )}
    </main>
  )
}
