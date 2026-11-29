"use client"

import { useState, type FormEvent } from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { useRouter } from "next/navigation"
import { Copy, Download } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import {
  clearAccessToken,
  setAccessToken,
} from "@/features/auth/lib/access-token"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import type { ApiResponse } from "@/lib/api/types"

const base = "/api/v1/auth/mfa"
type Setup = { secret: string; qr_png: string }

async function submitFactor<T>(path: string, body: object) {
  const response = await authenticatedApiRequest<ApiResponse<T>>(
    `${base}/${path}`,
    {
      method: "POST",
      body: JSON.stringify(body),
      cache: "no-store",
    }
  )
  return response.data
}

export function AuthenticatorSettings() {
  const user = useCurrentUser().data
  const client = useQueryClient()
  const router = useRouter()
  const [mode, setMode] = useState<"setup" | "disable" | null>(null)
  const [setup, setSetup] = useState<Setup | null>(null)
  const [codes, setCodes] = useState<string[]>([])
  const [copyMessage, setCopyMessage] = useState("")
  const [error, setError] = useState("")
  const [pending, setPending] = useState(false)
  const status = useQuery({
    queryKey: ["authenticator-settings", user?.id],
    queryFn: ({ signal }) =>
      authenticatedApiRequest<
        ApiResponse<{ enabled: boolean; available: boolean }>
      >(base, { signal, cache: "no-store" }),
    enabled: Boolean(user?.id),
    retry: false,
  })

  function close() {
    setMode(null)
    setSetup(null)
    setError("")
  }

  async function copyCodes() {
    try {
      await navigator.clipboard.writeText(codes.join("\n"))
      setCopyMessage("Recovery codes copied.")
    } catch {
      setCopyMessage(
        "Could not copy recovery codes. You can download them instead."
      )
    }
  }

  function downloadCodes() {
    try {
      const content = `VMIS recovery codes\n\nEach code can be used once. Keep these codes somewhere safe.\n\n${codes.join("\n")}\n`
      const url = URL.createObjectURL(
        new Blob([content], { type: "text/plain;charset=utf-8" })
      )
      const link = document.createElement("a")
      link.href = url
      link.download = "vmis-recovery-codes.txt"
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      setCopyMessage("")
    } catch {
      setCopyMessage(
        "Could not download recovery codes. You can copy them instead."
      )
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!mode || pending) return
    const form = event.currentTarget
    const fields = new FormData(form)
    const current_password = String(fields.get("password") ?? "")
    const code = String(fields.get("code") ?? "")
    setPending(true)
    setError("")
    try {
      if (mode === "disable") {
        await submitFactor("disable", { current_password, code })
        clearAccessToken()
        await client.cancelQueries()
        client.clear()
        router.replace("/login")
      } else if (setup) {
        const data = await submitFactor<{
          access_token: string
          recovery_codes: string[]
        }>("confirm", { code })
        setAccessToken(data.access_token)
        setCodes(data.recovery_codes)
        close()
        void status.refetch()
      } else {
        setSetup(await submitFactor<Setup>("setup", { current_password }))
      }
      form.reset()
    } catch (problem) {
      setError(
        problem instanceof Error
          ? problem.message
          : "Could not update authenticator settings."
      )
    } finally {
      setPending(false)
    }
  }

  const state = status.data?.data
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>Two-factor authentication</h2>
        </CardTitle>
        <CardDescription>
          Use Google Authenticator or another authenticator app to protect your
          account.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {status.isPending && (
          <p role="status">Loading authenticator settings…</p>
        )}
        {status.isError && (
          <Button variant="outline" onClick={() => void status.refetch()}>
            Retry loading authenticator settings
          </Button>
        )}
        {!codes.length && state && !state.available && (
          <p className="text-sm text-muted-foreground">
            Authenticator setup is currently unavailable.
          </p>
        )}
        {!codes.length && state?.available && !mode && (
          <Button
            variant={state.enabled ? "outline" : "default"}
            onClick={() => setMode(state.enabled ? "disable" : "setup")}
          >
            {state.enabled
              ? "Disable authenticator app"
              : "Set up authenticator app"}
          </Button>
        )}
        {mode && (
          <form onSubmit={submit} className="space-y-4">
            {!setup && (
              <div className="space-y-2">
                <Label htmlFor="mfa-password">Current password</Label>
                <Input
                  key="password"
                  id="mfa-password"
                  name="password"
                  type="password"
                  autoComplete="current-password"
                  required
                  maxLength={128}
                />
              </div>
            )}
            {setup && (
              <div className="space-y-2">
                <p className="text-sm">
                  Scan this QR code or enter the setup key manually.
                </p>
                {/* eslint-disable-next-line @next/next/no-img-element -- Private QR generated in the API response, never sent to an image optimizer. */}
                <img
                  src={`data:image/png;base64,${setup.qr_png}`}
                  width={192}
                  height={192}
                  alt="Authenticator setup QR code"
                />
                <code className="break-all">{setup.secret}</code>
              </div>
            )}
            {(setup || mode === "disable") && (
              <div className="space-y-2">
                <Label htmlFor="mfa-settings-code">
                  {setup
                    ? "Authenticator code"
                    : "Authenticator or recovery code"}
                </Label>
                <Input
                  id="mfa-settings-code"
                  name="code"
                  autoComplete="one-time-code"
                  inputMode={setup ? "numeric" : undefined}
                  required
                  minLength={6}
                  maxLength={setup ? 6 : 64}
                />
              </div>
            )}
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            <div className="flex flex-wrap gap-2">
              <Button
                type="submit"
                disabled={pending}
                variant={mode === "disable" ? "destructive" : "default"}
              >
                {mode === "disable"
                  ? "Disable and sign out"
                  : setup
                    ? "Enable authenticator"
                    : "Continue"}
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={pending}
                onClick={close}
              >
                Cancel
              </Button>
            </div>
          </form>
        )}
        {!!codes.length && (
          <div className="space-y-3">
            <h3 className="font-medium">Save your recovery codes</h3>
            <p className="text-sm text-muted-foreground">
              Keep them somewhere safe. Each code works once, and these codes
              are shown only now. Your other sessions have been signed out.
            </p>
            <ul className="grid gap-2 sm:grid-cols-2">
              {codes.map((code) => (
                <li key={code} className="font-mono text-sm break-all">
                  {code}
                </li>
              ))}
            </ul>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => void copyCodes()}
              >
                <Copy /> Copy codes
              </Button>
              <Button type="button" variant="outline" onClick={downloadCodes}>
                <Download /> Download codes
              </Button>
              <Button
                onClick={() => {
                  setCodes([])
                  setCopyMessage("")
                }}
              >
                I saved my codes
              </Button>
            </div>
            {copyMessage && (
              <p role="status" className="text-sm text-muted-foreground">
                {copyMessage}
              </p>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
