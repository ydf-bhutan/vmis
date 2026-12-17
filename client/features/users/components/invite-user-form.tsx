"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Send, UserRoundPlus } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"

import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { managementError } from "@/features/management/lib/workflow"
import { RegistrationField } from "@/features/registration/components/registration-field"
import { userQueryKeys } from "@/features/users/api/query-keys"
import {
  createManagedUser,
  getAssignableRoles,
} from "@/features/users/api/users-api"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  apiFieldErrors,
  focusFormError,
  zodFieldErrors,
} from "@/lib/api/form-errors"
import { ApiError } from "@/lib/api/http"

const inviteSchema = z.object({
  first_name: z.string().trim().min(1, "Enter a first name.").max(100),
  last_name: z.string().trim().max(100),
  email: z.string().trim().max(255).email("Enter a valid email address."),
  role_id: z.string().min(1, "Select a role."),
})
type InviteDraft = z.input<typeof inviteSchema>

export function InviteUserForm() {
  const router = useRouter()
  const client = useQueryClient()
  const actor = useCurrentUser()
  const roles = useQuery({
    queryKey: ["assignable-roles", actor.data?.id],
    queryFn: getAssignableRoles,
    enabled: Boolean(actor.data?.id),
  })
  const [draft, setDraft] = useState<InviteDraft>({
    first_name: "",
    last_name: "",
    email: "",
    role_id: "",
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const mutation = useMutation({
    mutationFn: (input: InviteDraft) =>
      createManagedUser({ ...input, last_name: input.last_name || null }),
    onSuccess: async (_, input) => {
      toast.success(`Invitation is on its way to ${input.email}.`)
      await client.invalidateQueries({ queryKey: userQueryKeys.all })
      router.push("/dashboard/users")
    },
    onError: (error) => {
      const fields =
        error instanceof ApiError && error.status === 409
          ? { email: "An account with this email address already exists." }
          : apiFieldErrors(error)
      setErrors(fields)
      focusFormError(fields)
    },
  })

  function change(name: keyof InviteDraft, value: string) {
    setDraft((current) => ({ ...current, [name]: value }))
    setErrors((current) => {
      const next = { ...current }
      delete next[name]
      return next
    })
  }
  function field(name: keyof InviteDraft) {
    return {
      name,
      value: draft[name],
      onChange: change,
      error: errors[name],
      validate: (value: string) => {
        const result = inviteSchema.shape[name].safeParse(value)
        return result.success ? undefined : result.error.issues[0]?.message
      },
      disabled: mutation.isPending,
    }
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (mutation.isPending) return
    const result = inviteSchema.safeParse(draft)
    if (!result.success) {
      const next = zodFieldErrors(result.error)
      setErrors(next)
      focusFormError(next)
      return
    }
    setErrors({})
    mutation.mutate(result.data)
  }

  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
      <Button
        variant="outline"
        nativeButton={false}
        render={<Link href="/dashboard/users" />}
      >
        <ArrowLeft className="size-4" />
        Back
      </Button>
      <PageTitle icon={UserRoundPlus} className="mt-6">
        Invite user
      </PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        We’ll email them a secure link to choose a password and activate their
        account.
      </p>
      <form
        className="mt-8 space-y-5 [&_[data-slot=select-trigger]]:bg-card [&_input]:bg-card"
        onSubmit={submit}
        noValidate
      >
        <div className="grid items-start gap-5 sm:grid-cols-2">
          <RegistrationField
            {...field("first_name")}
            label="First name"
            placeholder="First name"
            maxLength={100}
            required
          />
          <RegistrationField
            {...field("last_name")}
            label="Last name"
            placeholder="Last name"
            maxLength={100}
            optional
          />
        </div>
        <RegistrationField
          {...field("email")}
          label="Email address"
          type="email"
          placeholder="name@example.com"
          description="The invitation is sent here. They’ll also use it to sign in."
          required
        />
        <RegistrationField
          {...field("role_id")}
          label="Role"
          placeholder={roles.isPending ? "Loading roles…" : "Select a role"}
          options={(roles.data ?? [])
            .filter((role) => role.is_active)
            .map((role) => ({ value: role.id, label: role.name }))}
          disabled={mutation.isPending || roles.isPending || roles.isError}
          required
        />
        {roles.isError && (
          <p role="alert" className="text-sm text-destructive">
            Roles could not be loaded.{" "}
            <Button
              type="button"
              variant="ghost"
              onClick={() => void roles.refetch()}
            >
              Try again
            </Button>
          </p>
        )}
        {mutation.isError && Object.keys(errors).length === 0 && (
          <p role="alert" className="text-sm text-destructive">
            {managementError(mutation.error)}
          </p>
        )}
        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <Button
            type="button"
            variant="outline"
            disabled={mutation.isPending}
            onClick={() => router.push("/dashboard/users")}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            disabled={mutation.isPending || roles.isPending || roles.isError}
          >
            <Send className="size-4" />
            {mutation.isPending ? "Sending…" : "Send invitation"}
          </Button>
        </div>
      </form>
    </main>
  )
}
