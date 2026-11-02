import { Skeleton } from "@/components/ui/skeleton"

export function RegistrationFormSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading registration form"
      aria-live="polite"
      aria-busy="true"
      className="motion-reduce:[&_[data-slot=skeleton]]:animate-none"
    >
      <span className="sr-only">Loading registration form…</span>
      <div aria-hidden="true" className="space-y-6">
        <Skeleton className="h-6 w-2/3" />
        <div className="space-y-2">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-4/5" />
        </div>
        {Array.from({ length: 6 }, (_, index) => (
          <div key={index} className="space-y-2">
            <Skeleton className="h-4 w-28" />
            <Skeleton className="h-8 w-full" />
          </div>
        ))}
        <Skeleton className="h-8 w-32" />
      </div>
    </div>
  )
}
