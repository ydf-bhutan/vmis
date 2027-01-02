"use client"

import Link from "next/link"
import { useCallback, useEffect, useRef, useState } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { useTurnstile } from "@/features/auth/components/turnstile"
import { registrationRequest } from "@/features/registration/api/registration-api"
import type { Verification } from "@/features/registration/types/api"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse } from "@/lib/api/types"

export function EmailVerification({
  email,
  onVerified,
  verificationToken,
  initialChallenge,
}: {
  email: string
  onVerified: () => void | Promise<void>
  verificationToken?: string
  initialChallenge?: Verification | null
}) {
  // When the first code has already been sent, the security check is only
  // needed for a resend, so it runs then instead of on arrival.
  const { ready, getToken, renew, widget } = useTurnstile(
    initialChallenge ? null : "email_code"
  )
  const [challenge, setChallenge] = useState<Verification | null>(
    initialChallenge ?? null
  )
  const [token, setToken] = useState("")
  const [busy, setBusy] = useState(ready && !initialChallenge)
  const [sending, setSending] = useState(ready && !initialChallenge)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(
    initialChallenge
      ? "Check your inbox or spam folder for the latest code."
      : null
  )
  const [signInRequired, setSignInRequired] = useState(false)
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
  const input = useRef<HTMLInputElement>(null)
  const focusedChallenge = useRef<string | null>(null)
  useEffect(() => {
    if (
      !busy &&
      !verified &&
      challenge?.verification_id &&
      focusedChallenge.current !== challenge.verification_id
    ) {
      focusedChallenge.current = challenge.verification_id
      input.current?.focus()
    }
  }, [busy, verified, challenge?.verification_id])
  const autoRequested = useRef(Boolean(initialChallenge))
  const send = useCallback(
    async (
      path: string,
      body?: unknown,
      requiresCheck = false
    ): Promise<Verification> => {
      async function securityHeaders(): Promise<Record<string, string>> {
        const response = await getToken("email_code")
        return response ? { "X-Turnstile-Token": response } : {}
      }
      if (verificationToken)
        return (
          await apiRequest<ApiResponse<Verification>>(`/api/v1${path}`, {
            method: "POST",
            headers: {
              Authorization: `Bearer ${verificationToken}`,
              ...(requiresCheck ? await securityHeaders() : {}),
            },
            ...(body === undefined ? {} : { body: JSON.stringify(body) }),
          })
        ).data
      return requiresCheck
        ? registrationRequest<Verification>(path, "POST", body, securityHeaders)
        : registrationRequest<Verification>(path, "POST", body)
    },
    [getToken, verificationToken]
  )
  const request = useCallback(async () => {
    if (pending.current) return
    pending.current = true
    setBusy(true)
    setSending(true)
    setError(null)
    try {
      const result = await send(
        "/auth/email-verification/request",
        undefined,
        true
      )
      if (result.email_verified) {
        setVerified(true)
        await onVerified()
        return
      }
      setChallenge(result)
      setClock(Date.now())
      setToken("")
      setNotice("Check your inbox or spam folder for the latest code.")
    } catch (problem) {
      renew()
      setError(
        problem instanceof Error
          ? problem.message
          : "Unable to request verification."
      )
    } finally {
      pending.current = false
      setBusy(false)
      setSending(false)
    }
  }, [send, onVerified, renew])
  useEffect(() => {
    if (autoRequested.current || !ready) return
    // Defer until mount settles so Strict Mode's setup/cleanup cycle sends once.
    const timer = setTimeout(() => {
      if (autoRequested.current) return
      autoRequested.current = true
      void request()
    }, 0)
    return () => clearTimeout(timer)
  }, [ready, request])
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
      const result = !verified
        ? await send("/auth/email-verification/confirm", {
            verification_id: challenge!.verification_id,
            code: token,
          })
        : undefined
      if (result?.sign_in_required) {
        setToken("")
        setSignInRequired(true)
        return
      }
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
  const invalidCode = Boolean(error && challenge && !verified)
  if (signInRequired)
    return (
      <div className="space-y-3">
        <p>
          Your email is verified. Sign in with your authenticator app to
          continue.
        </p>
        <Button nativeButton={false} render={<Link href="/login" />}>
          Go to sign in
        </Button>
      </div>
    )

  return (
    <section
      aria-labelledby="email-verification-heading"
      className="w-full min-w-0 space-y-6"
    >
      <header className="space-y-2">
        <h2 id="email-verification-heading" className="text-base font-semibold">
          Verify your email
        </h2>
        <p className="text-sm leading-6 text-muted-foreground">
          Enter the six-digit code sent to{" "}
          <span className="font-medium break-words text-foreground">
            {email}
          </span>
          .{/* Kept mounted so screen readers announce each new notice. */}
          <span role="status">{notice ? ` ${notice}` : ""}</span>
        </p>
      </header>
      {error && (
        <Alert variant="destructive" role="alert">
          <AlertDescription id="verification-token-error">
            {error}
          </AlertDescription>
        </Alert>
      )}
      <Field>
        <FieldLabel htmlFor="verification-token">Verification code</FieldLabel>
        <Input
          ref={input}
          id="verification-token"
          type="text"
          value={token}
          onChange={(event) =>
            setToken(event.target.value.replace(/\D/g, "").slice(0, 6))
          }
          maxLength={6}
          pattern="[0-9]{6}"
          placeholder="Enter six-digit code"
          onPaste={(event) => {
            event.preventDefault()
            setToken(
              event.clipboardData.getData("text").replace(/\D/g, "").slice(0, 6)
            )
          }}
          autoComplete="one-time-code"
          inputMode="numeric"
          disabled={busy || verified || expired || !challenge}
          aria-invalid={invalidCode}
          aria-describedby={
            error
              ? "verification-token-error verification-token-help"
              : "verification-token-help"
          }
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault()
              void confirm()
            }
          }}
        />
        <FieldDescription id="verification-token-help">
          {verified
            ? "Email verified."
            : expired
              ? "This code has expired. Request a new code."
              : "The code expires within 10 minutes."}
        </FieldDescription>
      </Field>
      {widget}
      <div className="space-y-3">
        <Button
          type="button"
          className="w-full"
          loading={busy}
          disabled={
            busy || (!verified && (!challenge || token.length !== 6 || expired))
          }
          onClick={() => void confirm()}
        >
          {busy
            ? sending
              ? "Sending code…"
              : verified
                ? "Signing in…"
                : "Verifying…"
            : verified
              ? "Continue"
              : "Verify email"}
        </Button>
        <div className="text-sm text-muted-foreground">
          <div className="flex flex-wrap items-center gap-x-1">
            <span>Didn&apos;t receive a code?</span>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={busy || cooldown > 0 || verified || !ready}
              onClick={() => void request()}
            >
              {sending
                ? "Sending…"
                : cooldown > 0
                  ? `Resend code in ${cooldown}s`
                  : challenge
                    ? "Resend code"
                    : "Retry sending code"}
            </Button>
          </div>
        </div>
      </div>
    </section>
  )
}
