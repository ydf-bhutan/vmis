"use client"
import { useFormChanges } from "@/hooks/use-form-changes"
import { CatalogEditorSection as RecordPage } from "@/features/catalog-management/components/catalog-editor-section"
import { CATALOG_NAME_MAX_LENGTH } from "@/features/catalog-management/lib/catalog-limits"
import { useState, type FormEvent } from "react"
import {
  useAdminLocation,
  useAdminTypeOptions,
  useParentRules,
} from "@/features/locations/hooks/use-admin-locations"
import { useLocationMutation } from "@/features/locations/hooks/use-location-mutations"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  Choice,
  QueryState,
} from "@/features/locations/components/management-controls"
import {
  TextField,
  ToggleField,
  FormFooter,
  fieldErrors,
  type FormErrors,
} from "@/features/locations/components/record-forms"
import { LocationSearchSelect } from "@/features/locations/components/selectors/location-search-select"
import {
  allowedParentTypes,
  canBeRoot,
  errorMessage,
} from "@/features/locations/lib/location-utils"
import { locationSchema } from "@/features/locations/schemas/location-schemas"
import type {
  Country,
  Location,
  LocationSummary,
  LocationType,
  ParentRule,
} from "@/features/locations/types"

function LocationEditor({
  country,
  row,
  types,
  rules,
  onClose,
}: {
  country: Country
  row?: Location
  types: LocationType[]
  rules: ParentRule[]
  onClose: () => void
}) {
  const mutation = useLocationMutation()
  const [typeId, setTypeId] = useState(row?.location_type_id ?? ""),
    [parent, setParent] = useState<LocationSummary | null>(null)
  const [values, setValues] = useState({
    name: row?.name ?? "",
    local_name: row?.local_name ?? "",
    latitude: row?.latitude ?? "",
    longitude: row?.longitude ?? "",
    sort_order: String(row?.sort_order ?? 0),
    is_active: row?.is_active ?? true,
  })
  const [errors, setErrors] = useState<FormErrors>({}),
    [error, setError] = useState("")
  const currentType = types.find((type) => type.id === typeId),
    parents = allowedParentTypes(currentType, types, rules),
    rootAllowed = Boolean(typeId) && canBeRoot(typeId, rules)
  const changes = useFormChanges({ typeId, parent, values }, (next) => {
    setTypeId(next.typeId)
    setParent(next.parent)
    setValues(next.values)
    setErrors({})
    setError("")
  })
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (mutation.isPending) return
    setError("")
    const result = locationSchema.safeParse({
      ...values,
      country_id: country.id,
      location_type_id: typeId,
      parent_id: row ? row.parent_id : (parent?.id ?? null),
    })
    if (!result.success) {
      setErrors(fieldErrors(result.error))
      return
    }
    if (!row && !rootAllowed && !parent) {
      setErrors({ parent_id: "Select a valid parent location." })
      return
    }
    setErrors({})
    const { country_id, location_type_id, parent_id, is_active, ...editable } =
      result.data
    try {
      await mutation.mutateAsync({
        kind: "location",
        id: row?.id,
        countryId: country.id,
        data: row
          ? editable
          : { ...editable, country_id, location_type_id, parent_id, is_active },
      })
      onClose()
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }
  return (
    <RecordPage
      title={row ? "Edit Location" : "Add Location"}
      description={
        row
          ? "Edit location details. Use Move for parent changes."
          : `Add an area to ${country.name}'s configured hierarchy.`
      }
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form noValidate onSubmit={submit} className="space-y-5">
        <fieldset disabled={mutation.isPending} className="space-y-4">
          <p className="text-sm">
            <span className="font-medium">Country:</span> {country.name}
          </p>
          <Choice
            label="Location Type"
            required
            value={typeId}
            disabled={Boolean(row)}
            onChange={(value) => {
              setTypeId(value)
              setParent(null)
              setErrors({})
            }}
            options={types
              .filter(
                (type) => type.is_active || type.id === row?.location_type_id
              )
              .map((type) => ({ value: type.id, label: type.name }))}
          />
          {errors.location_type_id && (
            <p role="alert" className="text-xs text-destructive">
              {errors.location_type_id}
            </p>
          )}
          {!row && typeId && (
            <>
              <p className="text-xs text-muted-foreground">
                {rootAllowed
                  ? "Leave the parent empty to create a root location."
                  : "This type requires a configured parent location."}
              </p>
              {parents.length > 0 && (
                <LocationSearchSelect
                  countryId={country.id}
                  types={types}
                  allowedTypeIds={parents
                    .filter((type) => type.is_active)
                    .map((type) => type.id)}
                  value={parent}
                  onValueChange={setParent}
                  admin
                  label="Parent Location"
                  disabled={mutation.isPending}
                  allowNone={rootAllowed}
                />
              )}
              {errors.parent_id && (
                <p role="alert" className="text-xs text-destructive">
                  {errors.parent_id}
                </p>
              )}
            </>
          )}
          {(
            [
              "name",
              "local_name",
              "latitude",
              "longitude",
              "sort_order",
            ] as const
          ).map((key) => (
            <TextField
              key={key}
              label={
                {
                  name: "Name",
                  local_name: "Local Name",
                  latitude: "Latitude",
                  longitude: "Longitude",
                  sort_order: "Sort Order",
                }[key]
              }
              required={key === "name"}
              type={
                ["latitude", "longitude", "sort_order"].includes(key)
                  ? "number"
                  : "text"
              }
              value={values[key]}
              maxLength={
                key === "name" || key === "local_name"
                  ? CATALOG_NAME_MAX_LENGTH
                  : undefined
              }
              helper={
                key === "local_name"
                  ? "Optional name in the local language."
                  : undefined
              }
              error={errors[key]}
              onChange={(value) => setValues({ ...values, [key]: value })}
            />
          ))}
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
          changes={changes}
          editing={Boolean(row)}
        />
      </form>
    </RecordPage>
  )
}
export function LocationForm({
  country,
  id,
  onClose,
}: {
  country: Country
  id?: string
  onClose: () => void
}) {
  const access = usePermissions(),
    types = useAdminTypeOptions(
      country.id,
      access.can("locations.read_inactive")
    ),
    rules = useParentRules(country.id, access.can("locations.read_inactive")),
    detail = useAdminLocation(country.id, id ?? "")
  const loading =
      types.isPending || rules.isPending || Boolean(id && detail.isPending),
    error = types.error ?? rules.error ?? (id ? detail.error : null)
  if (loading || error)
    return (
      <RecordPage
        title={id ? "Edit Location" : "Add Location"}
        description="Loading country hierarchy and location details."
        onClose={onClose}
      >
        <QueryState
          loading={loading}
          error={error}
          retry={() => {
            void types.refetch()
            void rules.refetch()
            if (id) void detail.refetch()
          }}
        />
      </RecordPage>
    )
  return (
    <LocationEditor
      key={id ?? "new"}
      country={country}
      row={id ? detail.data : undefined}
      types={types.data ?? []}
      rules={rules.data ?? []}
      onClose={onClose}
    />
  )
}
