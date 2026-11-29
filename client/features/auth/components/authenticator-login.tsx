"use client"

import { useState, type FormEvent } from "react"
import { useQueryClient } from "@tanstack/react-query"
import { useRouter } from "next/navigation"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ApiError } from "@/lib/api/http"
import { completeAuthenticatorLogin } from "../api/auth-api"
import { postLoginPath } from "../lib/login-return"

export function AuthenticatorLogin({
  ticket,
  onBack,
}: {
  ticket: string
  onBack: () => void
}) {
  const [code, setCode] = useState("")
  const [pending, setPending] = useState(false)
  const [error, setError] = useState("")
  const [expired, setExpired] = useState(false)
  const client = useQueryClient()
  const router = useRouter()

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending || expired) return
    setPending(true)
    setError("")
    try {
      await completeAuthenticatorLogin(ticket, code)
      await client.cancelQueries()
      client.removeQueries()
      router.replace(postLoginPath())
    } catch (problem) {
      setExpired(
        problem instanceof ApiError && [401, 429].includes(problem.status)
      )
      setError(
        problem instanceof Error
          ? problem.message
          : "Could not verify the code."
      )
    } finally {
      setPending(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="authenticator-login-code">
          Authenticator or recovery code
        </Label>
        <Input
          id="authenticator-login-code"
          autoComplete="one-time-code"
          value={code}
          onChange={(event) => setCode(event.target.value)}
          required
          minLength={6}
          maxLength={64}
          disabled={pending || expired}
        />
      </div>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={pending || expired}>
          {pending ? "Verifying…" : "Verify and sign in"}
        </Button>
        <Button
          type="button"
          variant="outline"
          onClick={onBack}
          disabled={pending}
        >
          Back to sign in
        </Button>
      </div>
    </form>
  )
}
