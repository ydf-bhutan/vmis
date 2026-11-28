"use client"

import { useEffect, useRef, useState, type FormEvent } from "react"
import Link from "next/link"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse } from "@/lib/api/types"

export function SetPasswordForm() {
  const captured = useRef(false)
  const [token, setToken] = useState("")
  const [error, setError] = useState("")
  const [saving, setSaving] = useState(false)
  const [complete, setComplete] = useState(false)
  useEffect(() => {
    if (captured.current) return
    captured.current = true
    const url = new URL(window.location.href)
    setToken(url.searchParams.get("token") ?? "")
    // Remove the credential from history and outgoing referrers immediately.
    url.searchParams.delete("token")
    window.history.replaceState(null, "", url.pathname + url.search + url.hash)
  }, [])
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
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
    setSaving(true)
    setError("")
    try {
      await apiRequest<ApiResponse<null>>("/api/v1/auth/set-password", {
        method: "POST",
        body: JSON.stringify({ token, password }),
      })
      setToken("")
      setComplete(true)
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Could not set your password."
      )
    } finally {
      setSaving(false)
    }
  }
  return (
    <div className="w-full space-y-5">
      <PageTitle>Set your VMIS password</PageTitle>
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
            <Input
              id="new-password"
              name="password"
              type="password"
              autoComplete="new-password"
              minLength={12}
              maxLength={128}
              required
              disabled={saving}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="confirm-password">Confirm password</Label>
            <Input
              id="confirm-password"
              name="confirmation"
              type="password"
              autoComplete="new-password"
              minLength={12}
              maxLength={128}
              required
              disabled={saving}
            />
          </div>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          {!token && (
            <p role="status" className="text-sm text-muted-foreground">
              Open a valid email link to set your password.
            </p>
          )}
          <Button type="submit" disabled={saving || !token}>
            {saving ? "Saving…" : "Save password"}
          </Button>
        </form>
      )}
    </div>
  )
}
