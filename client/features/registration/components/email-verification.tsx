"use client"

import { useRef, useState } from "react"
import { Mail } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { registrationRequest } from "@/features/registration/api/registration-api"
import type { Verification } from "@/features/registration/types/api"

export function EmailVerification({
  email,
  onVerified,
}: {
  email: string
  onVerified: () => void
}) {
  const [challenge, setChallenge] = useState<Verification | null>(null)
  const [token, setToken] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const pending = useRef(false)
  async function request() {
    if (pending.current) return
    pending.current = true
    setBusy(true)
    setError(null)
    try {
      const result = await registrationRequest<Verification>(
        "/auth/email-verification/request",
        "POST"
      )
      if (result.email_verified) {
        onVerified()
        return
      }
      setChallenge(result)
      setToken("")
      setNotice(
        "A verification email has been requested. Check your inbox and spam folder, then paste the token below."
      )
    } catch (problem) {
      setError(
        problem instanceof Error
          ? problem.message
          : "Unable to request verification."
      )
    } finally {
      pending.current = false
      setBusy(false)
    }
  }
  async function confirm() {
    if (pending.current || !challenge?.verification_id) return
    if (!/^[a-fA-F0-9]{64}$/.test(token.trim())) {
      setError("Paste the complete verification token from your email.")
      return
    }
    pending.current = true
    setBusy(true)
    setError(null)
    try {
      await registrationRequest<Verification>(
        "/auth/email-verification/confirm",
        "POST",
        { verification_id: challenge.verification_id, token: token.trim() }
      )
      setToken("")
      onVerified()
    } catch (problem) {
      setError(
        problem instanceof Error ? problem.message : "Verification failed."
      )
    } finally {
      pending.current = false
      setBusy(false)
    }
  }
  return (
    <div className="space-y-5">
      <div className="rounded-xl border bg-muted/25 p-5 text-center">
        <Mail
          aria-hidden="true"
          className="mx-auto mb-3 size-7 text-primary-text"
        />
        <p className="text-sm font-medium">Confirm your email address</p>
        <p className="mt-2 text-sm break-all text-muted-foreground">{email}</p>
      </div>
      {notice && (
        <Alert role="status">
          <AlertDescription>{notice}</AlertDescription>
        </Alert>
      )}
      {error && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <Button
        type="button"
        variant="outline"
        disabled={busy}
        onClick={() => void request()}
      >
        {busy
          ? "Please wait…"
          : challenge
            ? "Request a new email"
            : "Send verification email"}
      </Button>
      {challenge && (
        <>
          <Field>
            <FieldLabel htmlFor="verification-token">
              Verification token
            </FieldLabel>
            <Input
              id="verification-token"
              value={token}
              onChange={(event) => setToken(event.target.value)}
              autoComplete="one-time-code"
              maxLength={128}
              disabled={busy}
              aria-describedby="verification-token-help"
            />
            <FieldDescription id="verification-token-help">
              Use the token in the most recent verification email.
            </FieldDescription>
          </Field>
          <Button
            type="button"
            disabled={busy || !token.trim()}
            onClick={() => void confirm()}
          >
            {busy ? "Verifying…" : "Verify email"}
          </Button>
        </>
      )}
    </div>
  )
}
