"use client"
import { useFormChanges } from "@/hooks/use-form-changes"
import { Network } from "lucide-react"
import { CatalogEditorSection as RecordPage } from "@/features/catalog-management/components/catalog-editor-section"
import { useState, type FormEvent, type ReactNode } from "react"
import { ArrowRight, Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { LocationToolbar } from "@/features/locations/components/location-toolbar"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  useAdminTypeOptions,
  useParentRules,
} from "@/features/locations/hooks/use-admin-locations"
import { useLocationMutation } from "@/features/locations/hooks/use-location-mutations"
import {
  Choice,
  Confirmation,
  QueryState,
} from "@/features/locations/components/management-controls"
import {
  fieldErrors,
  FormFooter,
  type FormErrors,
} from "@/features/locations/components/record-forms"
import { parentRuleSchema } from "@/features/locations/schemas/location-schemas"
import { errorMessage } from "@/features/locations/lib/location-utils"

// Rural Dzongkhag -> Gewog -> Chiwog and urban Dzongkhag -> Thromde -> Demkhong.
const BHUTAN_PARENT_RULES = new Set([
  "DZONGKHAG:GEWOG",
  "GEWOG:CHIWOG",
  "DZONGKHAG:THROMDE",
  "THROMDE:DEMKHONG",
])
import type {
  Country,
  LocationType,
  ParentRule,
} from "@/features/locations/types"

function ParentRuleForm({
  country,
  pairs,
  onClose,
}: {
  country: Country
  pairs: Map<LocationType, LocationType[]>
  onClose: () => void
}) {
  const mutation = useLocationMutation(),
    [parent, setParent] = useState(""),
    [child, setChild] = useState(""),
    [error, setError] = useState(""),
    [errors, setErrors] = useState<FormErrors>({})
  const parentType = [...pairs.keys()].find((type) => type.id === parent)
  const changes = useFormChanges({ parent, child }, (next) => {
    setParent(next.parent)
    setChild(next.child)
  })
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (mutation.isPending) return
    setError("")
    const result = parentRuleSchema.safeParse({
      parent_type_id: parent,
      child_type_id: child,
    })
    if (!result.success) {
      setErrors(fieldErrors(result.error))
      return
    }
    setErrors({})
    try {
      await mutation.mutateAsync({
        kind: "rule",
        countryId: country.id,
        parentId: parent,
        childId: child,
      })
      onClose()
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }
  return (
    <RecordPage
      title="Add Parent Rule"
      description={`Configure an allowed parent–child relationship for ${country.name}.`}
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form noValidate onSubmit={submit} className="space-y-5">
        <fieldset disabled={mutation.isPending} className="space-y-4">
          <Choice
            label="Parent Type"
            required
            value={parent}
            onChange={(value) => {
              setParent(value)
              setChild("")
            }}
            options={[...pairs.keys()].map((type) => ({
              value: type.id,
              label: type.name,
            }))}
          />
          {errors.parent_type_id && (
            <p className="text-xs text-destructive">{errors.parent_type_id}</p>
          )}
          <Choice
            label="Child Type"
            required
            value={child}
            disabled={!parent}
            onChange={setChild}
            options={(parentType ? (pairs.get(parentType) ?? []) : []).map(
              (type) => ({ value: type.id, label: type.name })
            )}
          />
          {errors.child_type_id && (
            <p className="text-xs text-destructive">{errors.child_type_id}</p>
          )}
        </fieldset>
        <FormFooter
          pending={mutation.isPending}
          error={error}
          onClose={onClose}
          changes={changes}
        />
      </form>
    </RecordPage>
  )
}
import {
  CatalogBulkProvider,
  CatalogBulkActions,
  BulkSelectAll,
  BulkSelectRow,
} from "@/features/catalog-management/components/catalog-bulk-actions"
import { useLocationBulkActions } from "@/features/locations/hooks/use-location-mutations"

