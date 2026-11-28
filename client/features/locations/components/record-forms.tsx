"use client"
import { CatalogEditorSection as RecordPage } from "@/features/catalog-management/components/catalog-editor-section"
import { CATALOG_NAME_MAX_LENGTH } from "@/features/catalog-management/lib/catalog-limits"
import { CatalogCharacterCount } from "@/features/catalog-management/components/catalog-character-count"
import { useId, useState, type FormEvent } from "react"
import type { ZodError } from "zod"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Checkbox } from "@/components/ui/checkbox"
import { Button } from "@/components/ui/button"
import { useLocationMutation } from "@/features/locations/hooks/use-location-mutations"
import {
  countrySchema,
  locationTypeSchema,
} from "@/features/locations/schemas/location-schemas"
import { Choice } from "@/features/locations/components/management-controls"
import {
  errorMessage,
  readableLabel,
} from "@/features/locations/lib/location-utils"
import {
  locationCategories,
  type Country,
  type LocationType,
} from "@/features/locations/types"

export type FormErrors = Record<string, string>
export function fieldErrors(error: ZodError): FormErrors {
  const result: FormErrors = {}
  for (const issue of error.issues)
    result[String(issue.path[0])] ??= issue.message
  return result
}
export function TextField({
  label,
  value,
  onChange,
  required,
  error,
  type = "text",
  maxLength,
  helper,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  required?: boolean
  error?: string
  type?: string
  maxLength?: number
  helper?: string
}) {
  const id = useId()
  return (
    <div className="min-w-0 space-y-2">
      <Label htmlFor={id}>
        {label}
        {required ? " *" : ""}
      </Label>
      <Input
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        type={type}
        maxLength={maxLength}
        step={type === "number" ? "any" : undefined}
        aria-invalid={Boolean(error)}
        aria-describedby={error || helper ? `${id}-help` : undefined}
        className="bg-card"
      />
      {maxLength === CATALOG_NAME_MAX_LENGTH && (
        <CatalogCharacterCount
          value={value}
          maxLength={CATALOG_NAME_MAX_LENGTH}
        />
      )}
      {(error || helper) && (
        <p
          id={`${id}-help`}
          className={
            error ? "text-xs text-destructive" : "text-xs text-muted-foreground"
          }
        >
          {error ?? helper}
        </p>
      )}
    </div>
  )
}
export function ToggleField({
  label,
  checked,
  onChange,
}: {
  label: string
  checked: boolean
  onChange: (value: boolean) => void
}) {
  const id = useId()
  return (
    <div className="flex items-center gap-2">
      <Checkbox
        id={id}
        checked={checked}
        onCheckedChange={(value) => onChange(Boolean(value))}
      />
      <Label htmlFor={id}>{label}</Label>
    </div>
  )
}
export function FormFooter({
  pending,
  error,
  onClose,
}: {
  pending: boolean
  error: string
  onClose: () => void
}) {
  return (
    <>
      <p
        role={error ? "alert" : undefined}
        className="text-sm text-destructive"
      >
        {error}
      </p>
      <div className="flex justify-end gap-2 border-t pt-4">
        <Button
          type="button"
          variant="outline"
          onClick={onClose}
          disabled={pending}
        >
          Cancel
        </Button>
        <Button type="submit" disabled={pending}>
          {pending ? "Saving…" : "Save"}
        </Button>
      </div>
    </>
  )
}

