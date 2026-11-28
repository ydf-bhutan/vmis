"use client"

import { useId, useRef, useState, type FormEvent } from "react"
import { useQueryClient } from "@tanstack/react-query"
import { useRouter } from "next/navigation"
import { toast } from "sonner"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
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
import { clearAccessToken } from "@/features/auth/lib/access-token"
import { managementError } from "@/features/management/lib/workflow"
import { deleteMyAccount } from "../api/account-api"

export function DeleteAccount() {
  const [open, setOpen] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState("")
  const lock = useRef(false)
  const id = useId()
  const client = useQueryClient()
  const router = useRouter()
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (lock.current) return
    const form = event.currentTarget
    const password = String(new FormData(form).get("password") ?? "")
    lock.current = true
    setPending(true)
    setError("")
    try {
      await deleteMyAccount(password)
      form.reset()
      clearAccessToken()
      await client.cancelQueries()
      client.clear()
      toast.success("Your account has been deleted.")
      router.replace("/login")
    } catch (problem) {
      setError(managementError(problem))
      setPending(false)
      lock.current = false
    }
  }
  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle>Delete account</CardTitle>
          <CardDescription>
            Permanently close your account and revoke access.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button
            type="button"
            variant="destructive"
            onClick={() => {
              setError("")
              setOpen(true)
            }}
          >
            Delete account
          </Button>
        </CardContent>
      </Card>
      <AlertDialog
        open={open}
        onOpenChange={(next) => {
          if (!lock.current) setOpen(next)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup className="max-h-[calc(100svh-2rem)] overflow-y-auto">
            <AlertDialogTitle>Delete your account?</AlertDialogTitle>
            <AlertDialogDescription>
              Your access will be revoked on all devices and this account cannot
              be reactivated. Your identity, profile, historical activity and
              audit records will be retained. This does not erase your personal
              data. Administrator accounts and accounts with active coordinator
              assignments cannot be deleted until those are resolved.
            </AlertDialogDescription>
            <form
              onSubmit={(event) => void submit(event)}
              className="space-y-4"
            >
              <div className="space-y-2">
                <Label htmlFor={id}>Current password</Label>
                <Input
                  id={id}
                  name="password"
                  type="password"
                  autoComplete="current-password"
                  maxLength={128}
                  required
                  disabled={pending}
                />
              </div>
              {error && (
                <p role="alert" className="text-sm text-destructive">
                  {error}
                </p>
              )}
              <div className="flex flex-wrap justify-end gap-2">
                <Button
                  type="button"
                  variant="outline"
                  disabled={pending}
                  onClick={() => setOpen(false)}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant="destructive"
                  disabled={pending}
                  loading={pending}
                >
                  Delete my account
                </Button>
              </div>
            </form>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </>
  )
}
