"use client"

import { useState } from "react"
import { useQueries } from "@tanstack/react-query"
import { RemoteSearchChoice } from "@/features/management/components/remote-search-choice"
import {
  useCountryLocationTypes,
  useLocationSearch,
} from "@/features/locations/hooks/use-public-locations"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { getLocationPath } from "@/features/locations/api/locations-api"
import { locationKeys } from "@/features/locations/api/query-keys"
import { SelectionPath } from "@/features/locations/components/selectors/location-search-select"
import type { LocationSummary } from "@/features/locations/types"

export function VolunteerLocationChoice({
  countryId,
  value,
  onChange,
}: {
  countryId: string
  value: LocationSummary | null
  onChange: (value: LocationSummary | null) => void
}) {
  const [search, setSearch] = useState("")
  const term = useDebouncedValue(search.trim())
  const locations = useLocationSearch(
    { country_id: countryId, q: term, limit: 20 },
    Boolean(countryId)
  )
  const types = useCountryLocationTypes(countryId)
  const rows = locations.data ?? []
  const ambiguous = rows.filter((item) =>
    rows.some(
      (other) =>
        other.id !== item.id &&
        other.name.toLocaleLowerCase() === item.name.toLocaleLowerCase()
    )
  )
  const paths = useQueries({
    queries: ambiguous.map((item) => ({
      queryKey: [...locationKeys.paths, item.id],
      queryFn: ({ signal }: { signal: AbortSignal }) =>
        getLocationPath(item.id, signal),
    })),
  })
  return (
    <div className="min-w-0 space-y-2">
      <RemoteSearchChoice
        label="Current location"
        placeholder={
          countryId ? "Search for a location" : "Select a country first"
        }
        searchLabel="Search locations"
        value={value ? { id: value.id, name: value.name } : null}
        onChange={(next) =>
          onChange(
            next ? (rows.find((item) => item.id === next.id) ?? null) : null
          )
        }
        options={rows.map((item) => {
          const index = ambiguous.findIndex((row) => row.id === item.id)
          const ancestors =
            index >= 0
              ? paths[index]?.data?.locations
                  .slice(0, -1)
                  .map((row) => row.name)
                  .join(" / ")
              : ""
          return {
            id: item.id,
            name: item.name,
            description: [
              types.data?.find((type) => type.id === item.location_type_id)
                ?.name,
              index >= 0 ? ancestors || item.id.slice(0, 8) : "",
            ]
              .filter(Boolean)
              .join(" · "),
          }
        })}
        search={search}
        onSearchChange={setSearch}
        loading={
          Boolean(search.trim()) &&
          (search.trim() !== term || locations.isPending)
        }
        error={term ? locations.error : null}
        onRetry={() => void locations.refetch()}
        hasNextPage={false}
        loadingMore={false}
        fetching={locations.isFetching}
        nextPageError={false}
        onLoadMore={async () => undefined}
        disabled={!countryId}
        emptyMessage={
          term ? "No matching locations." : "Type a location name to search."
        }
        resultsHint={
          rows.length === 20
            ? "Refine your search to see other locations."
            : undefined
        }
      />
      {value && <SelectionPath id={value.id} active={value.is_active} />}
    </div>
  )
}
