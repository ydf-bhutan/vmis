"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Send } from "lucide-react"

import { SettingsSection } from "@/components/settings"
import { Button } from "@/components/ui/button"
import { managementError } from "@/features/management/lib/workflow"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"

import {
  getTestEmail,
  sendTestEmail,
  type TestEmail as TestEmailResult,
} from "../api/email-settings-api"

function isWaiting(email: TestEmailResult) {
  return email.status === "PENDING" || email.status === "PROCESSING"
}

function outcome(email: TestEmailResult) {
  switch (email.status) {
    case "SENT":
      return `Sent to ${email.recipient_email}. Check the inbox and the spam folder.`
    case "FAILED":
      return `The test email could not be sent. ${email.problem ?? ""}`.trim()
    case "CANCELLED":
      return "The test email was cancelled."
    default:
      return email.problem
        ? `Not sent yet. ${email.problem} VMIS will keep trying.`
        : `Waiting to be sent to ${email.recipient_email}. This usually takes less than a minute.`
  }
}

export function TestEmail() {
  const user = useCurrentUser().data
  const client = useQueryClient()
  const send = useMutation({
    mutationFn: sendTestEmail,
    onSuccess: () =>
      client.invalidateQueries({
        queryKey: ["email-delivery", user?.id, "quota"],
      }),
  })
  const sent = send.data
  const status = useQuery({
    queryKey: ["email-delivery", user?.id, "test", sent?.id],
    queryFn: ({ signal }) => getTestEmail(sent!.id, signal),
    enabled: Boolean(sent),
    initialData: sent,
    refetchInterval: ({ state }) => {
      if (!state.data || !isWaiting(state.data)) return false
      return state.dataUpdateCount < 20 ? 3_000 : 30_000
    },
  })
  const email = sent && status.data
  const error = send.error ?? (sent ? status.error : null)

  return (
    <SettingsSection
      title="Test email"
      icon={Send}
      description={`Check that VMIS can send email. The test goes only to your own address${
        user?.email ? ` (${user.email})` : ""
      }. It uses the saved settings, so save any changes first.`}
    >
      <div className="flex flex-col items-start gap-3 px-4 py-4 @lg:flex-row @lg:items-center @lg:gap-4 @lg:px-5">
        <Button
          type="button"
          variant="outline"
          className="shrink-0"
          onClick={() => send.mutate()}
          disabled={send.isPending}
          focusableWhenDisabled
        >
          <Send />
          {send.isPending ? "Sending…" : "Send test email"}
        </Button>
        {/* Always present so that screen readers announce each change. */}
        <p role="status" className="min-w-0 text-sm [overflow-wrap:anywhere]">
          {email && !error ? outcome(email) : null}
        </p>
        {error && (
          <p role="alert" className="min-w-0 text-sm text-destructive">
            {managementError(error)}
          </p>
        )}
      </div>
    </SettingsSection>
  )
}
