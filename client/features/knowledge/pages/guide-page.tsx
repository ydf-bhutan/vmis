"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import { useQueryClient } from "@tanstack/react-query"
import { Compass } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { GuideForm } from "../components/guide-form"
import { useGuide } from "../hooks/use-guides"
import { knowledgeKeys } from "../hooks/use-knowledge"

export function GuidePage({ guideId }: { guideId: string }) {
  const router = useRouter()
  const client = useQueryClient()
  const owner = useCurrentUser().data?.id
  const canManage = usePermissions().can("knowledge.manage")
  const query = useGuide(guideId)
  // A saved guide opens the form again with its new values.
  const [saves, setSaves] = useState(0)

  return (
    <main className="w-full p-5 pb-24 sm:p-7 sm:pb-24 lg:p-8 lg:pb-24">
      <CatalogEditorSection
        title={query.data?.title ?? "Platform guide"}
        description="Vimo uses this guide to explain VMIS. Changes count from the next question."
        icon={Compass}
        onClose={() => router.push("/dashboard/knowledge-base/guides")}
      >
        {query.isPending ? (
          <div role="status" aria-label="Loading guide" className="space-y-6">
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-14 w-full" />
            <Skeleton className="h-52 w-full" />
          </div>
        ) : query.isError ? (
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
        ) : (
          <GuideForm
            key={saves}
            guide={query.data}
            canManage={canManage}
            onSaved={(guide) => {
              client.setQueryData(
                [...knowledgeKeys.all, owner, "guide", guideId],
                guide
              )
              setSaves((count) => count + 1)
            }}
          />
        )}
      </CatalogEditorSection>
    </main>
  )
}
