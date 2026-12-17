"use client"

import { useId } from "react"
import type { CountryCode } from "libphonenumber-js/max"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { CountrySelect } from "@/features/locations/components/selectors/country-select"
import { LocationCascadeSelect } from "@/features/locations/components/selectors/location-cascade-select"
import { PhoneInput } from "@/features/registration/components/phone-input"
import { registrationPhoneError } from "@/features/registration/lib/phone"

export const genderOptions = [
  { value: "none", label: "Not specified" },
  { value: "MALE", label: "Male" },
  { value: "FEMALE", label: "Female" },
  { value: "OTHER", label: "Other" },
  { value: "PREFER_NOT_TO_SAY", label: "Prefer not to say" },
]
export const maritalStatusOptions = [
  { value: "none", label: "Not specified" },
  ...[
    "Single",
    "Married",
    "Divorced",
    "Widowed",
    "Separated",
    "Other",
    "Prefer not to say",
  ].map((value) => ({ value, label: value })),
]

export function ProfilePhoneField({
  value,
  country,
  onChange,
  onCountryChange,
  error,
  onError,
  required = false,
  disabled = false,
}: {
  value: string
  country: CountryCode
  onChange: (value: string) => void
  onCountryChange: (country: CountryCode) => void
  error?: string
  onError: (error: string) => void
  required?: boolean
  disabled?: boolean
}) {
  const id = useId()
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>Contact number{required ? " *" : ""}</Label>
      <PhoneInput
        id={id}
        label="Contact number"
        value={value}
        required={required}
        onChange={(next) => {
          onChange(next)
          // Clear stale feedback while editing so blur cannot move the
          // submit button between pointer-down and pointer-up.
          onError("")
        }}
        country={country}
        onCountryChange={onCountryChange}
        onBlur={() =>
          onError(
            value.trim() ? (registrationPhoneError(value, country) ?? "") : ""
          )
        }
        maxLength={30}
        disabled={disabled}
        aria-invalid={Boolean(error)}
        aria-describedby={`${id}-help${error ? ` ${id}-error` : ""}`}
      />
      <p id={`${id}-help`} className="text-xs text-muted-foreground">
        Select the country code, then enter {required ? "the" : "a"} contact
        number.
      </p>
      {error && (
        <p id={`${id}-error`} role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}

export type AddressDraft = {
  country_id: string
  location_id: string
  address_text: string
}

export function ProfileAddressFields({
  value,
  onChange,
  bhutan,
  countrySelected,
  error,
  disabled = false,
}: {
  value: AddressDraft
  onChange: (change: Partial<AddressDraft>) => void
  bhutan: boolean
  countrySelected: boolean
  error?: string
  disabled?: boolean
}) {
  const id = useId()
  const changeCountry = (country_id: string) =>
    onChange({ country_id, location_id: "", address_text: "" })
  return (
    <>
      {bhutan ? (
        <LocationCascadeSelect
          countryId={value.country_id}
          includeCountry
          layout="grid"
          onCountryChange={changeCountry}
          value={value.location_id || null}
          onValueChange={(next) => onChange({ location_id: next ?? "" })}
          disabled={disabled}
        />
      ) : (
        <CountrySelect
          value={value.country_id}
          onValueChange={changeCountry}
          disabled={disabled}
        />
      )}
      {countrySelected && !bhutan && (
        <div className="space-y-2">
          <Label htmlFor={id}>Address details (optional)</Label>
          <Textarea
            id={id}
            value={value.address_text}
            onChange={(event) => onChange({ address_text: event.target.value })}
            maxLength={2000}
            disabled={disabled}
            autoComplete="street-address"
          />
          <p className="text-xs text-muted-foreground">
            Add the town, street or postal address where local location choices
            are unavailable.
          </p>
          {error && (
            <p role="alert" className="text-xs text-destructive">
              {error}
            </p>
          )}
        </div>
      )}
    </>
  )
}
