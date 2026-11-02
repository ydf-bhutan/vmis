"use client"
import { useId, useState, type FormEvent } from "react"
import { useMutation } from "@tanstack/react-query"
import { toast } from "sonner"
import { UserRound, AtSign } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RecordPage } from "@/features/management/components/record-page"
import { managementError } from "@/features/management/lib/workflow"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import { useRefreshAccount } from "../hooks/use-account"
import type { AccountSettings } from "../types/account"

export function ProfileEditForm({
  data,
  onClose,
  mode = "account",
}: {
  data: Pick<AccountSettings, "account">
  onClose: () => void
  mode?: "identity" | "account"
}) {
  const id = useId(),
    refresh = useRefreshAccount()
  const [draft, setDraft] = useState({
    first_name: data.account.first_name ?? "",
    middle_name: data.account.middle_name ?? "",
    last_name: data.account.last_name ?? "",
    username: data.account.username,
  })
  const mutation = useMutation({
    mutationFn: () =>
      authenticatedApiRequest("/api/v1/me/account", {
        method: "PATCH",
        body: JSON.stringify(
          mode === "identity"
            ? {
                first_name: draft.first_name.trim(),
                middle_name: draft.middle_name.trim() || null,
                last_name: draft.last_name.trim() || null,
              }
            : { username: draft.username.trim() }
        ),
      }),
    onSuccess: async () => {
      await refresh()
      toast.success(
        mode === "identity"
          ? "Your name has been updated."
          : "Your username has been updated."
      )
      onClose()
    },
  })
  function submit(event: FormEvent) {
    event.preventDefault()
    if (!mutation.isPending) mutation.mutate()
  }
  return (
    <RecordPage
      title={mode === "identity" ? "Edit name" : "Change username"}
      description={
        mode === "identity"
          ? "Use the name you want displayed on your profile and programme records."
          : "Manage the username associated with your account."
      }
      icon={mode === "identity" ? UserRound : AtSign}
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form onSubmit={submit} className="space-y-5">
        {mode === "identity" ? (
          <div className="grid gap-5 sm:grid-cols-3">
            {(
              [
                ["first_name", "First name"],
                ["middle_name", "Middle name"],
                ["last_name", "Last name"],
              ] as const
            ).map(([key, label]) => (
              <div key={key} className="space-y-2">
                <Label htmlFor={`${id}-${key}`}>
                  {label}
                  {key === "first_name" ? " *" : ""}
                </Label>
                <Input
                  id={`${id}-${key}`}
                  value={draft[key]}
                  onChange={(e) =>
                    setDraft({ ...draft, [key]: e.target.value })
                  }
                  required={key === "first_name"}
                  maxLength={100}
                  autoComplete={
                    key === "first_name"
                      ? "given-name"
                      : key === "last_name"
                        ? "family-name"
                        : "additional-name"
                  }
                  disabled={mutation.isPending}
                />
              </div>
            ))}
          </div>
        ) : (
          <>
            <div className="space-y-2">
              <Label htmlFor={`${id}-username`}>Username *</Label>
              <Input
                id={`${id}-username`}
                value={draft.username}
                onChange={(e) =>
                  setDraft({ ...draft, username: e.target.value })
                }
                minLength={3}
                maxLength={100}
                pattern="[A-Za-z0-9_.-]+"
                required
                autoComplete="username"
                disabled={mutation.isPending}
              />
              <p className="text-sm text-muted-foreground">
                Use letters, numbers, dots, underscores or hyphens.
              </p>
            </div>
            <p className="text-sm [overflow-wrap:anywhere] text-muted-foreground">
              Sign-in email: {data.account.email}. Contact an administrator to
              change it.
            </p>
          </>
        )}
        {mutation.isError && (
          <p role="alert" className="text-sm text-destructive">
            {managementError(mutation.error)}
          </p>
        )}
        <div className="flex flex-wrap justify-end gap-3">
          <Button
            type="button"
            variant="outline"
            onClick={onClose}
            disabled={mutation.isPending}
          >
            Cancel
          </Button>
          <Button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? "Saving..." : "Save changes"}
          </Button>
        </div>
      </form>
    </RecordPage>
  )
}
