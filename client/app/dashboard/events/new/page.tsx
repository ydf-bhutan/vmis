import { EventFormPage } from "@/features/events/pages/event-form-page"

function isDateOnly(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
  const date = new Date(`${value}T00:00:00.000Z`)
  return (
    !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value
  )
}

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ start_date?: string | string[] }>
}) {
  const { start_date } = await searchParams
  return (
    <EventFormPage
      initialStartDate={
        typeof start_date === "string" && isDateOnly(start_date)
          ? start_date
          : undefined
      }
    />
  )
}
