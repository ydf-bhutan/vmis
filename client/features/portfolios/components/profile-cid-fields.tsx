"use client"

import { Choice } from "@/features/locations/components/management-controls"
import { RegistrationField } from "@/features/registration/components/registration-field"

export function ProfileCidFields({
  status,
  cid,
  onChange,
  errors = {},
  disabled = false,
  managed = false,
}: {
  status: string
  cid: string
  onChange: (status: string, cid: string) => void
  errors?: Record<string, string>
  disabled?: boolean
  /** An administrator is editing someone else, who may have an incomplete profile. */
  managed?: boolean
}) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <Choice
        label="CID"
        name="cidStatus"
        required={!managed}
        value={status}
        placeholder="Select an option"
        onChange={(next) => onChange(next, next === "NO_CID" ? "" : cid)}
        error={errors.cidStatus}
        disabled={disabled}
        options={[
          { value: "HAS_CID", label: managed ? "Has a CID" : "I have a CID" },
          {
            value: "NO_CID",
            label: managed ? "No CID" : "I don't have a CID",
          },
        ]}
      />
      {status === "HAS_CID" && (
        <RegistrationField
          name="cid"
          label="CID number"
          required
          value={cid}
          onChange={(_, next) => onChange(status, next)}
          inputMode="numeric"
          maxLength={11}
          error={errors.cid}
          disabled={disabled}
        />
      )}
    </div>
  )
}
