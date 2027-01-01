"use client"

import { useState } from "react"
import Link from "next/link"
import {
  Archive,
  BookOpenCheck,
  Download,
  EllipsisVertical,
  Eye,
  Pencil,
  PencilLine,
  RotateCcw,
  Trash2,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { openDownload } from "@/lib/api/file-upload"
import {
  deleteKnowledge,
  knowledgeAction,
  knowledgeDownload,
} from "../api/knowledge-api"
import { useKnowledgeAction } from "../hooks/use-knowledge"
import type { KnowledgeSummary } from "../types/knowledge"
import { DeleteDocumentDialog } from "./delete-document-dialog"

/** What a manager can do with one document in the list. */
export function DocumentRowActions({ row }: { row: KnowledgeSummary }) {
  const [confirmDelete, setConfirmDelete] = useState(false)
  const archive = useKnowledgeAction(
    () => knowledgeAction(row.id, "archive"),
    "Archived. Vimo no longer uses it."
  )
  const restore = useKnowledgeAction(
    () => knowledgeAction(row.id, "restore"),
    "Document restored."
  )
  const remove = useKnowledgeAction(
    () => deleteKnowledge(row.id),
    "Document deleted.",
    () => setConfirmDelete(false)
  )
  const download = useKnowledgeAction(async () => {
    openDownload(
      (await knowledgeDownload(row.id, row.latest_version.id)).download_url
    )
  }, "Download started.")

  const page = `/dashboard/knowledge-base/${row.id}`
  const latest = row.latest_version
  const archived = row.status === "ARCHIVED"
  // Publishing needs a look at the text first, so it happens on the page.
  const waiting =
    !archived &&
    latest.status === "READY" &&
    latest.id !== row.published_version_id
  const hasText =
    latest.status === "READY" ||
    (latest.status === "FAILED" && row.published_version_id !== null)

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={`Actions for ${row.title}`}
              disabled={[archive, restore, remove, download].some(
                (action) => action.isPending
              )}
            />
          }
        >
          <EllipsisVertical aria-hidden="true" />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-max">
          <DropdownMenuItem render={<Link href={page} />}>
            {waiting ? (
              <>
                <BookOpenCheck aria-hidden="true" /> Check and publish
              </>
            ) : (
              <>
                <Eye aria-hidden="true" /> View
              </>
            )}
          </DropdownMenuItem>
          {!archived && (
            <DropdownMenuItem render={<Link href={`${page}/edit`} />}>
              <Pencil aria-hidden="true" /> Edit
            </DropdownMenuItem>
          )}
          {!archived && row.kind === "FILE" && hasText && (
            <DropdownMenuItem render={<Link href={`${page}/text`} />}>
              <PencilLine aria-hidden="true" /> Edit text
            </DropdownMenuItem>
          )}
          {latest.file_name && (
            <DropdownMenuItem onClick={() => download.mutate(undefined)}>
              <Download aria-hidden="true" /> Download original
            </DropdownMenuItem>
          )}
          <DropdownMenuSeparator />
          {archived ? (
            <DropdownMenuItem onClick={() => restore.mutate(undefined)}>
              <RotateCcw aria-hidden="true" /> Restore
            </DropdownMenuItem>
          ) : (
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
      <DeleteDocumentDialog
        title={row.title}
        open={confirmDelete}
        pending={remove.isPending}
        onClose={() => setConfirmDelete(false)}
        onConfirm={() => remove.mutate(undefined)}
      />
    </>
  )
}
