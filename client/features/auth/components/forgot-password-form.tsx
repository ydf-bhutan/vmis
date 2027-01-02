"use client"

import { useRef, useState, type FormEvent } from "react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { apiRequest } from "@/lib/api/http"
import { useTurnstile } from "./turnstile"

export function ForgotPasswordForm() {
  const [complete, setComplete] = useState(false)
  return complete ? (
    <p role="status" className="text-sm leading-6 text-muted-foreground">
      If this email is eligible, we’ll send a password reset link. Check your
      inbox and spam folder.
    </p>
  ) : (
    <RecoveryRequestForm onComplete={() => setComplete(true)} />
  )
}

function RecoveryRequestForm({ onComplete }: { onComplete: () => void }) {
  const turnstile = useTurnstile("password_recovery")
  const submitting = useRef(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState("")

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting.current || !turnstile.ready) return
    const email = String(new FormData(event.currentTarget).get("email")).trim()
    submitting.current = true
    setPending(true)
    setError("")
    try {
      const token = await turnstile.getToken("password_recovery")
      await apiRequest("/api/v1/auth/forgot-password", {
        method: "POST",
        credentials: "omit",
        headers: token ? { "X-Turnstile-Token": token } : undefined,
        body: JSON.stringify({ email }),
      })
      onComplete()
    } catch (cause) {
      turnstile.renew()
      setError(
        cause instanceof Error
          ? cause.message
          : "Could not request a reset link."
      )
    } finally {
      submitting.current = false
      setPending(false)
    }
  }

  return (
    <form className="space-y-4" onSubmit={submit}>
      <p className="text-sm leading-6 text-muted-foreground">
        Enter the email address on your account to request a password reset
        link.
      </p>
      <div className="space-y-2">
        <Label htmlFor="recovery-email">Email address</Label>
        <Input
          id="recovery-email"
          name="email"
          type="email"
          autoComplete="email"
          maxLength={254}
          required
          readOnly={pending}
        />
      </div>
      {turnstile.widget}
      {error && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <Button
        type="submit"
        className="w-full"
        disabled={pending || !turnstile.ready}
      >
        {pending ? "Requesting link…" : "Send reset link"}
      </Button>
    </form>
  )
}
