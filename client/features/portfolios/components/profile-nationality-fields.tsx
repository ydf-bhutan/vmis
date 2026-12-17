"use client"

import { CountrySelect } from "@/features/locations/components/selectors/country-select"
import { Choice } from "@/features/locations/components/management-controls"
import { RegistrationField } from "@/features/registration/components/registration-field"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"

export function ProfileNationalityFields({
  countryId,
  status,
  cid,
  onChange,
  errors = {},
  disabled = false,
  managed = false,
}: {
  countryId: string
  status: string
  cid: string
  onChange: (countryId: string, status: string, cid: string) => void
  errors?: Record<string, string>
  disabled?: boolean
  /** An administrator is editing someone else, who may have an incomplete profile. */
  managed?: boolean
}) {
  const countries = useCountryOptions()
  const bhutanese = countries.data?.find(
    (country) => country.id === countryId
  )?.is_bhutan
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <div className="space-y-2">
        <CountrySelect
          label="Nationality (country)"
          required={!managed}
          value={countryId}
          onValueChange={(id) => onChange(id, "", "")}
          disabled={disabled}
        />
        {errors.nationality && (
          <p role="alert" className="text-xs text-destructive">
            {errors.nationality}
          </p>
        )}
      </div>
      {bhutanese && (
        <Choice
          label="CID"
          required={!managed}
          value={status}
          placeholder="Select an option"
          onChange={(next) =>
            onChange(countryId, next, next === "NO_CID" ? "" : cid)
          }
          disabled={disabled}
          options={[
            { value: "HAS_CID", label: managed ? "Has a CID" : "I have a CID" },
            {
              value: "NO_CID",
              label: managed ? "No CID" : "I don't have a CID",
            },
          ]}
        />
      )}
      {bhutanese && status === "HAS_CID" && (
        <RegistrationField
          name="cid"
          label="CID number"
          required
          value={cid}
          onChange={(_, next) => onChange(countryId, status, next)}
          inputMode="numeric"
          maxLength={11}
          error={errors.cid}
          disabled={disabled}
        />
      )}
      {errors.cidStatus && (
        <p role="alert" className="text-xs text-destructive">
          {errors.cidStatus}
        </p>
      )}
    </div>
  )
}