export function CountryForm({
  row,
  onClose,
}: {
  row?: Country
  onClose: () => void
}) {
  const mutation = useLocationMutation()
  const [values, setValues] = useState({
    name: row?.name ?? "",
    official_name: row?.official_name ?? "",
    iso2: row?.iso2 ?? "",
    iso3: row?.iso3 ?? "",
    numeric_code: row?.numeric_code ?? "",
    structured_locations_enabled: row?.structured_locations_enabled ?? false,
    is_active: row?.is_active ?? true,
  })
  const [errors, setErrors] = useState<FormErrors>({}),
    [error, setError] = useState("")
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (mutation.isPending) return
    setError("")
    const result = countrySchema.safeParse(values)
    if (!result.success) {
      setErrors(fieldErrors(result.error))
      return
    }
    setErrors({})
    const { is_active, ...editable } = result.data
    try {
      await mutation.mutateAsync({
        kind: "country",
        id: row?.id,
        data: row ? editable : { ...editable, is_active },
      })
      onClose()
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }
  return (
    <RecordPage
      title={row ? "Edit Country" : "Add Country"}
      description="Configure country codes and structured location support."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form noValidate onSubmit={submit} className="space-y-5">
        <fieldset disabled={mutation.isPending} className="space-y-4">
          {(
            ["name", "official_name", "iso2", "iso3", "numeric_code"] as const
          ).map((key) => (
            <TextField
              key={key}
              label={
                {
                  name: "Name",
                  official_name: "Official Name",
                  iso2: "ISO 2",
                  iso3: "ISO 3",
                  numeric_code: "Numeric Code",
                }[key]
              }
              value={values[key]}
              required={["name", "iso2", "iso3"].includes(key)}
              maxLength={
                {
                  name: CATALOG_NAME_MAX_LENGTH,
                  official_name: CATALOG_NAME_MAX_LENGTH,
                  iso2: 2,
                  iso3: 3,
                  numeric_code: 3,
                }[key]
              }
              error={errors[key]}
              onChange={(value) =>
                setValues({
                  ...values,
                  [key]: key.startsWith("iso") ? value.toUpperCase() : value,
                })
              }
            />
          ))}
          <ToggleField
            label="Structured Locations Enabled"
            checked={values.structured_locations_enabled}
            onChange={(value) =>
              setValues({ ...values, structured_locations_enabled: value })
            }
          />
          {!row && (
            <ToggleField
              label="Active"
              checked={values.is_active}
              onChange={(value) => setValues({ ...values, is_active: value })}
            />
          )}
        </fieldset>
        <FormFooter
          pending={mutation.isPending}
          error={error}
          onClose={onClose}
        />
      </form>
    </RecordPage>
  )
}
export function LocationTypeForm({
  row,
  country,
  onClose,
}: {
  row?: LocationType
  country: Country
  onClose: () => void
}) {
  const mutation = useLocationMutation()
  const [values, setValues] = useState({
    country_id: country.id,
    name: row?.name ?? "",
    code: row?.code ?? "",
    category: row?.category ?? "ADMINISTRATIVE",
    level_order: String(row?.level_order ?? 10),
    sort_order: String(row?.sort_order ?? 0),
    is_required: row?.is_required ?? false,
    is_active: row?.is_active ?? true,
  })
  const [errors, setErrors] = useState<FormErrors>({}),
    [error, setError] = useState("")
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (mutation.isPending) return
    setError("")
    const result = locationTypeSchema.safeParse(values)
    if (!result.success) {
      setErrors(fieldErrors(result.error))
      return
    }
    setErrors({})
    const { country_id, is_active, ...editable } = result.data
    try {
      await mutation.mutateAsync({
        kind: "type",
        id: row?.id,
        countryId: country.id,
        data: row ? editable : { ...editable, country_id, is_active },
      })
      onClose()
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }
  return (
    <RecordPage
      title={row ? "Edit Location Type" : "Add Location Type"}
      description="Location types define country-specific terminology such as Dzongkhag, State, District or Chiwog."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form noValidate onSubmit={submit} className="space-y-5">
        <fieldset disabled={mutation.isPending} className="space-y-4">
          <p className="text-sm text-muted-foreground">
            Country: {country.name}
          </p>
          {(["name", "code", "level_order", "sort_order"] as const).map(
            (key) => (
              <TextField
                key={key}
                label={
                  {
                    name: "Name",
                    code: "Code",
                    level_order: "Level Order",
                    sort_order: "Sort Order",
                  }[key]
                }
                required={key !== "sort_order"}
                type={key.endsWith("order") ? "number" : "text"}
                maxLength={
                  key === "name"
                    ? CATALOG_NAME_MAX_LENGTH
                    : key === "code"
                      ? 50
                      : undefined
                }
                value={values[key]}
                error={errors[key]}
                onChange={(value) =>
                  setValues({
                    ...values,
                    [key]: key === "code" ? value.toUpperCase() : value,
                  })
                }
              />
            )
          )}
          <Choice
            label="Category"
            required
            value={values.category}
            onChange={(value) =>
              setValues({
                ...values,
                category: value as typeof values.category,
              })
            }
            options={locationCategories.map((value) => ({
              value,
              label: readableLabel(value),
            }))}
          />
          <ToggleField
            label="Required"
            checked={values.is_required}
            onChange={(value) => setValues({ ...values, is_required: value })}
          />
          {!row && (
            <ToggleField
              label="Active"
              checked={values.is_active}
              onChange={(value) => setValues({ ...values, is_active: value })}
            />
          )}
        </fieldset>
        <FormFooter
          pending={mutation.isPending}
          error={error}
          onClose={onClose}
        />
      </form>
    </RecordPage>
  )
}
