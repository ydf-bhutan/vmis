import { Suspense } from "react"
import { Skeleton } from "@/components/ui/skeleton"
import { LocationManagement } from "@/features/locations/components/location-management"

export default function Page() {
  return (
    <Suspense
      fallback={
        <div role="status" className="p-6">
          <Skeleton className="h-64 w-full" />
        </div>
      }
    >
      <LocationManagement />
    </Suspense>
  )
}
