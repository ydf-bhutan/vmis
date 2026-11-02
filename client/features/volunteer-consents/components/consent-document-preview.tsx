"use client"
import { PrivateDocumentPreview } from "@/features/management/components/private-document-preview"
import type { ConsentMode } from "@/features/management/lib/workflow"

export function ConsentDocumentPreview({
  id,
  fileId,
  updatedAt,
  mode,
}: {
  id: string
  fileId: string
  updatedAt: string
  mode: ConsentMode | "owner"
}) {
  return (
    <PrivateDocumentPreview
      label="Consent form"
      fileId={fileId}
      version={updatedAt}
      path={
        mode === "owner"
          ? "/api/v1/me/volunteer-consent/document-url?preview=true"
          : `/api/v1/${mode}/volunteer-consents/${encodeURIComponent(id)}/document-url?preview=true`
      }
    />
  )
}
