"use client"

import { Skeleton } from "@/components/ui/skeleton"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { AdminFeedbackPage } from "./admin-feedback-page"
import { UserFeedbackPage } from "./user-feedback-page"

export function FeedbackPage() {
  const access = usePermissions()
  if (access.isLoading)
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="mt-6 h-72 w-full" />
      </main>
    )
  return access.can("feedback.view") ? (
    <AdminFeedbackPage />
  ) : (
    <UserFeedbackPage />
  )
}
