"use client"

import { useState, type ReactNode } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import {
  Archive,
  ArrowLeft,
  BookOpenText,
  ChevronDown,
  Download,
  Pencil,
  PencilLine,
  RotateCcw,
  Trash2,
} from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Skeleton } from "@/components/ui/skeleton"
import { StatusBadge } from "@/components/ui/status-badge"
import { Choice } from "@/features/locations/components/management-controls"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { openDownload } from "@/lib/api/file-upload"
import {
  deleteKnowledge,
  knowledgeAction,
  knowledgeDownload,
  publishKnowledge,
  retryKnowledgeVersion,
} from "../api/knowledge-api"
import { DeleteDocumentDialog } from "../components/delete-document-dialog"
import { DocumentState, VersionWarnings } from "../components/document-state"
import { DocumentText } from "../components/document-text"
import {
  useKnowledge,
  useKnowledgeAction,
  useKnowledgeOptions,
} from "../hooks/use-knowledge"
import { fileSize } from "../lib/files"
import {
  audienceLabel,
  formatDay,
  reviewDue,
  statusLabels,
  versionLabel,
} from "../lib/wording"
import type {
  KnowledgeDocument,
  KnowledgeSection,
  KnowledgeVersion,
} from "../types/knowledge"

const base = "/dashboard/knowledge-base"

export function KnowledgeDocumentPage({ documentId }: { documentId: string }) {
  const query = useKnowledge(documentId)
  return (
    <main className="w-full p-5 sm:p-7 lg:p-8">
      <div className="mx-auto w-full max-w-[900px]">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href={base} />}
        >
          <ArrowLeft aria-hidden="true" />
          Back
        </Button>
        {query.isPending ? (
          <div
            role="status"
            aria-label="Loading document"
            className="mt-6 space-y-6"
          >
            <Skeleton className="h-8 w-2/3 max-w-md" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-80 w-full" />
          </div>
        ) : query.isError ? (
          <div role="alert" className="mt-6 rounded-lg border bg-card p-5">
            <p>{query.error.message}</p>
            <Button
              variant="outline"
              className="mt-3"
              onClick={() => void query.refetch()}
            >
              Retry
            </Button>
          </div>
        ) : (
          <DocumentView document={query.data} />
        )}
      </div>
    </main>
  )
}

