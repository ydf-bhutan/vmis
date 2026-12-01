"use client"

import { useState } from "react"
import { ChevronDown } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { PrivateDocumentPreview } from "@/features/management/components/private-document-preview"

export function CoordinatorDocumentPreview({
  id,
  supportingFileId,
  pseaFileId,
  initialKind = "supporting",
  version,
}: {
  id: string
  supportingFileId: string | null
  pseaFileId: string | null
  initialKind?: "supporting" | "psea"
  version: string | number
}) {
  const [kind, setKind] = useState(initialKind)
  if (!supportingFileId && !pseaFileId)
    return (
      <p className="rounded-xl border bg-card p-5 text-sm text-muted-foreground">
        No documents were submitted.
      </p>
    )
  const selected =
    (supportingFileId && kind === "supporting") || !pseaFileId
      ? "supporting"
      : "psea"
  const label =
    selected === "supporting" ? "Expression of interest" : "PSEA certificate"
  return (
    <PrivateDocumentPreview
      label={label}
      fileId={(selected === "supporting" ? supportingFileId : pseaFileId)!}
      version={version}
      path={`/api/v1/coordinator-applications/${encodeURIComponent(id)}/supporting-document-url?${selected === "psea" ? "document_kind=psea&" : ""}preview=true`}
      headerControl={
        supportingFileId && pseaFileId ? (
          <DropdownMenu>
            <DropdownMenuTrigger
              render={
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label="Select document"
                />
              }
            >
              {label}
              <ChevronDown aria-hidden="true" />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" className="w-max min-w-48">
              <DropdownMenuItem onClick={() => setKind("supporting")}>
                Expression of interest
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => setKind("psea")}>
                PSEA certificate
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        ) : undefined
      }
    />
  )
}
