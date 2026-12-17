"use client"

import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { AnnouncementForm } from "../components/announcement-form"
import {
  useAnnouncement,
  useAnnouncementOptions,
} from "../hooks/use-announcements"

function FormLoading() {
  return (
    <main className="w-full p-5 sm:p-7 lg:p-8">
      <div className="mx-auto w-full max-w-[900px] space-y-4">
        <Skeleton className="h-9 w-24" />
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-[520px] w-full" />
      </div>
    </main>
  )
}

function FormError({ message, retry }: { message: string; retry: () => void }) {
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

export function AnnouncementFormPage() {
  const options = useAnnouncementOptions()
  if (options.isPending) return <FormLoading />
  if (options.isError)
    return (
      <FormError
        message={options.error.message}
        retry={() => void options.refetch()}
      />
    )
  return <AnnouncementForm options={options.data} />
}

export function AnnouncementEditPage({
  announcementId,
}: {
  announcementId: string
}) {
  const options = useAnnouncementOptions()
  const record = useAnnouncement(announcementId)
  if (options.isPending || record.isPending) return <FormLoading />
  if (options.isError || record.isError)
    return (
      <FormError
        message={(options.error ?? record.error)?.message ?? "Unavailable."}
        retry={() => {
          void options.refetch()
          void record.refetch()
        }}
      />
    )
  if (record.data.status === "ARCHIVED")
    return (
      <FormError
        message="Archived announcements cannot be edited."
        retry={() => void record.refetch()}
      />
    )
  // The form reads the record once, so background refreshes keep unsaved work.
  return <AnnouncementForm options={options.data} record={record.data} />
}
