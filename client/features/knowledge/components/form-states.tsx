import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"

export function FormLoading() {
  return (
    <main className="w-full p-5 sm:p-7 lg:p-8">
      <div
        role="status"
        aria-label="Loading form"
        className="mx-auto w-full max-w-[900px] space-y-5"
      >
        <Skeleton className="h-9 w-24" />
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-40 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    </main>
  )
}

export function FormProblem({
  message,
  retry,
}: {
  message: string
  retry: () => void
}) {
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
