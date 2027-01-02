"use client"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  Choice,
  QueryState,
} from "@/features/locations/components/management-controls"
import {
  useLocationChildren,
  useLocationHierarchy,
  useLocationPath,
  useRootLocations,
} from "@/features/locations/hooks/use-public-locations"
import { nextCascadePath } from "@/features/locations/lib/location-utils"
import type { LocationSummary, LocationType } from "@/features/locations/types"

export type LocationCascadeSelectProps = {
  value: string | null
  onValueChange: (id: string | null, path: LocationSummary[]) => void
  disabled?: boolean
  required?: boolean
  maxDepth?: number
  allowedTypeCodes?: string[]
  layout?: "stack" | "grid"
  showPath?: boolean
  className?: string
  clearMode?: "button" | "option"
}
function CascadeLevel({
  parent,
  path,
  index,
  types,
  disabled,
  required,
  allowedTypeCodes,
  clearMode,
  onChange,
}: {
  parent: LocationSummary | null
  path: LocationSummary[]
  index: number
  types: LocationType[]
  disabled?: boolean
  required?: boolean
  allowedTypeCodes?: string[]
  clearMode: "button" | "option"
  onChange: (path: LocationSummary[]) => void
}) {
  const [page, setPage] = useState(1)
  const roots = useRootLocations({ page, page_size: 50 }, !parent && !disabled)
  const children = useLocationChildren(
    parent?.id ?? "",
    { page, page_size: 50 },
    Boolean(parent) && !disabled
  )
  const query = parent ? children : roots
  const current = path[index]
  // Intermediate types remain navigable. allowedTypeCodes only constrains the final value.
  const rows = query.data?.data ?? []
  const selectedRows =
    current && !rows.some((row) => row.id === current.id)
      ? [current, ...rows]
      : rows
  const typeNames = [
    ...new Set(
      rows
        .map(
          (row) => types.find((type) => type.id === row.location_type_id)?.name
        )
        .filter(Boolean)
    ),
  ]
  // Parallel types such as Gewog and Thromde read as "Gewog or Thromde".
  const label =
    typeNames.length === 1
      ? typeNames[0]!
      : typeNames.length === 2
        ? typeNames.join(" or ")
        : parent
          ? `Location within ${parent.name}`
          : "Administrative Area"
  const optionLabel = (row: LocationSummary) => {
    const typeName = types.find(
      (type) => type.id === row.location_type_id
    )?.name
    if (typeNames.length < 2) return row.name
    if (!typeName) return `${row.name} · Location`
    return row.name.toLowerCase().includes(typeName.toLowerCase())
      ? row.name
      : `${row.name} · ${typeName}`
  }
  if (!query.isPending && !query.isError && !rows.length && !current) {
    if (parent && page === 1) return null
    return (
      <div className="space-y-2 text-xs text-muted-foreground">
        {!parent && <p>No active locations are available.</p>}
        {page > 1 && (
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setPage(1)}
          >
            Return to first page
          </Button>
        )}
      </div>
    )
  }
  return (
    <div className="min-w-0 space-y-2">
      <Choice
        label={label}
        required={required}
        value={current?.id ?? ""}
        disabled={disabled || query.isPending || query.isError}
        placeholder={
          query.isPending && !disabled
            ? "Loading locations…"
            : "Select a location"
        }
        onChange={(id) => {
          if (id === "__clear_location__") {
            onChange(path.slice(0, index))
            return
          }
          const ids = nextCascadePath(
            path.map((row) => row.id),
            index,
            id
          )
          onChange(
            ids.map(
              (nextId) =>
                selectedRows.find((row) => row.id === nextId) ??
                path.find((row) => row.id === nextId)!
            )
          )
        }}
        options={[
          ...(clearMode === "option" && current
            ? [{ value: "__clear_location__", label: "Clear selection" }]
            : []),
          ...selectedRows.map((row) => ({
            value: row.id,
            label: optionLabel(row),
          })),
        ]}
      />
      {current && clearMode === "button" && (
        <Button
          type="button"
          size="sm"
          variant="outline"
          disabled={disabled}
          onClick={() => onChange(path.slice(0, index))}
        >
          Clear {label}
        </Button>
      )}
      <QueryState error={query.error} retry={() => void query.refetch()} />
      {(query.data?.meta.total_pages ?? 0) > 1 && (
        <DataTablePagination
          page={page}
          pageSize={50}
          totalItems={query.data?.meta.total_items ?? 0}
          onPageChange={setPage}
        />
      )}
      {current &&
        allowedTypeCodes &&
        !allowedTypeCodes.includes(
          types.find((type) => type.id === current.location_type_id)?.code ?? ""
        ) && (
          <p className="text-xs text-muted-foreground">
            Continue to a supported location type.
          </p>
        )}
    </div>
  )
}
export function LocationCascadeSelect({
  value,
  onValueChange,
  disabled,
  required,
  maxDepth = 12,
  allowedTypeCodes,
  layout = "stack",
  showPath = true,
  className,
  clearMode = "option",
}: LocationCascadeSelectProps) {
  const hierarchy = useLocationHierarchy(),
    existingPath = useLocationPath(value ?? "")
  // Optimistic navigation is local to this selector, never a global store.
  const [navigation, setNavigation] = useState<{
    value: string | null
    path: LocationSummary[]
  } | null>(null)
  const navigated = navigation?.value === value
  const path = navigated
    ? navigation.path
    : (existingPath.data?.locations ?? [])
  const types = hierarchy.data?.types ?? []
  function change(next: LocationSummary[]) {
    const last = next.at(-1)
    const accepted =
      !last ||
      !allowedTypeCodes ||
      allowedTypeCodes.includes(
        types.find((type) => type.id === last.location_type_id)?.code ?? ""
      )
    const id = accepted ? (last?.id ?? null) : null
    setNavigation({ value: id, path: next })
    onValueChange(id, next)
  }
  return (
    <div
      className={`min-w-0 ${layout === "grid" ? "grid grid-cols-1 gap-4 sm:grid-cols-2" : "space-y-4"} ${className ?? ""}`}
    >
      <QueryState
        loading={
          hierarchy.isPending ||
          (Boolean(value) && existingPath.isPending && !navigated)
        }
        error={hierarchy.error ?? existingPath.error}
        retry={() => {
          void hierarchy.refetch()
          void existingPath.refetch()
        }}
      >
        {Array.from(
          {
            length: Math.min(
              path.length + 1,
              Math.max(1, Math.min(maxDepth, 64))
            ),
          },
          (_, index) => (
            <CascadeLevel
              key={index ? path[index - 1]?.id : "root"}
              parent={index ? path[index - 1] : null}
              path={path}
              index={index}
              types={types}
              disabled={disabled}
              required={
                required &&
                (index === 0 ||
                  Boolean(
                    types.find(
                      (type) => type.id === path[index]?.location_type_id
                    )?.is_required
                  ))
              }
              allowedTypeCodes={allowedTypeCodes}
              clearMode={clearMode}
              onChange={change}
            />
          )
        )}
        {showPath && path.length > 0 && (
          <p
            className={`text-xs break-words text-muted-foreground ${layout === "grid" ? "col-span-full" : ""}`}
          >
            {path.map((row) => row.name).join(" / ")}
          </p>
        )}
      </QueryState>
    </div>
  )
}
