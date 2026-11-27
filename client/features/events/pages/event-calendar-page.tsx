"use client"

import dynamic from "next/dynamic"
import { CalendarDays } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Skeleton } from "@/components/ui/skeleton"
import { PermissionGate } from "@/features/permissions/components/permission-gate"

const EventCalendar = dynamic(
  () =>
    import("../components/event-calendar").then(
      (module) => module.EventCalendar
    ),
  {
    ssr: false,
    loading: () => <Skeleton className="h-[620px] w-full rounded-xl" />,
  }
)

export function EventCalendarPage() {
  return (
    <PermissionGate permissions="events.read">
      <main className="mx-auto w-full max-w-[1500px] min-w-0 space-y-5 p-5 sm:p-7 lg:p-8">
        <header>
          <PageTitle icon={CalendarDays}>Event Calendar</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            Browse scheduled events and plan upcoming activities.
          </p>
        </header>
        <EventCalendar />
      </main>
    </PermissionGate>
  )
}
