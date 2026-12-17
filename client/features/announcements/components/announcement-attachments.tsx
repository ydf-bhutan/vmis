"use client"

import { useState } from "react"
import { useMutation } from "@tanstack/react-query"
import {
  Download,
  ExternalLink,
  Eye,
  FileImage,
  FileText,
  ImageOff,
  X,
} from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { getDocumentUrl } from "@/features/management/api/management-api"
import { useManagementQuery } from "@/features/management/hooks/use-management-mutation"
import {
  managementError,
  validateDownloadUrl,
} from "@/features/management/lib/workflow"
import {
  attachmentDownload,
  attachmentPath,
  openTrustedDownload,
} from "../api/announcements-api"
import type { AnnouncementAttachment } from "../types/announcement"

function formatFileSize(bytes: number) {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

function fileKind(mimeType: string) {
  if (mimeType === "application/pdf") return "PDF"
  if (mimeType.startsWith("image/"))
    return mimeType.replace("image/", "").toUpperCase()
  return "File"
}

/**
 * Attachments open in an in-app viewer; downloading stays one click away. With
 * `onRemove` (the edit form) each file offers Remove in place of Download.
 */
export function AnnouncementAttachments({
  announcementId,
  attachments,
  onRemove,
  disabled = false,
  emptyText = "No attachments added.",
}: {
  announcementId: string
  attachments: AnnouncementAttachment[]
  onRemove?: (attachment: AnnouncementAttachment) => void
  disabled?: boolean
  emptyText?: string | null
}) {
  const [viewing, setViewing] = useState<AnnouncementAttachment | null>(null)
  const download = useMutation({
    mutationFn: (attachmentId: string) =>
      attachmentDownload(announcementId, attachmentId),
    onSuccess: (data) => openTrustedDownload(data.download_url),
    onError: (error) => toast.error(error.message),
  })

  if (!attachments.length)
    return emptyText ? (
      <p className="mt-3 text-sm text-muted-foreground">{emptyText}</p>
    ) : null

  return (
    <>
      <ul className="mt-3 grid gap-3 md:grid-cols-2">
        {attachments.map((item) => {
          const Icon = item.mime_type.startsWith("image/")
            ? FileImage
            : FileText
          return (
            <li
              key={item.id}
              className="flex min-w-0 items-center gap-3 rounded-lg border bg-background p-3"
            >
              <span className="flex size-10 shrink-0 items-center justify-center rounded-md bg-muted text-muted-foreground">
                <Icon className="size-5" aria-hidden="true" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">{item.file_name}</p>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {fileKind(item.mime_type)} · {formatFileSize(item.file_size)}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-1">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  aria-label={`View ${item.file_name}`}
                  onClick={() => setViewing(item)}
                >
                  <Eye aria-hidden="true" />
                  View
                </Button>
                {onRemove ? (
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-sm"
                    aria-label={`Remove ${item.file_name}`}
                    title="Remove"
                    disabled={disabled}
                    onClick={() => onRemove(item)}
                  >
                    <X aria-hidden="true" />
                  </Button>
                ) : (
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    aria-label={`Download ${item.file_name}`}
                    title="Download"
                    disabled={download.isPending}
                    onClick={() => download.mutate(item.id)}
                  >
                    <Download aria-hidden="true" />
                  </Button>
                )}
              </div>
            </li>
          )
        })}
      </ul>

      <Dialog
        open={Boolean(viewing)}
        onOpenChange={(open) => {
          if (!open) setViewing(null)
        }}
      >
        {viewing && (
          <DialogContent className="flex h-[min(88dvh,860px)] flex-col gap-0 overflow-hidden p-0 sm:max-w-5xl">
            <DialogHeader className="shrink-0 border-b py-4 pr-14 pl-5">
              <DialogTitle className="truncate">
                {viewing.file_name}
              </DialogTitle>
              <DialogDescription>
                {fileKind(viewing.mime_type)} ·{" "}
                {formatFileSize(viewing.file_size)}
              </DialogDescription>
            </DialogHeader>
            <AttachmentPreview
              announcementId={announcementId}
              attachment={viewing}
              downloading={download.isPending}
              onDownload={() => download.mutate(viewing.id)}
            />
          </DialogContent>
        )}
      </Dialog>
    </>
  )
}

/**
 * Fills the viewer between its header and footer: images scale down to fit
 * without scrolling, PDFs use the browser's own viewer at page width.
 */
function AttachmentPreview({
  announcementId,
  attachment,
  downloading,
  onDownload,
}: {
  announcementId: string
  attachment: AnnouncementAttachment
  downloading: boolean
  onDownload: () => void
}) {
  const [imageFailed, setImageFailed] = useState(false)
  const isImage = attachment.mime_type.startsWith("image/")
  const query = useManagementQuery({
    queryKey: [
      "management",
      "document-preview",
      announcementId,
      attachment.id,
      attachment.created_at,
    ],
    queryFn: async ({ signal }) => {
      const result = await getDocumentUrl(
        `${attachmentPath(announcementId, attachment.id)}?preview=true`,
        signal
      )
      return validateDownloadUrl(result.download_url)
    },
  })
  const url = query.data
  const failed = Boolean(query.error) || imageFailed
  const retry = () => {
    setImageFailed(false)
    void query.refetch()
  }

  let body
  if (failed) {
    body = (
      <div
        role="alert"
        className="flex size-full flex-col items-center justify-center gap-3 p-8 text-center"
      >
        <span className="flex size-12 items-center justify-center rounded-full border bg-background text-muted-foreground">
          {isImage ? (
            <ImageOff className="size-5" aria-hidden="true" />
          ) : (
            <FileText className="size-5" aria-hidden="true" />
          )}
        </span>
        <p className="font-medium">This file couldn’t be shown</p>
        <p className="max-w-sm text-sm text-muted-foreground">
          {query.error
            ? managementError(query.error)
            : "The preview link may have expired. Try again, or download the file instead."}
        </p>
        <Button variant="outline" onClick={retry}>
          Try again
        </Button>
      </div>
    )
  } else if (!url) {
    body = (
      <div
        role="status"
        aria-label="Loading attachment"
        className="size-full p-6"
      >
        <Skeleton className="size-full" />
      </div>
    )
  } else if (isImage) {
    body = (
      <div className="flex size-full items-center justify-center p-4 sm:p-6">
        {/* eslint-disable-next-line @next/next/no-img-element -- Short-lived private storage link, never sent to an image optimizer. */}
        <img
          src={url}
          alt={attachment.file_name}
          referrerPolicy="no-referrer"
          onError={() => setImageFailed(true)}
          className="max-h-full max-w-full rounded-md object-contain shadow-sm ring-1 ring-foreground/10"
        />
      </div>
    )
  } else {
    const pdfUrl = new URL(url)
    pdfUrl.hash = "view=FitH&navpanes=0"
    body = (
      <iframe
        title="Attachment preview"
        src={pdfUrl.href}
        referrerPolicy="no-referrer"
        className="size-full border-0 bg-background"
      />
    )
  }

  return (
    <>
      <div className="min-h-0 flex-1 bg-muted/40">{body}</div>
      <div className="flex shrink-0 flex-wrap items-center justify-end gap-2 border-t px-5 py-3">
        {url && !failed && (
          <Button
            variant="ghost"
            nativeButton={false}
            role="link"
            render={
              <a
                href={url}
                target="_blank"
                rel="noopener noreferrer"
                referrerPolicy="no-referrer"
              />
            }
          >
            <ExternalLink aria-hidden="true" />
            Open in new tab
          </Button>
        )}
        <Button variant="outline" disabled={downloading} onClick={onDownload}>
          <Download aria-hidden="true" />
          {downloading ? "Preparing…" : "Download"}
        </Button>
      </div>
    </>
  )
}
