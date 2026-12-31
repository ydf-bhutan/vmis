"use client"

import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { KnowledgeForm } from "../components/knowledge-form"
import {
  useArticle,
  useKnowledge,
  useKnowledgeOptions,
} from "../hooks/use-knowledge"

function Loading() {
  return (
    <main className="w-full p-5 sm:p-7 lg:p-8">
      <div
        role="status"
        aria-label="Loading form"
        className="mx-auto w-full max-w-[900px] space-y-5"
      >
        <Skeleton className="h-9 w-24" />
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-40 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    </main>
  )
}

function Problem({ message, retry }: { message: string; retry: () => void }) {
  return (
    <main className="w-full p-5 sm:p-7 lg:p-8">
      <div
        role="alert"
        className="mx-auto w-full max-w-[900px] rounded-lg border bg-card p-5"
      >
        <p>{message}</p>
        <Button variant="outline" className="mt-3" onClick={retry}>
          Retry
        </Button>
      </div>
    </main>
  )
}

export function KnowledgeCreatePage() {
  const options = useKnowledgeOptions()
  if (options.isPending) return <Loading />
  if (options.isError)
    return (
      <Problem
        message={options.error.message}
        retry={() => void options.refetch()}
      />
    )
  return <KnowledgeForm options={options.data} />
}

export function KnowledgeEditPage({ documentId }: { documentId: string }) {
  const options = useKnowledgeOptions()
  const record = useKnowledge(documentId)
  const written = record.data?.kind === "ARTICLE"
  const article = useArticle(
    documentId,
    written ? record.data?.latest_version.id : undefined
  )
  const failed = [options, record, article].find((query) => query.isError)
  if (failed)
    return (
      <Problem
        message={failed.error?.message ?? "Unavailable."}
        retry={() => void failed.refetch()}
      />
    )
  if (!options.data || !record.data || (written && !article.data))
    return <Loading />
  if (record.data.status === "ARCHIVED")
    return (
      <Problem
        message="Restore this document before changing it."
        retry={() => void record.refetch()}
      />
    )
  // The form reads the record once, so background refreshes keep unsaved work.
  return (
    <KnowledgeForm
      options={options.data}
      record={record.data}
      article={article.data?.content}
    />
  )
}
