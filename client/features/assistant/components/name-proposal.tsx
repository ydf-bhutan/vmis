"use client"

import { useState } from "react"
import { useQueryClient } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import { managementError } from "@/features/management/lib/workflow"
import type { NameProposal } from "../api/chat-stream"

export function NameChangeProposal({
  proposal,
  status,
  onDecision,
}: {
  proposal: NameProposal
  status?: "applied" | "rejected" | "expired"
  onDecision: (status: "applied" | "rejected") => void
}) {
  const client = useQueryClient()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function decide(approve: boolean) {
    if (busy) return
    setBusy(true)
    setError("")
    try {
      const result = await authenticatedApiRequest<{
        data: { status: string }
      }>(
        `/api/v1/assistant/name-proposals/${encodeURIComponent(proposal.proposal_id)}/${approve ? "approve" : "reject"}`,
        { method: "POST" }
      )
      const expected = approve ? "applied" : "rejected"
      if (result.data.status !== expected)
        throw new Error("Unexpected action status.")
      onDecision(expected)
      if (approve) void client.invalidateQueries().catch(() => undefined)
    } catch (cause) {
      setError(managementError(cause))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section
      aria-label="Review name change"
      className="mt-4 space-y-2 border-t pt-3 text-sm"
    >
      <p className="font-semibold">Review name change</p>
      <p>Account: {proposal.username}</p>
      <p>Current name: {proposal.current_name || "Not set"}</p>
      <p>New name: {proposal.proposed_name}</p>
      {!status ? (
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            onClick={() => void decide(true)}
            disabled={busy}
          >
            Confirm name change
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={() => void decide(false)}
            disabled={busy}
          >
            Reject
          </Button>
        </div>
      ) : (
        <p role="status">
          {status === "applied"
            ? "Confirmed"
            : status === "expired"
              ? "Expired"
              : "Rejected"}
        </p>
      )}
      {error && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
    </section>
  )
}
