"use client"

import { useId, useState, type FormEvent } from "react"
import { useQueryClient } from "@tanstack/react-query"
import { useRouter } from "next/navigation"
import { Eye, EyeOff, KeyRound, ShieldCheck, LogOut } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from "@/components/ui/card"
import { clearAccessToken } from "@/features/auth/lib/access-token"
import { useLogout } from "@/features/auth/hooks/use-logout"
import { managementError } from "@/features/management/lib/workflow"
import { DeleteAccount } from "./delete-account"
import { changeMyPassword } from "../api/account-api"
import type { AccountSettings } from "../types/account"

export function accountDate(
  value: string | null | undefined,
  fallback = "Not available"
) {
  if (!value) return fallback
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? fallback
    : new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeZone: "Asia/Thimphu",
      }).format(date)
}

function PasswordField({
  name,
  label,
  pending,
  newPassword = false,
  error,
}: {
  name: string
  label: string
  pending: boolean
  newPassword?: boolean
  error?: string
}) {
  const id = useId()
  const [visible, setVisible] = useState(false)
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      <div className="relative">
        <Input
          id={id}
          name={name}
          type={visible ? "text" : "password"}
          autoComplete={newPassword ? "new-password" : "current-password"}
          minLength={newPassword ? 12 : 1}
          maxLength={128}
          required
          disabled={pending}
          className="pr-11"
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : undefined}
        />
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="absolute top-0 right-0 text-muted-foreground"
          aria-label={`${visible ? "Hide" : "Show"} ${label.toLowerCase()}`}
          aria-pressed={visible}
          disabled={pending}
          onClick={() => setVisible(!visible)}
        >
          {visible ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
        </Button>
      </div>
      {error && (
        <p id={`${id}-error`} className="text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}

export function SecurityPanel({
  data,
  loading = false,
}: {
  data?: AccountSettings
  loading?: boolean
}) {
  const router = useRouter()
  const client = useQueryClient()
  const logout = useLogout()
  const [saving, setSaving] = useState(false)
  const [errors, setErrors] = useState<Record<string, string>>({})
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saving) return
    const form = event.currentTarget
    const fields = new FormData(form)
    const current = String(fields.get("current_password") ?? "")
    const password = String(fields.get("new_password") ?? "")
    const confirmation = String(fields.get("confirm_password") ?? "")
    const invalid: Record<string, string> = {}
    if (password.length < 12 || password.length > 128)
      invalid.new_password = "Use 12–128 characters."
    if (password === current)
      invalid.new_password = "Choose a different password."
    if (password !== confirmation)
      invalid.confirm_password = "Passwords do not match."
    if (Object.keys(invalid).length) {
      setErrors(invalid)
      return
    }
    setErrors({})
    setSaving(true)
    try {
      await changeMyPassword(current, password)
      form.reset()
      clearAccessToken()
      await client.cancelQueries()
      client.clear()
      toast.success("Password changed. Sign in again with your new password.")
      router.replace("/login")
    } catch (error) {
      setErrors({ request: managementError(error) })
      setSaving(false)
    }
  }
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
      <Card className="border border-border py-6 shadow-none ring-0">
        <CardHeader className="px-6">
          <CardTitle className="flex items-center gap-2 font-semibold">
            <KeyRound className="size-5 text-muted-foreground" />
            Change password
          </CardTitle>
          <CardDescription>
            Use a long, unique password to protect your account.
          </CardDescription>
        </CardHeader>
        <CardContent className="px-6">
          <form onSubmit={submit} className="space-y-5">
            <PasswordField
              name="current_password"
              label="Current password"
              pending={saving}
            />
            <div className="space-y-2">
              <PasswordField
                name="new_password"
                label="New password"
                pending={saving}
                newPassword
                error={errors.new_password}
              />
              <p className="text-xs text-muted-foreground">
                12–128 characters. A passphrase is easy to remember.
              </p>
            </div>
            <PasswordField
              name="confirm_password"
              label="Confirm new password"
              pending={saving}
              newPassword
              error={errors.confirm_password}
            />
            <p className="border-t pt-3 text-sm text-muted-foreground">
              Changing your password signs you out on all devices, including
              this one. You will need to sign in again.
            </p>
            {errors.request && (
              <p role="alert" className="text-sm text-destructive">
                {errors.request}
              </p>
            )}
            <Button
              type="submit"
              disabled={saving || logout.isPending}
              className="w-full sm:w-auto"
            >
              {saving ? "Changing password…" : "Change password"}
            </Button>
          </form>
        </CardContent>
      </Card>
      <div className="space-y-5">
        <DeleteAccount onlyAdministrator={data?.is_only_administrator} />
        <Card className="border border-border py-6 shadow-none ring-0">
          <CardHeader className="px-6">
            <CardTitle className="flex items-center gap-2 font-semibold">
              <ShieldCheck className="size-5 text-muted-foreground" />
              Account security
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 px-6">
            <dl className="space-y-4">
              <div>
                <dt className="text-xs text-muted-foreground">
                  Email verification
                </dt>
                <dd className="mt-1 font-medium">
                  {data
                    ? data.email_verified_at
                      ? "Verified"
                      : "Not verified"
                    : loading
                      ? "Loading…"
                      : "Not available"}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">Last sign-in</dt>
                <dd className="mt-1">
                  {accountDate(
                    data?.last_login_at,
                    data
                      ? "No sign-in recorded"
                      : loading
                        ? "Loading…"
                        : "Not available"
                  )}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">
                  Password last changed
                </dt>
                <dd className="mt-1">
                  {accountDate(
                    data?.password_changed_at,
                    data
                      ? "No change recorded"
                      : loading
                        ? "Loading…"
                        : "Not available"
                  )}
                </dd>
              </div>
            </dl>
          </CardContent>
        </Card>
        <Card className="border border-border py-6 shadow-none ring-0">
          <CardHeader className="px-6">
            <CardTitle className="font-semibold">Sign out</CardTitle>
            <CardDescription>
              End your current session on this device.
            </CardDescription>
          </CardHeader>
          <CardContent className="px-6">
            <Button
              variant="outline"
              disabled={logout.isPending || saving}
              onClick={() =>
                logout.mutate(undefined, {
                  onSuccess: () => router.replace("/login"),
                })
              }
            >
              <LogOut className="size-4" />
              {logout.isPending ? "Signing out…" : "Sign out"}
            </Button>
            {logout.isError && (
              <p role="alert" className="mt-3 text-sm text-destructive">
                {managementError(logout.error)}
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
