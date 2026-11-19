"use client"

import { ProfileNationalityFields } from "./profile-nationality-fields"
import { RegistrationField } from "@/features/registration/components/registration-field"
import { genders } from "@/features/registration/data/registration-options"
import { CountrySelect } from "@/features/locations/components/selectors/country-select"
import { LocationCascadeSelect } from "@/features/locations/components/selectors/location-cascade-select"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import { QualificationPicker } from "./qualification-picker"
import type { SetupPersonal } from "../lib/setup-draft"
import type { Portfolio } from "../types"

export function SetupPersonalFields({
  value,
  onChange,
  errors,
  disabled,
  data,
}: {
  value: SetupPersonal
  onChange: (update: (current: SetupPersonal) => SetupPersonal) => void
  errors: Record<string, string>
  disabled: boolean
  data: Portfolio
}) {
  const countries = useCountryOptions()
  const country =
    countries.data?.find((c) => c.id === value.country) ??
    (data.country?.id === value.country ? data.country : null)
  const change = (name: keyof SetupPersonal, next: string) =>
    onChange((current) => ({ ...current, [name]: next }))
  return (
    <div className="space-y-6">
      <section className="space-y-4">
        <h2 className="font-semibold">Personal information</h2>
        <div className="grid gap-4 sm:grid-cols-3">
          {(
            [
              ["firstName", "First name"],
              ["middleName", "Middle name"],
              ["lastName", "Last name"],
            ] as const
          ).map(([name, label]) => (
            <RegistrationField
              key={name}
              name={name}
              label={label}
              value={value[name]}
              onChange={change}
              required={name === "firstName"}
              error={errors[name]}
              maxLength={100}
              autoComplete={
                name === "firstName"
                  ? "given-name"
                  : name === "lastName"
                    ? "family-name"
                    : "additional-name"
              }
              disabled={disabled}
            />
          ))}
        </div>
        <ProfileNationalityFields
          countryId={value.nationalityCountryId ?? ""}
          status={value.cidStatus ?? ""}
          cid={value.cid ?? ""}
          onChange={(nationalityCountryId, cidStatus, cid) =>
            onChange((current) => ({
              ...current,
              nationalityCountryId,
              cidStatus,
              cid,
            }))
          }
          errors={errors}
          disabled={disabled}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <RegistrationField
            name="dateOfBirth"
            label="Date of birth"
            value={value.dateOfBirth}
            onChange={change}
            type="date"
            autoComplete="bday"
            required
            error={errors.dateOfBirth}
            disabled={disabled}
          />
          <RegistrationField
            name="gender"
            label="Gender"
            value={value.gender}
            onChange={change}
            options={genders}
            required
            error={errors.gender}
            disabled={disabled}
          />
          <RegistrationField
            name="maritalStatus"
            label="Marital status"
            value={value.maritalStatus}
            onChange={change}
            options={[
              "Single",
              "Married",
              "Divorced",
              "Widowed",
              "Separated",
              "Other",
              "Prefer not to say",
            ]}
            disabled={disabled}
          />
          <QualificationPicker
            value={value.highestQualificationId}
            valueName={value.highestQualificationName}
            onChange={(highestQualificationId, highestQualificationName) =>
              onChange((current) => ({
                ...current,
                highestQualificationId,
                highestQualificationName,
              }))
            }
            disabled={disabled}
          />
        </div>
      </section>
      <section className="space-y-4 border-t pt-5">
        <h2 className="font-semibold">About you</h2>
        <p className="text-sm text-muted-foreground">
          Write a short introduction for your profile. Coordinators and
          authorized programme staff can see it.
        </p>
        <RegistrationField
          name="bio"
          label="Bio"
          value={value.bio}
          onChange={change}
          type="textarea"
          maxLength={2000}
          disabled={disabled}
        />
      </section>
      <section className="space-y-4 border-t pt-5">
        <h2 className="font-semibold">Contact information</h2>
        <RegistrationField
          name="phone"
          label="Contact number"
          value={value.phone}
          onChange={change}
          type="tel"
          phoneCountry={value.phoneCountry}
          onPhoneCountryChange={(country) => change("phoneCountry", country)}
          validatePhoneOnBlur={false}
          required
          error={errors.phone}
          disabled={disabled}
        />
      </section>
      <section className="space-y-4 border-t pt-5">
        <h2 className="font-semibold">Current address</h2>
        {country?.iso2 === "BT" ? (
          <LocationCascadeSelect
            countryId={value.country}
            includeCountry
            layout="grid"
            onCountryChange={(nextCountry) =>
              onChange((current) => ({
                ...current,
                country: nextCountry,
                locationId: "",
                address: "",
              }))
            }
            value={value.locationId || null}
            onValueChange={(id) => change("locationId", id ?? "")}
            disabled={disabled}
          />
        ) : (
          <>
            <CountrySelect
              value={value.country}
              onValueChange={(nextCountry) =>
                onChange((current) => ({
                  ...current,
                  country: nextCountry,
                  locationId: "",
                  address: "",
                }))
              }
              disabled={disabled}
            />
            {country && (
              <RegistrationField
                name="address"
                label="Address details (optional)"
                value={value.address}
                onChange={change}
                type="textarea"
                maxLength={2000}
                disabled={disabled}
              />
            )}
          </>
        )}
      </section>
    </div>
  )
}
