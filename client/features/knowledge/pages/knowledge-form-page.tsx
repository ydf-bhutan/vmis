"use client"

import { FormLoading, FormProblem } from "../components/form-states"
import { KnowledgeForm } from "../components/knowledge-form"
import {
  useKnowledge,
  useKnowledgeOptions,
  useKnowledgeText,
} from "../hooks/use-knowledge"

export function KnowledgeCreatePage() {
  const options = useKnowledgeOptions()
  if (options.isPending) return <FormLoading />
  if (options.isError)
    return (
      <FormProblem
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
  const article = useKnowledgeText(
    documentId,
    written ? record.data?.latest_version.id : undefined
  )
  const failed = [options, record, article].find((query) => query.isError)
  if (failed)
    return (
      <FormProblem
        message={failed.error?.message ?? "Unavailable."}
        retry={() => void failed.refetch()}
      />
    )
  if (!options.data || !record.data || (written && !article.data))
    return <FormLoading />
  if (record.data.status === "ARCHIVED")
    return (
      <FormProblem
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