function DocumentView({ document }: { document: KnowledgeDocument }) {
  const router = useRouter()
  const canManage = usePermissions().can("knowledge.manage")
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [chosenId, setChosenId] = useState<string | null>(null)

  const readable = document.versions.filter((item) => item.status === "READY")
  const shown =
    readable.find((item) => item.id === chosenId) ?? readable.at(0) ?? null
  const archived = document.status === "ARCHIVED"
  const latest = document.latest_version

  const publish = useKnowledgeAction(
    (versionId: string) => publishKnowledge(document.id, versionId),
    "Published. Vimo can answer from it now."
  )
  const retry = useKnowledgeAction(
    () => retryKnowledgeVersion(document.id, latest.id),
    "Reading the document again."
  )
  const archive = useKnowledgeAction(
    () => knowledgeAction(document.id, "archive"),
    "Archived. Vimo no longer uses it."
  )
  const restore = useKnowledgeAction(
    () => knowledgeAction(document.id, "restore"),
    "Document restored."
  )
  const remove = useKnowledgeAction(
    () => deleteKnowledge(document.id),
    "Document deleted.",
    () => router.replace(base)
  )
  const download = useKnowledgeAction(async (version: KnowledgeVersion) => {
    openDownload(
      (await knowledgeDownload(document.id, version.id)).download_url
    )
  }, "Download started.")
  const busy = [publish, retry, archive, restore, remove].some(
    (action) => action.isPending
  )
  const original = shown ?? latest
  const canPublish =
    canManage &&
    !archived &&
    shown !== null &&
    shown.id !== document.published_version_id

  // The text that is shown becomes the start of a newer version.
  const editHref =
    canManage && !archived && shown && latest.status !== "PROCESSING"
      ? (section?: KnowledgeSection) =>
          document.kind === "ARTICLE"
            ? `${base}/${document.id}/edit`
            : `${base}/${document.id}/text?version=${shown.id}${
                section ? `&section=${section.position}` : ""
              }`
      : undefined

  return (
    <>
      <div className="mt-6 flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <PageTitle icon={BookOpenText}>{document.title}</PageTitle>
          <div className="mt-2">
            <StatusBadge>{statusLabels[document.status]}</StatusBadge>
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          {canPublish && (
            <Button
              loading={publish.isPending}
              disabled={busy}
              onClick={() => publish.mutate(shown.id)}
            >
              {document.published_version_id
                ? `Publish version ${shown.number}`
                : "Publish"}
            </Button>
          )}
          {canManage &&
            (archived ? (
              <Button
                variant="outline"
                loading={restore.isPending}
                disabled={busy}
                onClick={() => restore.mutate(undefined)}
              >
                <RotateCcw aria-hidden="true" /> Restore
              </Button>
            ) : (
              <Button
                variant="outline"
                disabled={busy}
                nativeButton={false}
                render={<Link href={`${base}/${document.id}/edit`} />}
              >
                <Pencil aria-hidden="true" /> Edit
              </Button>
            ))}
          {canManage ? (
            <DropdownMenu>
              <DropdownMenuTrigger
                render={<Button variant="outline" disabled={busy} />}
              >
                Other actions
                <ChevronDown aria-hidden="true" />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-max">
                {original.file_name && (
                  <DropdownMenuItem onClick={() => download.mutate(original)}>
                    <Download aria-hidden="true" /> Download original
                  </DropdownMenuItem>
                )}
                {!archived && (
                  <DropdownMenuItem onClick={() => archive.mutate(undefined)}>
                    <Archive aria-hidden="true" /> Archive
                  </DropdownMenuItem>
                )}
                <DropdownMenuItem
                  variant="destructive"
                  onClick={() => setConfirmDelete(true)}
                >
                  <Trash2 aria-hidden="true" /> Delete
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          ) : (
            original.file_name && (
              <Button
                variant="outline"
                disabled={download.isPending}
                onClick={() => download.mutate(original)}
              >
                <Download aria-hidden="true" /> Download original
              </Button>
            )
          )}
        </div>
      </div>

      <div className="mt-6 space-y-3">
        <DocumentState
          document={document}
          canManage={canManage}
          busy={busy}
          onRetry={() => retry.mutate(undefined)}
        />
        {shown && <VersionWarnings version={shown} />}
      </div>

      <Details document={document} version={original} />

      <section aria-labelledby="knowledge-text" className="mt-8 space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 id="knowledge-text" className="text-base font-semibold">
              What Vimo reads
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              {shown
                ? "Pictures, page headers and formatting are left out."
                : "The text appears here after the document has been read."}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {editHref && (
              <Button
                variant="outline"
                nativeButton={false}
                render={<Link href={editHref()} />}
              >
                <PencilLine aria-hidden="true" /> Edit text
              </Button>
            )}
            {readable.length > 1 && shown && (
              <Choice
                toolbar
                label="Version"
                value={shown.id}
                onChange={setChosenId}
                options={readable.map((item) => ({
                  value: item.id,
                  label: versionLabel(item, document.published_version_id),
                }))}
              />
            )}
          </div>
        </div>
        {shown && (
          <DocumentText
            key={shown.id}
            documentId={document.id}
            version={shown}
            editHref={editHref}
          />
        )}
      </section>

      <DeleteDocumentDialog
        title={document.title}
        open={confirmDelete}
        pending={remove.isPending}
        onClose={() => setConfirmDelete(false)}
        onConfirm={() => remove.mutate(undefined)}
      />
    </>
  )
}

function Details({
  document,
  version,
}: {
  document: KnowledgeDocument
  version: KnowledgeVersion
}) {
  const category = useKnowledgeOptions().data?.categories.find(
    (item) => item.value === document.category
  )?.label
  const review = document.review_date
    ? `${formatDay(document.review_date)}${reviewDue(document) ? " (review is due)" : ""}`
    : "Not set"
  const source =
    version.file_name === null
      ? "Article written here"
      : [
          version.file_name,
          version.file_size === null ? "" : fileSize(version.file_size),
          version.page_count === null ? "" : `${version.page_count} pages`,
        ]
          .filter(Boolean)
          .join(" · ")
  return (
    <dl className="mt-8 grid gap-x-8 gap-y-5 border-t pt-6 sm:grid-cols-2 lg:grid-cols-3">
      <Fact label="Used to answer">{audienceLabel(document)}</Fact>
      <Fact label="Category">{category ?? "—"}</Fact>
      <Fact label="Review by">{review}</Fact>
      <Fact label="Source">{source}</Fact>
      <Fact
        label={`Version ${version.number} ${version.corrected ? "corrected" : "added"}`}
      >
        {formatDay(version.created_at)}
        {version.created_by_name ? ` by ${version.created_by_name}` : ""}
      </Fact>
      <Fact label="Published">
        {document.published_at ? formatDay(document.published_at) : "Not yet"}
      </Fact>
    </dl>
  )
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-1 text-sm font-medium [overflow-wrap:anywhere]">
        {children}
      </dd>
    </div>
  )
}
