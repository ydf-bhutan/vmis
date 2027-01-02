"use client"

import { useState } from "react"
import { useQueries } from "@tanstack/react-query"
import { getLocationPath } from "@/features/locations/api/locations-api"
import { locationKeys } from "@/features/locations/api/query-keys"
import { SelectionPath } from "@/features/locations/components/selectors/location-search-select"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  useLocationHierarchy,
  useLocationSearch,
  useRootLocations,
} from "@/features/locations/hooks/use-public-locations"
import type { LocationSummary } from "@/features/locations/types"
import { RemoteSearchChoice } from "./remote-search-choice"

const sameName = (a: string, b: string) =>
  a.toLocaleLowerCase() === b.toLocaleLowerCase()

/**
 * One field for an area. It opens with every Dzongkhag; typing also finds the
 * smaller areas, unless only a Dzongkhag will do.
 */
export function LocationChoice({
  value,
  onChange,
  label,
  placeholder,
  dzongkhag = false,
  disabled,
}: {
  value: LocationSummary | null
  onChange: (value: LocationSummary | null) => void
  label?: string
  placeholder?: string
  dzongkhag?: boolean
  disabled?: boolean
}) {
  const [search, setSearch] = useState("")
  const typed = search.trim()
  const term = useDebouncedValue(typed)
  const searching = Boolean(typed) && !dzongkhag
  const dzongkhags = useRootLocations({ page_size: 100 })
  const found = useLocationSearch({ q: term, limit: 20 }, searching)
  const hierarchy = useLocationHierarchy()
  const query = searching ? found : dzongkhags
  const rows = searching
    ? (found.data ?? [])
    : (dzongkhags.data?.data ?? [])
        .filter((item) =>
          item.name.toLocaleLowerCase().includes(typed.toLocaleLowerCase())
        )
        .sort((a, b) => a.name.localeCompare(b.name))
  // Places that share a name show where they are.
  const ambiguous = rows.filter((item) =>
    rows.some(
      (other) => other.id !== item.id && sameName(other.name, item.name)
    )
  )
  const paths = useQueries({
    queries: ambiguous.map((item) => ({
      queryKey: [...locationKeys.paths, item.id],
      queryFn: ({ signal }: { signal: AbortSignal }) =>
        getLocationPath(item.id, signal),
    })),
  })
  function describe(item: LocationSummary) {
    if (!searching) return undefined
    const type = hierarchy.data?.types.find(
      (row) => row.id === item.location_type_id
    )?.name
    const path = paths[ambiguous.indexOf(item)]?.data?.locations
    const parents = path?.slice(0, -1).map((row) => row.name)
    return [type, parents?.join(" / ")].filter(Boolean).join(" · ")
  }
  return (
    <div className="min-w-0 space-y-2">
      <RemoteSearchChoice
        label={label ?? (dzongkhag ? "Dzongkhag" : "Location")}
        placeholder={
          placeholder ?? (dzongkhag ? "All Dzongkhags" : "All locations")
        }
        searchLabel={dzongkhag ? "Search Dzongkhags" : "Search locations"}
        value={value && { id: value.id, name: value.name }}
        onChange={(next) =>
          onChange(rows.find((item) => item.id === next?.id) ?? null)
        }
        options={rows.map((item) => ({
          id: item.id,
          name: item.name,
          description: describe(item),
        }))}
        search={search}
        onSearchChange={setSearch}
        loading={query.isPending || (searching && typed !== term)}
        error={query.error}
        onRetry={() => void query.refetch()}
        hasNextPage={false}
        loadingMore={false}
        fetching={query.isFetching}
        nextPageError={false}
        onLoadMore={async () => undefined}
        emptyMessage={
          dzongkhag ? "No matching Dzongkhag." : "No matching locations."
        }
        resultsHint={
          dzongkhag
            ? undefined
            : !searching
              ? "Type to find a Gewog, Chiwog, Thromde or Demkhong."
              : rows.length === 20
                ? "Type more of the name to see other locations."
                : undefined
        }
        disabled={disabled}
      />
      {value?.parent_id && (
        <SelectionPath id={value.id} active={value.is_active} />
      )}
    </div>
  )
}
