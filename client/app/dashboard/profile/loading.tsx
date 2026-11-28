import { Skeleton } from "@/components/ui/skeleton"
export default function Loading() {
  return (
    <div
      className="mx-auto w-full max-w-[900px] space-y-6 p-5 sm:p-7 lg:p-8"
      role="status"
      aria-label="Loading your profile"
    >
      <Skeleton className="h-7 w-40" />
      <Skeleton className="h-32 w-full" />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <Skeleton className="h-80 w-full" />
        <Skeleton className="h-60 w-full" />
      </div>
    </div>
  )
}
