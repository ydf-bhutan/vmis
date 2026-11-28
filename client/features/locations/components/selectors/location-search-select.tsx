"use client"
import { useEffect, useState } from "react"
import { useQueries } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Label } from "@/components/ui/label"
import { useLocationSearch } from "@/features/locations/hooks/use-public-locations"
import { useAdminLocations } from "@/features/locations/hooks/use-admin-locations"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  Choice,
  QueryState,
  SearchField,
} from "@/features/locations/components/management-controls"
import type { LocationSummary, LocationType } from "@/features/locations/types"
import { getLocationPath } from "@/features/locations/api/locations-api"
import { locationKeys } from "@/features/locations/api/query-keys"

export type LocationSearchSelectProps = {
  countryId: string
  value: LocationSummary | null
  onValueChange: (location: LocationSummary | null) => void
  types?: LocationType[]
  allowedTypeIds?: string[]
  excludedIds?: string[]
  disabled?: boolean
  label?: string
  admin?: boolean
  includeInactive?: boolean
  allowNone?: boolean
}
export function LocationSearchSelect(props: LocationSearchSelectProps) {
  const {
    countryId,
    value,
    onValueChange,
    types = [],
    allowedTypeIds,
    excludedIds = [],
    disabled,
    label = "Location",
    admin = false,
    includeInactive = false,
    allowNone = true,
  } = props
  const [search, setSearch] = useState(""),
    [type, setType] = useState(""),
    [page, setPage] = useState(1)
  const term = useDebouncedValue(search.trim())
  const permitted = types.filter(
    (item) => !allowedTypeIds || allowedTypeIds.includes(item.id)
  )
  const selectedType =
    permitted.find((item) => item.id === type) ??
    (allowedTypeIds || permitted.length === 1 ? permitted[0] : undefined)
  const adminQuery = useAdminLocations(
    {
      country_id: countryId,
      location_type_id: selectedType?.id,
      search: term,
      page,
      page_size: 20,
      include_inactive: includeInactive,
    },
    admin && !disabled && (!allowedTypeIds || allowedTypeIds.length > 0)
  )
  const publicQuery = useLocationSearch(
    {
      country_id: countryId,
      location_type_code: selectedType?.code,
      q: term,
      limit: 20,
    },
    !admin && !disabled && (!allowedTypeIds || allowedTypeIds.length > 0)
  )
  const query = admin ? adminQuery : publicQuery
  const matches =
    (admin ? adminQuery.data?.data : publicQuery.data)?.filter(
      (item) =>
        (!allowedTypeIds || allowedTypeIds.includes(item.location_type_id)) &&
        !excludedIds.includes(item.id)
    ) ?? []
  const selectedOptions =
    value && !matches.some((item) => item.id === value.id)
      ? [value, ...matches]
      : matches
  // Only ambiguous, bounded search results need additional ancestry requests.
  const ambiguous = selectedOptions.filter(
    (item) =>
      item.is_active &&
      selectedOptions.some(
        (other) =>
          other.id !== item.id &&
          other.name === item.name &&
          other.location_type_id === item.location_type_id
      )
  )
  const paths = useQueries({
    queries: ambiguous.map((item) => ({
      queryKey: [...locationKeys.paths, item.id],
      queryFn: ({ signal }: { signal: AbortSignal }) =>
        getLocationPath(item.id, signal),
      enabled: !disabled,
    })),
  })
  useEffect(() => {
    if (value && value.country_id !== countryId) onValueChange(null)
  }, [countryId, value, onValueChange])
  return (
    <div className="min-w-0 space-y-3">
      <Label>{label}</Label>
      {permitted.length > 1 && (
        <Choice
          label={`${label} Type`}
          value={selectedType?.id ?? "all"}
          onChange={(id) => {
            setType(id)
            setSearch("")
            setPage(1)
          }}
          disabled={disabled}
          options={[
            ...(!allowedTypeIds ? [{ value: "all", label: "All types" }] : []),
            ...permitted.map((item) => ({ value: item.id, label: item.name })),
          ]}
        />
      )}
      <SearchField
        label={`Search ${label.toLowerCase()}`}
        value={search}
        disabled={disabled}
        onChange={(next) => {
          setSearch(next)
          setPage(1)
        }}
      />
      {!admin && !term && (
        <p className="text-xs text-muted-foreground">
          Type a name to search active locations.
        </p>
      )}
      <Choice
        label={`Select ${label.toLowerCase()}`}
        value={value?.id ?? ""}
        onChange={(id) =>
          onValueChange(
            id === "__clear_location__"
              ? null
              : (selectedOptions.find((item) => item.id === id) ?? null)
          )
        }
        disabled={
          disabled ||
          ((query.isPending || query.isError || (!admin && !term)) &&
            !(allowNone && value))
        }
        placeholder={
          !disabled && query.isPending && (admin || term)
            ? "Loading locations…"
            : "Select a location"
        }
        options={[
          ...(allowNone && value
            ? [{ value: "__clear_location__", label: "Clear selection" }]
            : []),
          ...selectedOptions.map((item) => {
            const path =
              paths[ambiguous.findIndex((row) => row.id === item.id)]?.data
            const context = path?.locations
              .slice(0, -1)
              .map((row) => row.name)
              .join(" / ")
            return {
              value: item.id,
              label: [
                item.name,
                types.find((type) => type.id === item.location_type_id)?.name ??
                  "Location",
                context ||
                  (ambiguous.some((row) => row.id === item.id)
                    ? item.id.slice(0, 8)
                    : ""),
              ]
                .filter(Boolean)
                .join(" · "),
            }
          }),
        ]}
      />
      {admin && (adminQuery.data?.meta.total_pages ?? 0) > 1 && (
        <DataTablePagination
          page={page}
          pageSize={20}
          totalItems={adminQuery.data?.meta.total_items ?? 0}
          onPageChange={setPage}
        />
      )}
      <QueryState
        error={query.error}
        retry={() => void query.refetch()}
        empty={
          (admin || Boolean(term)) &&
          !query.isPending &&
          !query.isError &&
          !matches.length
        }
        emptyMessage="No matching locations found."
        emptyAction={
          admin && page > 1 ? (
            <Button type="button" variant="outline" onClick={() => setPage(1)}>
              Return to first page
            </Button>
          ) : undefined
        }
      />
      {value && <SelectionPath id={value.id} active={value.is_active} />}
    </div>
  )
}

import { useLocationPath } from "@/features/locations/hooks/use-public-locations"
export function SelectionPath({
  id,
  active = true,
}: {
  id: string
  active?: boolean
}) {
  const query = useLocationPath(active ? id : "")
  if (!active)
    return (
      <p className="text-xs text-muted-foreground">
        This is an inactive location.
      </p>
    )
  return (
    <div className="space-y-1">
      <QueryState error={query.error} retry={() => void query.refetch()} />
      {query.data && (
        <p className="text-xs break-words text-muted-foreground">
          {[
            query.data.country.name,
            ...query.data.locations.map((row) => row.name),
          ].join(" / ")}
        </p>
      )}
    </div>
  )
}