export function ParentRulesTab({
  country,
  countryControl,
  onConfigure,
}: {
  country: Country
  countryControl: ReactNode
  onConfigure: () => void
}) {
  const access = usePermissions(),
    inactive = access.can("locations.read_inactive"),
    types = useAdminTypeOptions(country.id, inactive),
    rules = useParentRules(country.id, inactive),
    mutation = useLocationMutation()
  const [adding, setAdding] = useState(false),
    [removing, setRemoving] = useState<ParentRule | null>(null),
    [error, setError] = useState("")
  const labels = new Map(types.data?.map((type) => [type.id, type.name]) ?? [])
  const activeTypes = (types.data ?? []).filter((type) => type.is_active)
  const existing = new Set(
    rules.data?.map((rule) => `${rule.parent_type_id}:${rule.child_type_id}`)
  )
  const pairs = new Map<LocationType, LocationType[]>()
  for (const parent of activeTypes) {
    const children = activeTypes.filter(
      (child) =>
        child.level_order > parent.level_order &&
        !existing.has(`${parent.id}:${child.id}`) &&
        (!country.is_bhutan ||
          BHUTAN_PARENT_RULES.has(`${parent.code}:${child.code}`))
    )
    if (children.length) pairs.set(parent, children)
  }
  const canAdd =
    country.is_active &&
    access.can("locations.parent_rules.manage") &&
    types.isSuccess &&
    rules.isSuccess &&
    pairs.size > 0
  async function remove() {
    if (!removing || mutation.isPending) return
    setError("")
    try {
      await mutation.mutateAsync({
        kind: "rule",
        countryId: country.id,
        parentId: removing.parent_type_id,
        childId: removing.child_type_id,
        remove: true,
      })
      setRemoving(null)
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }
  const bulk = useLocationBulkActions("parent-rules", country.id)
  if (adding && canAdd)
    return (
      <ParentRuleForm
        country={country}
        pairs={pairs}
        onClose={() => setAdding(false)}
      />
    )
  const addButton = canAdd ? (
    <Button onClick={() => setAdding(true)}>
      <Plus />
      Add Parent Rule
    </Button>
  ) : undefined
  const noRulesMessage = !country.is_active
    ? "Activate this country to add parent rules."
    : pairs.size
      ? "Configure parent rules to connect location types."
      : "Add or activate at least two compatible location types at different levels to create a parent rule."
  return (
    <CatalogBulkProvider
      records={(rules.data ?? []).map((rule) => ({
        id: `${rule.parent_type_id}:${rule.child_type_id}`,
        name: `${labels.get(rule.parent_type_id) ?? "Unavailable type"} to ${labels.get(rule.child_type_id) ?? "Unavailable type"}`,
      }))}
      scope={JSON.stringify([country.id])}
      disabled={rules.isFetching || types.isFetching}
      onDelete={
        access.can("locations.parent_rules.manage") ? bulk.onDelete : undefined
      }
      onComplete={bulk.onComplete}
    >
      <section className="space-y-4">
        <LocationToolbar
          title={`Parent rules in ${country.name}`}
          description="Define which location types can be connected as parent and child."
          secondaryActions={<CatalogBulkActions />}
          action={!!rules.data?.length && addButton}
          onRefresh={() => {
            void types.refetch()
            void rules.refetch()
          }}
          refreshing={types.isFetching || rules.isFetching}
          primaryControl={
            <div className="w-full sm:max-w-sm">{countryControl}</div>
          }
        />
        <QueryState
          emptyTitle={"No parent rules yet"}
          emptyIcon={Network}
          emptyMessage={noRulesMessage}
          emptyAction={
            addButton ??
            (country.is_active && !pairs.size ? (
              <Button variant="outline" onClick={onConfigure}>
                View Location Types
              </Button>
            ) : undefined)
          }
          loading={types.isPending || rules.isPending}
          error={types.error ?? rules.error}
          retry={() => {
            void types.refetch()
            void rules.refetch()
          }}
          empty={!rules.data?.length}
        >
          {access.can("locations.parent_rules.manage") && (
            <div className="px-4 empty:hidden">
              <BulkSelectAll>Select parent rules</BulkSelectAll>
            </div>
          )}
          <div className="divide-y overflow-hidden rounded-lg border border-border bg-card">
            {rules.data?.map((rule) => (
              <div
                key={`${rule.parent_type_id}:${rule.child_type_id}`}
                className="flex flex-wrap items-center gap-3 p-4 text-sm sm:p-5"
              >
                <BulkSelectRow
                  id={`${rule.parent_type_id}:${rule.child_type_id}`}
                  name={`${labels.get(rule.parent_type_id)} to ${labels.get(rule.child_type_id)}`}
                />
                <span className="min-w-0 flex-1 font-medium break-words">
                  {labels.get(rule.parent_type_id) ?? "Unavailable type"}
                </span>
                <ArrowRight
                  aria-hidden
                  className="size-4 shrink-0 text-muted-foreground"
                />
                <span className="min-w-0 flex-1 font-medium break-words">
                  {labels.get(rule.child_type_id) ?? "Unavailable type"}
                </span>
                {access.can("locations.parent_rules.manage") && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setRemoving(rule)
                      setError("")
                    }}
                  >
                    Remove
                  </Button>
                )}
              </div>
            ))}
          </div>
        </QueryState>
        {removing && (
          <Confirmation
            title="Remove parent rule?"
            description="Removing this rule changes allowed relationships for future locations. The backend will reject removal if existing location data depends on it."
            confirmLabel="Remove Rule"
            pending={mutation.isPending}
            error={error}
            onCancel={() => setRemoving(null)}
            onConfirm={() => void remove()}
          />
        )}
      </section>
    </CatalogBulkProvider>
  )
}
