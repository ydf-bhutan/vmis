"use client"
import { useFormChanges } from "@/hooks/use-form-changes"
import { CatalogEditorSection as RecordPage } from "@/features/catalog-management/components/catalog-editor-section"
import { useState, type FormEvent } from "react"
import {
  useAdminTypeOptions,
  useParentRules,
} from "@/features/locations/hooks/use-admin-locations"
import { useLocationMutation } from "@/features/locations/hooks/use-location-mutations"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { QueryState } from "@/features/locations/components/management-controls"
import {
  FormFooter,
  ToggleField,
} from "@/features/locations/components/record-forms"
import {
  LocationSearchSelect,
  SelectionPath,
} from "@/features/locations/components/selectors/location-search-select"
import {
  allowedParentTypes,
  canBeRoot,
  errorMessage,
} from "@/features/locations/lib/location-utils"
import { locationMoveSchema } from "@/features/locations/schemas/location-schemas"
import type { Country, LocationSummary } from "@/features/locations/types"

export function MoveLocationForm({
  country,
  row,
  onClose,
}: {
  country: Country
  row: LocationSummary
  onClose: () => void
}) {
  const access = usePermissions(),
    types = useAdminTypeOptions(
      country.id,
      access.can("locations.read_inactive")
    ),
    rules = useParentRules(country.id, access.can("locations.read_inactive")),
    mutation = useLocationMutation()
  const [parent, setParent] = useState<LocationSummary | null>(null),
    [root, setRoot] = useState(false),
    [confirmed, setConfirmed] = useState(false),
    [error, setError] = useState("")
  const parents = allowedParentTypes(
      types.data?.find((type) => type.id === row.location_type_id),
      types.data ?? [],
      rules.data ?? []
    ),
    rootAllowed = canBeRoot(row.location_type_id, rules.data ?? [])
  const changes = useFormChanges({ parent, root }, (next) => {
    setParent(next.parent)
    setRoot(next.root)
  })
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (mutation.isPending) return
    setError("")
    const next = root ? null : (parent?.id ?? null)
    if (!confirmed) {
      setError(
        "Confirm that you understand this move affects descendant paths."
      )
      return
    }
    if ((!root && !parent) || (root && !rootAllowed)) {
      setError("Select a valid new parent.")
      return
    }
    if (next === row.parent_id) {
      setError("Choose a different parent.")
      return
    }
    const result = locationMoveSchema.safeParse({ parent_id: next })
    if (!result.success) {
      setError(result.error.issues[0].message)
      return
    }
    try {
      await mutation.mutateAsync({
        kind: "move",
        id: row.id,
        countryId: country.id,
        parentId: next,
      })
      onClose()
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }
  return (
    <RecordPage
      title={`Move ${row.name}`}
      description="Moving a location also changes the hierarchy path of its descendants."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <QueryState
        loading={types.isPending || rules.isPending}
        error={types.error ?? rules.error}
        retry={() => {
          void types.refetch()
          void rules.refetch()
        }}
      >
        <form noValidate onSubmit={submit} className="space-y-5">
          <p className="text-sm font-medium">Current location path</p>
          <SelectionPath id={row.id} active={row.is_active} />
          <fieldset disabled={mutation.isPending} className="space-y-4">
            {rootAllowed && (
              <ToggleField
                label="Move to country root"
                checked={root}
                onChange={(value) => {
                  setRoot(value)
                  setParent(null)
                  setConfirmed(false)
                }}
              />
            )}
            {!root && (
              <LocationSearchSelect
                countryId={country.id}
                value={parent}
                onValueChange={(value) => {
                  setParent(value)
                  setConfirmed(false)
                }}
                types={types.data}
                allowedTypeIds={parents
                  .filter((type) => type.is_active)
                  .map((type) => type.id)}
                excludedIds={[row.id]}
                label="New Parent"
                admin
                allowNone={false}
                disabled={mutation.isPending}
              />
            )}
            <ToggleField
              label="I understand this changes descendant paths."
              checked={confirmed}
              onChange={setConfirmed}
            />
          </fieldset>
          <FormFooter
            pending={mutation.isPending}
            error={error}
            onClose={onClose}
            changes={changes}
          />
        </form>
      </QueryState>
    </RecordPage>
  )
}
