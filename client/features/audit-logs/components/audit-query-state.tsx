"use client"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { ApiError } from "@/lib/api/http"
export function AuditLoading() {
  return (
    <div
      role="status"
      aria-label="Loading audit records"
      className="space-y-4 rounded-lg border border-border bg-card p-5"
    >
      {Array.from({ length: 5 }, (_, i) => (
        <Skeleton key={i} className="h-10 w-full" />
      ))}
    </div>
  )
}
export function AuditError({
  error,
  retry,
  busy,
}: {
  error: Error | null
  retry: () => void
  busy: boolean
}) {
  const denied = error instanceof ApiError && error.status === 403
  return (
    <section
      role="alert"
      className="rounded-lg border border-border bg-card p-8 text-center"
    >
      <h2 className="font-semibold">
        {denied ? "Audit access restricted" : "Unable to load audit logs"}
      </h2>
      <p className="mt-2 text-sm text-muted-foreground">
        {denied
          ? "Your account needs the audit_logs.read permission. Contact an administrator."
          : error?.message || "Please try again."}
      </p>
      <Button
        variant="outline"
        className="mt-4"
        disabled={busy}
        onClick={retry}
      >
        Try again
      </Button>
    </section>
  )
}
