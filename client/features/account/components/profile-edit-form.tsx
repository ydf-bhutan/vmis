"use client"
import { useId, useState, type FormEvent } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { UserRound, AtSign, LoaderCircle } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RecordPage } from "@/features/management/components/record-page"
import { managementError } from "@/features/management/lib/workflow"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import { useRefreshAccount } from "../hooks/use-account"
import type { AccountSettings } from "../types/account"
import {
  useUsernameAvailability,
  usernameAvailabilityKey,
} from "../hooks/use-username-availability"
import { ApiError } from "@/lib/api/http"

export function ProfileEditForm({
  data,
  onClose,
  onSaved,
  mode = "account",
}: {
  data: Pick<AccountSettings, "account">
  onClose: () => void
  onSaved?: () => void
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
  const [touched, setTouched] = useState(false)
  const [composing, setComposing] = useState(false)
  const queryClient = useQueryClient()
  const availability = useUsernameAvailability(
    data.account.id,
    draft.username,
    data.account.username,
    mode === "account" && !composing
  )
  const usernameInvalid =
    mode === "account" &&
    ((touched && Boolean(availability.error)) ||
      availability.result?.available === false)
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
      if (onSaved) onSaved()
      else onClose()
    },
    onError: (error) => {
      if (
        mode === "account" &&
        error instanceof ApiError &&
        error.code === "USERNAME_TAKEN"
      ) {
        queryClient.setQueryData(
          usernameAvailabilityKey(data.account.id, availability.username),
          { username: availability.username, available: false }
        )
      }
    },
  })
  function submit(event: FormEvent) {
    event.preventDefault()
    setTouched(true)
    if (
      mode === "account" &&
      (availability.error ||
        availability.unchanged ||
        availability.checking ||
        availability.result?.available === false ||
        composing)
    )
      return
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
      <form
        onSubmit={submit}
        noValidate={mode === "account"}
        className="space-y-5"
      >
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
                onChange={(e) => {
                  setDraft({ ...draft, username: e.target.value })
                  setTouched(true)
                  mutation.reset()
                }}
                onCompositionStart={() => setComposing(true)}
                onCompositionEnd={() => setComposing(false)}
                onBlur={() => setTouched(true)}
                minLength={3}
                maxLength={100}
                pattern="[A-Za-z0-9_.-]+"
                required
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                aria-invalid={usernameInvalid}
                aria-describedby={`${id}-username-help ${id}-username-status`}
                disabled={mutation.isPending}
              />
              <p
                id={`${id}-username-help`}
                className="text-sm text-muted-foreground"
              >
                Use 3–100 letters, numbers, dots, underscores or hyphens.
                Usernames are not case-sensitive.
              </p>
              <div
                id={`${id}-username-status`}
                role="status"
                aria-live="polite"
                aria-atomic="true"
                className={`min-h-5 text-sm ${usernameInvalid ? "text-destructive" : "text-muted-foreground"}`}
              >
                {touched && availability.error ? (
                  availability.error
                ) : availability.unchanged ? (
                  "This is your current username."
                ) : availability.checking ? (
                  <span className="inline-flex items-center gap-1.5">
                    <LoaderCircle
                      className="size-3.5 animate-spin"
                      aria-hidden="true"
                    />
                    Checking availability…
                  </span>
                ) : availability.result ? (
                  availability.result.available ? (
                    "This username is available."
                  ) : (
                    "This username is already in use. Try another."
                  )
                ) : availability.failed ? (
                  <span>
                    We couldn’t check availability.{" "}
                    <Button
                      type="button"
                      variant="link"
                      size="xs"
                      onClick={() => void availability.retry()}
                    >
                      Try again
                    </Button>{" "}
                    You can also save to check.
                  </span>
                ) : null}
              </div>
            </div>
            <p className="text-sm [overflow-wrap:anywhere] text-muted-foreground">
              Sign-in email: {data.account.email}. Contact an administrator to
              change it.
            </p>
          </>
        )}
        {mutation.isError &&
          !(mode === "account" && availability.result?.available === false) && (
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
          <Button
            type="submit"
            disabled={
              mutation.isPending ||
              (mode === "account" &&
                (Boolean(availability.error) ||
                  availability.unchanged ||
                  availability.checking ||
                  availability.result?.available === false ||
                  composing))
            }
          >
            {mutation.isPending ? "Saving..." : "Save changes"}
          </Button>
        </div>
      </form>
    </RecordPage>
  )
}
