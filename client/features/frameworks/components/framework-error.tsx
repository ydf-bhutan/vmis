"use client"

import { Button } from "@/components/ui/button"

type FrameworkErrorProps = {
  error: Error | null
  retry: () => void
  busy: boolean
}

export function FrameworkError({
  error,
  retry,
  busy,
}: FrameworkErrorProps) {
  return (
    <section
      role="alert"
      className="rounded-lg border border-border bg-card p-8 text-center"
    >
      <h2 className="font-semibold">Unable to load records</h2>

      <p className="mt-2 text-sm text-muted-foreground">
        {error?.message ?? "Please try again."}
      </p>

      <Button
        variant="outline"
        disabled={busy}
        onClick={retry}
        className="mt-4"
      >
        Try again
      </Button>
    </section>
  )
}