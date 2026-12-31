"use client"

import { useEffect, useRef, useState, type FormEvent } from "react"
import Link from "next/link"
import { Eye, EyeOff } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ApiError, apiRequest } from "@/lib/api/http"
import type { ApiResponse } from "@/lib/api/types"
import { useTurnstile } from "./turnstile"

export function SetPasswordForm() {
  const captured = useRef(false)
  const [token, setToken] = useState<string | null>(null)
  const [invalid, setInvalid] = useState(false)
  useEffect(() => {
    if (captured.current) return
    captured.current = true
    const url = new URL(window.location.href)
    const value = url.searchParams.get("token") ?? ""
    setToken(value.length >= 32 && value.length <= 256 ? value : "")
    url.searchParams.delete("token")
    window.history.replaceState(null, "", url.pathname + url.search + url.hash)
  }, [])
  return (
    <div className="w-full space-y-5">
      <PageTitle>Set your VMIS password</PageTitle>
      {token === null ? (
        <p role="status" className="text-sm text-muted-foreground">
          Checking your link…
        </p>
      ) : !token || invalid ? (
        <div className="space-y-4" role="status">
          <p className="text-sm leading-6 text-muted-foreground">
            {invalid
              ? "This link is invalid or has expired."
              : "Open the invitation or recovery link sent to your email."}{" "}
            To reset your password, request a new link. For a new invitation,
            contact your administrator.
          </p>
          <Button
            nativeButton={false}
            render={<Link href="/forgot-password" />}
          >
            Request a reset link
          </Button>
        </div>
      ) : (
        <PasswordFields token={token} onInvalid={() => setInvalid(true)} />
      )}
    </div>
  )
}

function PasswordFields({
  token,
  onInvalid,
}: {
  token: string
  onInvalid: () => void
}) {
  const submitting = useRef(false)
  const turnstile = useTurnstile("set_password")
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirmation, setShowConfirmation] = useState(false)
  const [error, setError] = useState("")
  const [saving, setSaving] = useState(false)
  const [complete, setComplete] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting.current || !token || !turnstile.ready) return
    const data = new FormData(event.currentTarget)
    const password = String(data.get("password") ?? "")
    if (password.length < 12 || password.length > 128) {
      setError("Use a password with 12–128 characters.")
      return
    }
    if (password !== data.get("confirmation")) {
      setError("Passwords must match.")
      return
    }
    submitting.current = true
    setSaving(true)
    setError("")
    try {
      const proof = await turnstile.getToken("set_password")
      await apiRequest<ApiResponse<null>>("/api/v1/auth/set-password", {
        method: "POST",
        credentials: "omit",
        headers: proof ? { "X-Turnstile-Token": proof } : undefined,
        body: JSON.stringify({ token, password }),
      })
      setComplete(true)
    } catch (cause) {
      if (
        cause instanceof ApiError &&
        cause.status === 400 &&
        cause.message === "Invalid or expired account token"
      ) {
        onInvalid()
        return
      }
      turnstile.renew()
      setError(
        cause instanceof Error ? cause.message : "Could not set your password."
      )
    } finally {
      submitting.current = false
      setSaving(false)
    }
  }
  return (
    <>
      {complete ? (
        <div className="space-y-4" role="status">
          <p>Your password has been saved. Sign in to continue.</p>
          <Button nativeButton={false} render={<Link href="/login" />}>
            Sign in
          </Button>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <p className="text-sm text-muted-foreground">
            Use the invitation or recovery link sent to your email.
          </p>
          <div className="space-y-2">
            <Label htmlFor="new-password">New password</Label>
            <div className="relative">
              <Input
                id="new-password"
                name="password"
                type={showPassword ? "text" : "password"}
                className="pr-10"
                autoComplete="new-password"
                minLength={12}
                maxLength={128}
                required
                disabled={saving}
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="absolute inset-y-0 right-0"
                aria-label={
                  showPassword ? "Hide new password" : "Show new password"
                }
                aria-pressed={showPassword}
                aria-controls="new-password"
                onClick={() => setShowPassword((visible) => !visible)}
              >
                {showPassword ? (
                  <EyeOff aria-hidden="true" />
                ) : (
                  <Eye aria-hidden="true" />
                )}
              </Button>
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor="confirm-password">Confirm password</Label>
            <div className="relative">
              <Input
                id="confirm-password"
                name="confirmation"
                type={showConfirmation ? "text" : "password"}
                className="pr-10"
                autoComplete="new-password"
                minLength={12}
                maxLength={128}
                required
                disabled={saving}
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="absolute inset-y-0 right-0"
                aria-label={
                  showConfirmation
                    ? "Hide confirmation password"
                    : "Show confirmation password"
                }
                aria-pressed={showConfirmation}
                aria-controls="confirm-password"
                onClick={() => setShowConfirmation((visible) => !visible)}
              >
                {showConfirmation ? (
                  <EyeOff aria-hidden="true" />
                ) : (
                  <Eye aria-hidden="true" />
                )}
              </Button>
            </div>
          </div>
          {turnstile.widget}
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          <Button type="submit" disabled={saving || !token || !turnstile.ready}>
            {saving ? "Saving…" : "Save password"}
          </Button>
        </form>
      )}
    </>
  )
}
