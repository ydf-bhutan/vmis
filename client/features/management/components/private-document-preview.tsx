"use client"

import { FileText, ExternalLink, RefreshCw } from "lucide-react"
import type { ReactNode } from "react"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { getDocumentUrl } from "@/features/management/api/management-api"
import { useManagementQuery } from "@/features/management/hooks/use-management-mutation"
import {
  managementError,
  validateDownloadUrl,
} from "@/features/management/lib/workflow"

export function PrivateDocumentPreview({
  path,
  label,
  fileId,
  version,
  headerControl,
}: {
  path: string
  label: string
  fileId: string
  version: string | number
  headerControl?: ReactNode
}) {
  const query = useManagementQuery({
    queryKey: ["management", "document-preview", path, fileId, version],
    queryFn: async ({ signal }) => {
      const result = await getDocumentUrl(path, signal)
      return validateDownloadUrl(result.download_url)
    },
    enabled: Boolean(fileId),
  })
  const previewUrl = query.data ? new URL(query.data) : null
  if (previewUrl) previewUrl.hash = "view=FitH&navpanes=0"
  return (
    <section
      aria-label={label}
      className="min-w-0 overflow-hidden rounded-xl border bg-card"
    >
      <div className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <FileText className="size-4 text-muted-foreground" />{" "}
          {headerControl ?? label}
        </div>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Reload ${label.toLowerCase()}`}
            disabled={query.isFetching}
            onClick={() => void query.refetch()}
          >
            <RefreshCw
              className={query.isFetching ? "animate-spin" : undefined}
            />
          </Button>
          {query.data && !query.error && (
            <Button
              variant="outline"
              size="sm"
              nativeButton={false}
              role="link"
              render={
                <a
                  href={query.data}
                  target="_blank"
                  rel="noopener noreferrer"
                  referrerPolicy="no-referrer"
                />
              }
            >
              <ExternalLink />
              Open in new tab
            </Button>
          )}
        </div>
      </div>
      {query.error ? (
        <div
          className="flex h-[clamp(480px,78vh,900px)] flex-col items-center justify-center gap-3 p-8 text-center"
          role="alert"
        >
          <FileText className="size-8 text-muted-foreground" />
          <p className="font-medium">Unable to load the document</p>
          <p className="max-w-sm text-sm text-muted-foreground">
            {managementError(query.error)}
          </p>
          <Button variant="outline" onClick={() => void query.refetch()}>
            Try again
          </Button>
        </div>
      ) : query.isPending ? (
        <div
          role="status"
          aria-label={`Loading ${label.toLowerCase()}`}
          className="h-[clamp(480px,78vh,900px)] p-6"
        >
          <Skeleton className="size-full" />
        </div>
      ) : query.data ? (
        <div className="relative h-[clamp(480px,78vh,900px)] w-full">
          <iframe
            title={`${label} preview`}
            src={previewUrl?.href}
            referrerPolicy="no-referrer"
            className="absolute inset-0 size-full bg-card"
          />
        </div>
      ) : (
        <p className="p-6 text-sm text-muted-foreground">
          No document has been uploaded.
        </p>
      )}
    </section>
  )
}
