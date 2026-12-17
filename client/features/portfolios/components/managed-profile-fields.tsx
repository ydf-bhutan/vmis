"use client"

import { useId } from "react"
import { GraduationCap, MapPin, NotebookText, UserRound } from "lucide-react"
import { ProfileSection } from "@/components/profile-section"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Choice } from "@/features/locations/components/management-controls"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import type { ManagedProfileDraft } from "../lib/managed-profile-draft"
import type { Portfolio } from "../types"
import {
  genderOptions,
  maritalStatusOptions,
  ProfileAddressFields,
  ProfilePhoneField,
} from "./profile-detail-fields"
import { ProfileNationalityFields } from "./profile-nationality-fields"
import { ProgrammeFields } from "./programme-fields"

/** Another person's profile, edited by an administrator inside the account form. */
export function ManagedProfileFields({
  data,
  draft,
  onChange,
  errors,
  onErrors,
  disabled,
}: {
  data: Portfolio
  draft: ManagedProfileDraft
  onChange: (
    update: (current: ManagedProfileDraft) => ManagedProfileDraft
  ) => void
  errors: Record<string, string>
  onErrors: (errors: Record<string, string>) => void
  disabled: boolean
}) {
  const id = useId()
  const countries = useCountryOptions()
  const p = draft.personal
  const personal = (change: Partial<ManagedProfileDraft["personal"]>) =>
    onChange((current) => ({
      ...current,
      personal: { ...current.personal, ...change },
    }))
  const country =
    countries.data?.find((row) => row.id === p.country_id) ??
    (data.country?.id === p.country_id ? data.country : null)
  return (
    <>
      <ProfileSection title="Personal details" icon={UserRound}>
        <div className="space-y-5">
          <ProfileNationalityFields
            countryId={p.nationality_country_id}
            status={p.cid_status}
            cid={p.cid}
            onChange={(nationality_country_id, cid_status, cid) =>
              personal({ nationality_country_id, cid_status, cid })
            }
            errors={errors}
            disabled={disabled}
            managed
          />
          <div className="grid gap-5 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor={`${id}-birth`}>Date of birth</Label>
              <Input
                id={`${id}-birth`}
                type="date"
                value={p.date_of_birth}
                onChange={(event) =>
                  personal({ date_of_birth: event.target.value })
                }
                disabled={disabled}
                autoComplete="off"
                aria-invalid={Boolean(errors.date_of_birth)}
                aria-describedby={
                  errors.date_of_birth ? `${id}-birth-error` : undefined
                }
              />
              {errors.date_of_birth && (
                <p
                  id={`${id}-birth-error`}
                  role="alert"
                  className="text-xs text-destructive"
                >
                  {errors.date_of_birth}
                </p>
              )}
            </div>
            <Choice
              label="Gender"
              value={p.gender || "none"}
              onChange={(value) =>
                personal({ gender: value === "none" ? "" : value })
              }
              disabled={disabled}
              options={genderOptions}
            />
            <Choice
              label="Marital status"
              value={p.marital_status || "none"}
              onChange={(value) =>
                personal({ marital_status: value === "none" ? "" : value })
              }
              disabled={disabled}
              options={maritalStatusOptions}
            />
          </div>
          <ProfilePhoneField
            value={p.phone}
            country={draft.phoneCountry}
            onChange={(phone) => personal({ phone })}
            onCountryChange={(phoneCountry) =>
              onChange((current) => ({ ...current, phoneCountry }))
            }
            error={errors.phone}
            onError={(phone) => onErrors({ ...errors, phone })}
            disabled={disabled}
          />
        </div>
      </ProfileSection>
      <ProfileSection title="Current address" icon={MapPin}>
        <div className="space-y-5">
          <ProfileAddressFields
            value={p}
            onChange={personal}
            bhutan={Boolean(country?.is_bhutan)}
            countrySelected={Boolean(country)}
            disabled={disabled}
          />
        </div>
      </ProfileSection>
      <ProfileSection title="Education and experience" icon={GraduationCap}>
        <div className="space-y-5">
          <ProgrammeFields
            data={data}
            draft={draft.programme}
            onChange={(field, value) =>
              onChange((current) => ({
                ...current,
                programme: { ...current.programme, [field]: value },
              }))
            }
            disabled={disabled}
          />
        </div>
      </ProfileSection>
      <ProfileSection title="About" icon={NotebookText}>
        <div className="space-y-2">
          <Label htmlFor={`${id}-bio`}>Short introduction</Label>
          <Textarea
            id={`${id}-bio`}
            value={p.bio}
            onChange={(event) => personal({ bio: event.target.value })}
            maxLength={2000}
            disabled={disabled}
          />
        </div>
      </ProfileSection>
    </>
  )
}
