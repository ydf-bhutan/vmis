"use client"

import Link from "next/link"
import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  cancelAction,
  confirmAction,
  type AssistantAction,
  type AssistantActionStatus,
} from "../api/actions"

const statusLabels: Record<AssistantActionStatus, string> = {
  pending: "Awaiting your confirmation",
  executing: "In progress",
  completed: "Done",
  failed: "Not completed",
  cancelled: "Cancelled",
  expired: "Expired",
  interrupted: "Check status",
}

const statusNotes: Partial<Record<AssistantActionStatus, string>> = {
  cancelled: "Nothing was changed.",
  expired:
    "This offer expired without changes. Ask Vimo again if you still need it.",
  interrupted:
    "The change may not have finished. Check the page before asking Vimo again.",
}

function isInternal(href: string | null | undefined): href is string {
  return !!href && href.startsWith("/dashboard") && !href.startsWith("//")
}

export function ActionCard({
  action,
  onChange,
  disabled = false,
}: {
  action: AssistantAction
  onChange: (action: AssistantAction) => void
  disabled?: boolean
}) {
  const client = useQueryClient()
  const [error, setError] = useState("")
  // The server derives expiry too; this only avoids offering a stale button.
  const [openedAt] = useState(() => Date.now())
  const status: AssistantActionStatus =
    action.status === "pending" && Date.parse(action.expires_at) <= openedAt
      ? "expired"
      : action.status
  const decision = useMutation({
    mutationFn: (choice: "confirm" | "cancel") =>
      choice === "confirm" ? confirmAction(action.id) : cancelAction(action.id),
    onMutate: () => setError(""),
    onSuccess: (next, choice) => {
      onChange(next)
      if (choice === "confirm" && next.status === "completed") {
        toast.success(next.result?.message ?? "Done")
        // A confirmed change can affect any page; Vimo's own data is current.
        void client.invalidateQueries({
          predicate: (query) => query.queryKey[0] !== "vimo",
        })
      }
    },
    onError: (cause) =>
      setError(
        cause instanceof Error && cause.message
          ? cause.message
          : "Could not update this change. Please try again."
      ),
  })
  const pending = status === "pending"
  const result = action.result
  const note = statusNotes[status]

  return (
    <section
      aria-label={`Proposed change: ${action.title}`}
      className="mt-3 rounded-xl border bg-card p-4 text-sm"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="font-medium">{action.title}</h3>
        <StatusBadge>{statusLabels[status]}</StatusBadge>
      </div>
      <p className="mt-1 leading-6 text-muted-foreground">{action.summary}</p>
      {action.details.length > 0 && (
        <dl className="mt-3 grid gap-x-4 gap-y-1.5 sm:grid-cols-[max-content_1fr]">
          {action.details.map((detail) => (
            <div key={detail.label} className="contents">
              <dt className="text-muted-foreground">{detail.label}</dt>
              <dd className="[overflow-wrap:anywhere] whitespace-pre-wrap">
                {detail.value}
              </dd>
            </div>
          ))}
        </dl>
      )}
      {result && (
        <p className="mt-3 leading-6" role="status">
          {result.message}
        </p>
      )}
      {note && !result && (
        <p className="mt-3 leading-6 text-muted-foreground">{note}</p>
      )}
      {error && (
        <p className="mt-3 leading-6 text-destructive" role="alert">
          {error}
        </p>
      )}
      {(pending || isInternal(result?.href)) && (
        <div className="mt-3 flex flex-wrap gap-2">
          {pending && (
            <>
              <Button
                size="sm"
                disabled={disabled || decision.isPending}
                onClick={() => decision.mutate("confirm")}
              >
                {decision.isPending && decision.variables === "confirm"
                  ? "Working…"
                  : action.confirm_label}
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={decision.isPending}
                onClick={() => decision.mutate("cancel")}
              >
                Cancel
              </Button>
            </>
          )}
          {result && isInternal(result.href) && (
            <Button
              size="sm"
              variant="outline"
              nativeButton={false}
              render={<Link href={result.href} prefetch={false} />}
            >
              {result.link_label ?? "Open"}
            </Button>
          )}
        </div>
      )}
    </section>
  )
}
