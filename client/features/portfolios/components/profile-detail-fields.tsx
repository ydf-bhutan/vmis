"use client"

import { useId } from "react"
import type { CountryCode } from "libphonenumber-js/max"
import { Label } from "@/components/ui/label"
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
