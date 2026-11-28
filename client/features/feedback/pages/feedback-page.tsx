"use client"

import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { AdminFeedbackPage } from "./admin-feedback-page"
import { UserFeedbackPage } from "./user-feedback-page"
import { FeedbackSettingsPage } from "./feedback-settings-page"

export function FeedbackPage() {
  const access = usePermissions()
  if (access.isLoading)
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="mt-6 h-72 w-full" />
      </main>
    )
  if (access.can("feedback.view")) return <AdminFeedbackPage />
  if (access.can("feedback.settings.manage"))
    return (
      <Tabs
        defaultValue="manage"
        className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8"
      >
        <TabsList>
          <TabsTrigger value="manage">Manage questions</TabsTrigger>
          <TabsTrigger value="feedback">Your feedback</TabsTrigger>
        </TabsList>
        <TabsContent value="manage" className="mt-6" keepMounted>
          <FeedbackSettingsPage embedded />
        </TabsContent>
        <TabsContent value="feedback" className="mt-6">
          <UserFeedbackPage embedded />
        </TabsContent>
      </Tabs>
    )
  return <UserFeedbackPage />
}
