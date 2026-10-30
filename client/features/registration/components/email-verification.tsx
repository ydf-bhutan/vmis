"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import Link from "next/link"
import { Mail } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { registrationRequest } from "@/features/registration/api/registration-api"
import type { Verification } from "@/features/registration/types/api"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse } from "@/lib/api/types"

export function EmailVerification({
  email,
  onVerified,
  verificationToken,
}: {
  email: string
  onVerified: () => void | Promise<void>
  verificationToken?: string
}) {
  const [challenge, setChallenge] = useState<Verification | null>(null)
  const [token, setToken] = useState("")
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [verified, setVerified] = useState(false)
  const [clock, setClock] = useState(() => Date.now())
  useEffect(() => {
    if (!challenge) return
    const timer = setInterval(() => setClock(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [challenge])
  const cooldown = Math.max(
    0,
    Math.ceil(
      ((challenge?.resend_available_at
        ? Date.parse(challenge.resend_available_at)
        : 0) -
        clock) /
        1000
    )
  )
  const expired = Boolean(
    challenge?.expires_at && Date.parse(challenge.expires_at) <= clock
  )
  const pending = useRef(false)
  const autoRequested = useRef(false)
  const send = useCallback(
    async (path: string, body?: unknown): Promise<Verification> => {
      if (verificationToken)
        return (
          await apiRequest<ApiResponse<Verification>>(`/api/v1${path}`, {
            method: "POST",
            headers: { Authorization: `Bearer ${verificationToken}` },
            ...(body === undefined ? {} : { body: JSON.stringify(body) }),
          })
        ).data
      return registrationRequest<Verification>(path, "POST", body)
    },
    [verificationToken]
  )
  const request = useCallback(async () => {
    if (pending.current) return
    pending.current = true
    setBusy(true)
    setError(null)
    try {
      const result = await send("/auth/email-verification/request")
      if (result.email_verified) {
        setVerified(true)
        await onVerified()
        return
      }
      setChallenge(result)
      setClock(Date.now())
      setToken("")
      setNotice(
        "Your verification code has been requested. Check your inbox and spam folder, then enter the six-digit code below."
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
  }, [send, onVerified])
  useEffect(() => {
    if (autoRequested.current) return
    // Defer until mount settles so Strict Mode's setup/cleanup cycle sends once.
    const timer = setTimeout(() => {
      if (autoRequested.current) return
      autoRequested.current = true
      void request()
    }, 0)
    return () => clearTimeout(timer)
  }, [request])
  async function confirm() {
    if (pending.current || (!verified && !challenge?.verification_id)) return
    if (!verified && !/^[0-9]{6}$/.test(token)) {
      setError("Enter the six-digit verification code from your email.")
      return
    }
    pending.current = true
    setBusy(true)
    setError(null)
    try {
      if (!verified)
        await send("/auth/email-verification/confirm", {
          verification_id: challenge!.verification_id,
          code: token,
        })
      setVerified(true)
      setToken("")
      setNotice("Your email is verified. Completing sign-in...")
      await onVerified()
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
        disabled={busy || cooldown > 0 || verified}
        onClick={() => void request()}
      >
        {busy
          ? challenge
            ? "Please wait…"
            : "Sending code…"
          : cooldown > 0
            ? `Resend code in ${cooldown}s`
            : challenge
              ? "Resend code"
              : "Retry sending code"}
      </Button>
      {(challenge || verified) && (
        <>
          <Field>
            <FieldLabel htmlFor="verification-token">
              Verification code
            </FieldLabel>
            <Input
              id="verification-token"
              value={token}
              onChange={(event) =>
                setToken(event.target.value.replace(/\D/g, "").slice(0, 6))
              }
              autoComplete="one-time-code"
              inputMode="numeric"
              pattern="[0-9]{6}"
              maxLength={6}
              placeholder="000000"
              disabled={busy || verified || expired}
              aria-describedby="verification-token-help"
            />
            <FieldDescription id="verification-token-help">
              {verified
                ? "Email verified."
                : expired
                  ? "This code has expired. Request a new code."
                  : "Use the six-digit code in the latest email. Codes expire within 10 minutes."}
            </FieldDescription>
          </Field>
          <Button
            type="button"
            disabled={busy || (!verified && (token.length !== 6 || expired))}
            onClick={() => void confirm()}
          >
            {busy ? "Please wait…" : verified ? "Continue" : "Verify email"}
          </Button>
        </>
      )}
      <p className="text-sm text-muted-foreground">
        Your account becomes available after verification.{" "}
        <Link className="underline underline-offset-4" href="/login">
          Sign in again
        </Link>{" "}
        if your verification session expires.
      </p>
    </div>
  )
}
