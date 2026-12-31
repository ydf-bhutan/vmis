"use client"
import { useState, type ReactNode } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { IdCard, ShieldCheck } from "lucide-react"
import { ProfileField, ProfileSection } from "@/components/profile-section"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Choice } from "@/features/locations/components/management-controls"
import { managementError } from "@/features/management/lib/workflow"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import {
  updateManagedPortfolio,
  type ManagedPortfolioInput,
} from "@/features/portfolios/api"
import { ManagedProfileFields } from "@/features/portfolios/components/managed-profile-fields"
import {
  managedProfileDraft,
  managedProfileInput,
} from "@/features/portfolios/lib/managed-profile-draft"
import type { Portfolio } from "@/features/portfolios/types"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { updateManagedUser, getAssignableRoles } from "../api/users-api"
import { userQueryKeys } from "../api/query-keys"
import type { ManagedUser, ManagedUserInput } from "../types/managed-user"
const KEEP_ROLES = "__KEEP_CURRENT_ROLES__"
type Props = {
  user: ManagedUser
  /** Loaded only for administrators, who may edit the whole profile. */
  profile?: Portfolio
  formId?: string
  statusControl?: ReactNode
  onSaved: () => void
}
export function UserForm({
  user,
  profile,
  formId = "account-form",
  statusControl,
  onSaved,
}: Props) {
  const client = useQueryClient(),
    actor = useCurrentUser()
  const volunteerAccount = user.roleCodes?.includes("VOLUNTEER")
  // The server refuses it too, so nobody loses their own access by mistake.
  const ownAdministratorAccount =
    actor.data?.id === user.id && Boolean(user.roleCodes?.includes("ADMIN"))
  const roles = useQuery({
    queryKey: ["assignable-roles", actor.data?.id],
    queryFn: getAssignableRoles,
    enabled:
      Boolean(actor.data?.id) && !volunteerAccount && !ownAdministratorAccount,
  })
  const [draft, setDraft] = useState<ManagedUserInput>({
    firstName: user.firstName,
    lastName: user.lastName,
    username: user.username,
    email: user.email,
    role: KEEP_ROLES,
  })
  const [validation, setValidation] = useState("")
  // Keep the values the form opened with; a background refresh must not turn
  // someone else's newer change into one of ours.
  const [openedProfile] = useState(profile)
  const [profileDraft, setProfileDraft] = useState(() =>
    profile ? managedProfileDraft(profile) : null
  )
  const [profileErrors, setProfileErrors] = useState<Record<string, string>>({})
  const countries = useCountryOptions(false, Boolean(openedProfile))
  const mutation = useMutation({
    mutationFn: async (profileInput: ManagedPortfolioInput | null) => {
      const body = {
        email: draft.email.trim(),
        username: draft.username.trim() || null,
        first_name: draft.firstName.trim(),
        last_name: draft.lastName.trim() || null,
      }
      const saved = await updateManagedUser(user.id, {
        ...body,
        ...(draft.role === KEEP_ROLES ? {} : { role_id: draft.role }),
      })
      if (profileInput) {
        try {
          await updateManagedPortfolio(user.id, profileInput)
        } catch (error) {
          throw new Error(
            `The account details were saved, but the profile details were not. ${managementError(error)}`
          )
        }
      }
      return saved
    },
    onError: () => client.invalidateQueries({ queryKey: userQueryKeys.all }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: userQueryKeys.all })
      toast.success("Account updated.")
      onSaved()
    },
  })
  const changes = useFormChanges({ draft, profileDraft }, (values) => {
    setDraft(values.draft)
    setProfileDraft(values.profileDraft)
    setProfileErrors({})
    setValidation("")
    mutation.reset()
  })
  const accountFields = (
    <>
      <div className="grid gap-5 sm:grid-cols-2">
        {(
          [
            ["firstName", "First name"],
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
          <Label htmlFor={`${formId}-username`}>Username *</Label>
          <Input
            id={`${formId}-username`}
            value={draft.username}
            onChange={(e) => setDraft({ ...draft, username: e.target.value })}
            minLength={3}
            maxLength={100}
            pattern="[A-Za-z0-9_.-]+"
            required
            disabled={mutation.isPending}
          />
        </div>
      </div>
    </>
  )
  const roleFields = volunteerAccount ? (
    <dl>
      <ProfileField label="Assigned role" value={user.role} />
    </dl>
  ) : ownAdministratorAccount ? (
    <>
      <dl>
        <ProfileField label="Assigned role" value={user.role} />
      </dl>
      <p className="text-sm text-muted-foreground">
        You cannot remove your own administrator role. Another administrator can
        change it for you. Changing your email address signs you out until you
        verify the new one.
      </p>
    </>
  ) : (
    <>
      <Choice
        label="Assigned role"
        value={draft.role}
        onChange={(role) => setDraft({ ...draft, role })}
        options={[
          {
            value: KEEP_ROLES,
            label: `Keep current role (${user.role})`,
          },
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
      <p className="text-sm text-muted-foreground">
        Changing the email address requires verification again and revokes
        existing sessions. Selecting a new role replaces the account’s current
        role.
      </p>
    </>
  )
  return (
    <div className="w-full space-y-6">
      <form
        id={formId}
        className="space-y-5"
        onSubmit={(e) => {
          e.preventDefault()
          if (mutation.isPending) return
          setValidation("")
          if (!draft.firstName.trim() || !draft.email.trim()) {
            setValidation("Enter a first name and valid email address.")
            return
          }
          let profileInput: ManagedPortfolioInput | null = null
          if (openedProfile && profileDraft) {
            const result = managedProfileInput(
              openedProfile,
              profileDraft,
              Boolean(
                countries.data?.find(
                  (country) =>
                    country.id === profileDraft.personal.nationality_country_id
                )?.is_bhutan
              )
            )
            setProfileErrors(result.errors)
            if (Object.keys(result.errors).length) {
              setValidation("Check the highlighted profile details.")
              return
            }
            profileInput = result.input
          }
          mutation.mutate(profileInput)
        }}
      >
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0 space-y-6">
            <ProfileSection title="Account details" icon={IdCard}>
              <div className="space-y-5">{accountFields}</div>
            </ProfileSection>
            {openedProfile && profileDraft && (
              <ManagedProfileFields
                data={openedProfile}
                draft={profileDraft}
                onChange={(update) =>
                  setProfileDraft((current) => current && update(current))
                }
                errors={profileErrors}
                onErrors={setProfileErrors}
                disabled={mutation.isPending}
              />
            )}
          </div>
          <div className="min-w-0 space-y-6">
            <ProfileSection title="Access" icon={ShieldCheck}>
              <div className="space-y-4">{roleFields}</div>
            </ProfileSection>
            {statusControl}
          </div>
        </div>
        {(validation || mutation.isError) && (
          <p role="alert" className="text-sm text-destructive">
            {validation || managementError(mutation.error)}
          </p>
        )}
        <FormActions
          changes={changes}
          pending={mutation.isPending}
          saved={mutation.isSuccess}
        />
      </form>
    </div>
  )
}
