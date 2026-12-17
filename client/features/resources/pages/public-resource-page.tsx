"use client"

import Link from "next/link"
import { useMutation } from "@tanstack/react-query"
import { ArrowLeft, Download, ExternalLink, FileText } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { ApiError } from "@/lib/api/http"
import { publicResourceDownload } from "../api/public-resources-api"
import { openResourceDownload } from "../api/resources-api"
import {
  usePublicResource,
  usePublicResourcePreview,
} from "../hooks/use-public-resources"
import type { PublicResource } from "../types/resource"

export function PublicResourcePage({
  resourceId,
  initialResource,
}: {
  resourceId: string
  initialResource?: PublicResource
}) {
  const query = usePublicResource(resourceId, true, initialResource)
  const download = useMutation({
    mutationFn: async (attachmentId: string) => {
      const result = await publicResourceDownload(resourceId, attachmentId)
      openResourceDownload(result.download_url)
    },
    onError: (error) =>
      toast.error(
        error instanceof ApiError && error.status === 404
          ? "This resource is no longer available."
          : "The download could not be started. Please try again."
      ),
  })
  const record = query.data
  const video = record?.youtube_video_id
  const firstPdf = record?.attachments.find(
    (attachment) => attachment.mime_type === "application/pdf"
  )
  const pdfPreview = usePublicResourcePreview(resourceId, firstPdf?.id ?? "")
  return (
    <main className="min-h-[60vh] px-5 pt-28 pb-16 sm:px-8 sm:pt-36">
      <div className="mx-auto max-w-4xl space-y-8">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/resources#resource-library" />}
        >
          <ArrowLeft aria-hidden="true" /> Back to resources
        </Button>
        {query.isPending ? (
          <div
            role="status"
            aria-label="Loading resource"
            className="space-y-4"
          >
            <Skeleton className="h-12 w-2/3" />
            <Skeleton className="h-64 w-full" />
          </div>
        ) : query.isError ? (
          <div role="alert" className="space-y-3">
            <h1 className="text-2xl font-semibold">
              {query.error instanceof ApiError && query.error.status === 404
                ? "Resource unavailable"
                : "Resource could not be loaded"}
            </h1>
            <p className="text-muted-foreground">
              {query.error instanceof ApiError && query.error.status === 404
                ? "This resource may have been removed or is no longer public."
                : "Please try again in a moment."}
            </p>
            <Button variant="outline" onClick={() => void query.refetch()}>
              Try again
            </Button>
          </div>
        ) : record ? (
          <>
            <header className="space-y-3">
              <p className="text-sm font-medium text-primary">
                {record.category.name}
              </p>
              <h1 className="text-3xl leading-tight font-semibold tracking-tight break-words sm:text-4xl">
                {record.name}
              </h1>
              <p className="text-sm text-muted-foreground">
                <time dateTime={record.resource_date}>
                  {new Date(
                    `${record.resource_date}T00:00:00`
                  ).toLocaleDateString("en-GB", {
                    day: "numeric",
                    month: "long",
                    year: "numeric",
                  })}
                </time>
              </p>
            </header>
            {video && (
              <section aria-label="Resource video" className="space-y-3">
                <div className="aspect-video overflow-hidden rounded-xl bg-muted">
                  <iframe
                    className="size-full"
                    src={`https://www.youtube-nocookie.com/embed/${video}`}
                    title={`${record.name} video`}
                    loading="lazy"
                    referrerPolicy="strict-origin-when-cross-origin"
                    allow="encrypted-media; picture-in-picture; fullscreen"
                    allowFullScreen
                  />
                </div>
                <Button
                  variant="link"
                  nativeButton={false}
                  render={
                    <a
                      href={`https://www.youtube.com/watch?v=${video}`}
                      target="_blank"
                      rel="noopener noreferrer"
                    />
                  }
                  className="px-0"
                >
                  Open on YouTube <ExternalLink aria-hidden="true" />
                </Button>
              </section>
            )}
            {record.description && (
              <section
                aria-label="About this resource"
                className="prose max-w-none break-words text-foreground"
                dangerouslySetInnerHTML={{ __html: record.description }}
              />
            )}
            {record.learning_platform_url && (
              <section className="space-y-4 rounded-xl border bg-card p-5 sm:p-6">
                <h2 className="text-xl font-semibold">Learning platform</h2>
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
                >
                  Visit learning platform <ExternalLink aria-hidden="true" />
                </Button>
              </section>
            )}
            {firstPdf && (
              <section
                aria-labelledby="public-resource-reader-title"
                className="space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2
                    id="public-resource-reader-title"
                    className="text-xl font-semibold"
                  >
                    Read document
                  </h2>
                  {pdfPreview.data && !pdfPreview.isError && (
                    <Button
                      variant="outline"
                      nativeButton={false}
                      role="link"
                      render={
                        <a
                          href={pdfPreview.data.download_url}
                          target="_blank"
                          rel="noopener noreferrer"
                        />
                      }
                    >
                      Open PDF <ExternalLink aria-hidden="true" />
                    </Button>
                  )}
                </div>
                {pdfPreview.isPending ? (
                  <div role="status" aria-label="Loading document preview">
                    <Skeleton className="h-[clamp(18rem,65svh,52rem)] w-full rounded-xl" />
                  </div>
                ) : pdfPreview.data && !pdfPreview.isError ? (
                  <iframe
                    src={pdfPreview.data.download_url}
                    title={`Read ${firstPdf.file_name}`}
                    referrerPolicy="no-referrer"
                    className="h-[clamp(18rem,65svh,52rem)] w-full rounded-xl border bg-muted"
                    loading="lazy"
                  />
                ) : (
                  <div role="alert" className="space-y-3 rounded-xl border p-5">
                    <p className="text-sm text-muted-foreground">
                      The document preview could not be loaded. You can still
                      download the file below.
                    </p>
                    <Button
                      variant="outline"
                      onClick={() => void pdfPreview.refetch()}
                    >
                      Try preview again
                    </Button>
                  </div>
                )}
              </section>
            )}
            {record.attachments.length > 0 && (
              <section
                className="space-y-4"
                aria-labelledby="public-resource-documents"
              >
                <h2
                  id="public-resource-documents"
                  className="text-xl font-semibold"
                >
                  Documents
                </h2>
                <ul className="divide-y rounded-xl border bg-card px-5 sm:px-6">
                  {record.attachments.map((attachment) => (
                    <li
                      key={attachment.id}
                      className="flex min-w-0 flex-wrap items-center gap-3 py-5"
                    >
                      <FileText
                        aria-hidden="true"
                        className="size-5 shrink-0 text-muted-foreground"
                      />
                      <div className="min-w-0 flex-1 basis-40">
                        <p className="text-sm font-medium break-words">
                          {attachment.file_name}
                        </p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          {attachment.file_size >= 1048576
                            ? `${(attachment.file_size / 1048576).toFixed(1)} MB`
                            : `${Math.max(1, Math.round(attachment.file_size / 1024))} KB`}
                        </p>
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={download.isPending}
                        onClick={() => download.mutate(attachment.id)}
                        aria-label={`Download ${attachment.file_name}`}
                      >
                        <Download aria-hidden="true" />{" "}
                        {download.isPending &&
                        download.variables === attachment.id
                          ? "Preparing…"
                          : "Download"}
                      </Button>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </>
        ) : null}
      </div>
    </main>
  )
}
