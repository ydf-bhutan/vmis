"use client"

import { useState, type ReactNode } from "react"
import Link from "next/link"
import { ChevronRight, Pencil } from "lucide-react"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Skeleton } from "@/components/ui/skeleton"
import { AssistantMarkdown } from "@/features/assistant/components/assistant-markdown"
import { useKnowledgeSections } from "../hooks/use-knowledge"
import { pagesLabel } from "../lib/wording"
import type { KnowledgeSection, KnowledgeVersion } from "../types/knowledge"

/** Made from the headings by the server, so it is not edited. */
const contents = "Contents of this document"

export function SectionPath({
  headings,
  pages,
  fallback = "Introduction",
  action,
}: {
  headings: string[]
  pages?: string
  fallback?: string
  action?: ReactNode
}) {
  const path = headings.length ? headings : [fallback]
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
      <h3 className="flex min-w-0 flex-wrap items-center gap-x-1 text-sm font-semibold">
        {path.map((heading, index) => (
          <span
            key={index}
            className="flex min-w-0 items-center gap-1 [overflow-wrap:anywhere]"
          >
            {index > 0 && (
              <ChevronRight
                aria-hidden="true"
                className="size-3.5 shrink-0 text-muted-foreground"
              />
            )}
            {heading}
          </span>
        ))}
      </h3>
      {(pages || action) && (
        <span className="flex items-center gap-1 text-xs text-muted-foreground tabular-nums">
          {pages}
          {action}
        </span>
      )}
    </div>
  )
}

/** The text of one version, in the same sections Vimo reads. */
export function DocumentText({
  documentId,
  version,
  editHref,
}: {
  documentId: string
  version: KnowledgeVersion
  /** Where a section can be corrected, for those who may. */
  editHref?: (section: KnowledgeSection) => string
}) {
  const [page, setPage] = useState(1)
  const query = useKnowledgeSections(
    documentId,
    version.id,
    version.processed_at,
    page
  )
  if (query.isPending)
    return (
      <div role="status" aria-label="Loading text" className="space-y-3">
        <Skeleton className="h-5 w-1/3" />
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-5 w-1/4" />
        <Skeleton className="h-24 w-full" />
      </div>
    )
  if (query.isError)
    return (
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
    )
  return (
    <div
      className="overflow-hidden rounded-lg border bg-card"
      aria-busy={query.isPlaceholderData}
    >
      <ol className="divide-y">
        {query.data.data.map((section) => (
          <li key={section.id} className="space-y-3 px-4 py-5 sm:px-6">
            <SectionPath
              headings={section.headings}
              pages={pagesLabel(section.page_start, section.page_end)}
              action={
                editHref &&
                section.headings[0] !== contents && (
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    nativeButton={false}
                    aria-label={`Edit ${section.headings.at(-1) ?? "introduction"}`}
                    render={<Link href={editHref(section)} prefetch={false} />}
                  >
                    <Pencil aria-hidden="true" />
                  </Button>
                )
              }
            />
            <AssistantMarkdown content={section.content} />
          </li>
        ))}
      </ol>
      {query.data.meta.total_pages > 1 && (
        <DataTablePagination
          page={page}
          pageSize={query.data.meta.page_size}
          totalItems={query.data.meta.total_items}
          onPageChange={setPage}
        />
      )}
    </div>
  )
}
