"use client"

import { useState, type FormEvent } from "react"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Download, PencilLine } from "lucide-react"
import { toast } from "sonner"
import { FormActions } from "@/components/form-actions"
import { Button } from "@/components/ui/button"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { openDownload } from "@/lib/api/file-upload"
import { correctKnowledgeText, knowledgeDownload } from "../api/knowledge-api"
import { FormLoading, FormProblem } from "../components/form-states"
import { TextEditor } from "../components/text-editor"
import {
  knowledgeKeys,
  useKnowledge,
  useKnowledgeSections,
  useKnowledgeText,
} from "../hooks/use-knowledge"
import type { KnowledgeDocument, KnowledgeVersion } from "../types/knowledge"

const base = "/dashboard/knowledge-base"
const PAGE_SIZE = 10
const MAX_TEXT = 1_000_000

/** Corrects the text that was read from a file. */
export function KnowledgeTextPage({
  documentId,
  versionId,
  section,
}: {
  documentId: string
  versionId?: string
  /** Position of the section to open. */
  section?: number
}) {
  const canManage = usePermissions().can("knowledge.manage")
  const record = useKnowledge(documentId)
  const version =
    record.data?.versions.find((item) => item.id === versionId) ??
    record.data?.versions.find((item) => item.status === "READY")
  const isFile = record.data?.kind === "FILE"
  const text = useKnowledgeText(
    documentId,
    canManage && isFile ? version?.id : undefined
  )
  const nearby = useKnowledgeSections(
    documentId,
    section === undefined ? "" : (version?.id ?? ""),
    version?.processed_at ?? null,
    Math.floor((section ?? 0) / PAGE_SIZE) + 1
  )

  const failed = [record, text].find((query) => query.isError)
  if (failed)
    return (
      <FormProblem
        message={failed.error?.message ?? "Unavailable."}
        retry={() => void failed.refetch()}
      />
    )
  const problem =
    record.data &&
    (!isFile
      ? "Change the text of an article by editing it."
      : record.data.status === "ARCHIVED"
        ? "Restore this document before changing it."
        : !canManage
          ? "You do not have permission to change this document."
          : !version
            ? "The text can be changed after it has been read."
            : "")
  if (problem)
    return <FormProblem message={problem} retry={() => void record.refetch()} />
  // Without its headings the editor still opens, at the top.
  const finding =
    section !== undefined && nearby.isPending && nearby.fetchStatus !== "idle"
  if (!record.data || !version || !text.data || finding) return <FormLoading />
  return (
    <TextForm
      document={record.data}
      version={version}
      text={text.data.content}
      section={
        nearby.data?.data.find((item) => item.position === section)?.headings
      }
    />
  )
}

function TextForm({
  document,
  version,
  text,
  section,
}: {
  document: KnowledgeDocument
  version: KnowledgeVersion
  text: string
  section?: string[]
}) {
  const router = useRouter()
  const client = useQueryClient()
  // What this correction started from, so background refreshes change nothing.
  const [opened] = useState({ text, latest: document.latest_version.id })
  const [content, setContent] = useState(opened.text)
  const [error, setError] = useState("")
  const back = `${base}/${document.id}`

  const save = useMutation({
    mutationFn: () =>
      correctKnowledgeText(
        document.id,
        version.id,
        content.trim(),
        opened.latest
      ),
    onSuccess: async (saved) => {
      await client.invalidateQueries({ queryKey: knowledgeKeys.all })
      toast.success(
        `Saved as version ${saved.latest_version.number}. Check it, then publish it.`
      )
      router.push(back)
    },
    onError: (problem) => toast.error(problem.message),
  })
  const original = useMutation({
    mutationFn: () => knowledgeDownload(document.id, version.id),
    onSuccess: ({ download_url }) =>
      openDownload(download_url, { keepPage: true }),
    onError: (problem) => toast.error(problem.message),
  })
  const busy = save.isPending || save.isSuccess

  function submit(event: FormEvent) {
    event.preventDefault()
    const length = content.trim().length
    const problem =
      length < 20
        ? "Write at least 20 characters."
        : length > MAX_TEXT
          ? "This text is too long. Change the file and replace it instead."
          : ""
    setError(problem)
    if (!problem) save.mutate()
  }

  return (
    <main className="w-full p-5 pb-24 sm:p-7 sm:pb-24 lg:p-8 lg:pb-24">
      <CatalogEditorSection
        title="Edit text"
        description={`Fix what is missing, broken or read wrongly in “${document.title}”. The file itself does not change, and Vimo uses your text after you publish it.`}
        icon={PencilLine}
        pending={save.isPending}
        onClose={() => router.push(back)}
      >
        <form className="space-y-6" onSubmit={submit} noValidate>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-card p-4">
            <div className="min-w-0">
              <p className="text-sm font-medium [overflow-wrap:anywhere]">
                {version.file_name}
              </p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                Compare the text with the original while you edit.
              </p>
            </div>
            <Button
              type="button"
              variant="outline"
              loading={original.isPending}
              onClick={() => original.mutate()}
            >
              <Download aria-hidden="true" /> Download original
            </Button>
          </div>
          <TextEditor
            label="Text"
            value={content}
            section={section}
            error={error}
            disabled={busy}
            help={
              version.page_count
                ? "The page lines show where the text below them is in the file. Vimo uses them to name its source."
                : "Vimo finds answers by heading, and reads tables by their column names."
            }
            onChange={(next) => {
              setContent(next)
              setError("")
            }}
          />
          <FormActions
            changes={{
              dirty: content !== opened.text,
              discard() {
                const mine = content
                setContent(opened.text)
                setError("")
                return () => setContent(mine)
              },
            }}
            pending={save.isPending}
            saved={save.isSuccess}
            submitLabel="Save as new version"
          />
        </form>
      </CatalogEditorSection>
    </main>
  )
}
