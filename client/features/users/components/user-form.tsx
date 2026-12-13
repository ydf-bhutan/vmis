"use client"
import { useState, type ReactNode } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useRouter } from "next/navigation"
import { toast } from "sonner"
import { ShieldCheck, UserRound, UserRoundPlus } from "lucide-react"
import { ProfileField, ProfileSection } from "@/components/profile-section"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Choice } from "@/features/locations/components/management-controls"
import { managementError } from "@/features/management/lib/workflow"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  createManagedUser,
  updateManagedUser,
  getAssignableRoles,
} from "../api/users-api"
import { userQueryKeys } from "../api/query-keys"
import type { ManagedUser, ManagedUserInput } from "../types/managed-user"
const KEEP_ROLES = "__KEEP_CURRENT_ROLES__"
type Props = {
  user?: ManagedUser
  mode: "create" | "edit"
  showHeader?: boolean
  showActions?: boolean
  formId?: string
  statusControl?: ReactNode
  onCancel?: () => void
  onSaved?: () => void
}
export function UserForm({
  user,
  mode,
  showHeader = true,
  showActions = true,
  formId = "account-form",
  statusControl,
  onCancel,
  onSaved,
}: Props) {
  const router = useRouter(),
    client = useQueryClient(),
    actor = useCurrentUser()
  const volunteerAccount =
    mode === "edit" && user?.roleCodes?.includes("VOLUNTEER")
  const roles = useQuery({
    queryKey: ["assignable-roles", actor.data?.id],
    queryFn: getAssignableRoles,
    enabled: Boolean(actor.data?.id) && !volunteerAccount,
  })
  const [draft, setDraft] = useState<ManagedUserInput>({
    firstName: user?.firstName ?? "",
    middleName: user?.middleName ?? "",
    lastName: user?.lastName ?? "",
    username: user?.username ?? "",
    email: user?.email ?? "",
    role: mode === "edit" ? KEEP_ROLES : "",
  })
  const [validation, setValidation] = useState("")
  const mutation = useMutation({
    mutationFn: async () => {
      const body = {
        email: draft.email.trim(),
        username: draft.username.trim() || null,
        first_name: draft.firstName.trim(),
        middle_name: draft.middleName.trim() || null,
        last_name: draft.lastName.trim() || null,
      }
      if (mode === "create")
        return createManagedUser({ ...body, role_id: draft.role })
      if (!user) throw new Error("Account unavailable.")
      return updateManagedUser(user.id, {
        ...body,
        ...(draft.role === KEEP_ROLES ? {} : { role_id: draft.role }),
      })
    },
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: userQueryKeys.all })
      toast.success(
        mode === "create"
          ? "Account created and invitation queued."
          : "Account updated."
      )
      if (mode === "create") router.push("/dashboard/users")
      else onSaved?.()
    },
  })
  const accountFields = (
    <>
      <div className="grid gap-5 sm:grid-cols-3">
        {(
          [
            ["firstName", "First name"],
            ["middleName", "Middle name"],
            ["lastName", "Last name"],
          ] as const
        ).map(([key, label]) => (
          <div className="space-y-2" key={key}>
            <Label htmlFor={`${formId}-${key}`}>
              {label}
              {key === "firstName" && " *"}
            </Label>
            <Input
              id={`${formId}-${key}`}
              value={draft[key]}
              onChange={(e) => setDraft({ ...draft, [key]: e.target.value })}
              required={key === "firstName"}
              maxLength={100}
              disabled={mutation.isPending}
            />
          </div>
        ))}
      </div>
      <div className="grid gap-5 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor={`${formId}-email`}>Email address *</Label>
          <Input
            id={`${formId}-email`}
            type="email"
            value={draft.email}
            onChange={(e) => setDraft({ ...draft, email: e.target.value })}
            maxLength={255}
            required
            disabled={mutation.isPending}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor={`${formId}-username`}>
            Username{mode === "edit" ? " *" : " (optional)"}
          </Label>
          <Input
            id={`${formId}-username`}
            value={draft.username}
            onChange={(e) => setDraft({ ...draft, username: e.target.value })}
            minLength={3}
            maxLength={100}
            pattern="[A-Za-z0-9_.-]+"
            required={mode === "edit"}
            disabled={mutation.isPending}
          />
          {mode === "create" && (
            <p className="text-xs text-muted-foreground">
              Generated automatically when left blank.
            </p>
          )}
        </div>
      </div>
    </>
  )
  const roleFields = volunteerAccount ? (
    <dl>
      <ProfileField label="Assigned role" value={user?.role} />
    </dl>
  ) : (
    <>
      <Choice
        label="Assigned role"
        value={draft.role}
        onChange={(role) => setDraft({ ...draft, role })}
        options={[
          ...(mode === "edit"
            ? [
                {
                  value: KEEP_ROLES,
                  label: `Keep current role (${user?.role ?? ""})`,
                },
              ]
            : []),
          ...(roles.data ?? [])
            .filter((r) => r.is_active)
            .map((r) => ({ value: r.id, label: r.name })),
        ]}
        disabled={mutation.isPending || roles.isPending || roles.isError}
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
      {mode === "edit" && (
        <p className="text-sm text-muted-foreground">
          Changing the email address requires verification again and revokes
          existing sessions. Selecting a new role replaces the account’s current
          role.
        </p>
      )}
    </>
  )
  return (
    <div
      className={
        mode === "edit"
          ? "w-full space-y-6"
          : "mx-auto w-full max-w-[900px] space-y-6"
      }
    >
      {showHeader && (
        <div>
          <PageTitle icon={UserRoundPlus}>
            {mode === "create" ? "Add user account" : "Edit user account"}
          </PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage sign-in identity and access. Programme details are managed
            through portfolios.
          </p>
        </div>
      )}
      <form
        id={formId}
        className="space-y-5"
        onSubmit={(e) => {
          e.preventDefault()
          if (mutation.isPending) return
          setValidation("")
          if (
            !draft.firstName.trim() ||
            !draft.email.trim() ||
            (mode === "create" && !draft.role)
          ) {
            setValidation(
              "Enter a first name, valid email address and assigned role."
            )
            return
          }
          mutation.mutate()
        }}
      >
        {mode === "edit" ? (
          <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
            <ProfileSection title="Account details" icon={UserRound}>
              <div className="space-y-5">{accountFields}</div>
            </ProfileSection>
            <div className="min-w-0 space-y-6">
              <ProfileSection title="Access" icon={ShieldCheck}>
                <div className="space-y-4">{roleFields}</div>
              </ProfileSection>
              {statusControl}
            </div>
          </div>
        ) : (
          <>
            {accountFields}
            {roleFields}
            {statusControl}
          </>
        )}
        {(validation || mutation.isError) && (
          <p role="alert" className="text-sm text-destructive">
            {validation || managementError(mutation.error)}
          </p>
        )}
        {showActions && (
          <div className="flex justify-end gap-3">
            <Button
              type="button"
              variant="outline"
              onClick={() =>
                onCancel ? onCancel() : router.push("/dashboard/users")
              }
              disabled={mutation.isPending}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={
                mutation.isPending ||
                (mode === "create" && (roles.isPending || roles.isError))
              }
            >
              {mutation.isPending
                ? "Saving…"
                : mode === "create"
                  ? "Create account"
                  : "Save Changes"}
            </Button>
          </div>
        )}
      </form>
    </div>
  )
}
