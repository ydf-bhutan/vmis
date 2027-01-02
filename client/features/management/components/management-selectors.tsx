"use client"
import { useState } from "react"
import { useInfiniteQuery, useQuery } from "@tanstack/react-query"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"
import { useManagementQuery } from "../hooks/use-management-mutation"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { useRegistrationDirectory } from "@/features/registration/hooks/use-registration-directory"
import { useOrganizationTypes } from "@/features/organization-types/hooks/use-organization-types"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { LocationSearchSelect } from "@/features/locations/components/selectors/location-search-select"
import {
  useLocationHierarchy,
  useLocationPath,
} from "@/features/locations/hooks/use-public-locations"
import type { LocationSummary } from "@/features/locations/types"
import { useOrganization } from "@/features/organizations/hooks/use-organizations"
import {
  getManagedOrganizationOptions,
  getPublicOrganization,
} from "@/features/organizations/api/organizations-api"
import {
  getPeopleOptions,
  type PeoplePurpose,
} from "@/features/users/api/users-api"
import { Choice, SearchField, QueryState } from "./workflow-ui"
import { RemoteSearchChoice } from "./remote-search-choice"

function retryChoice(count: number, error: Error) {
  return (
    count < 2 &&
    !(error instanceof ApiError && [401, 403, 404, 409].includes(error.status))
  )
}

export function OrganizationTypeChoice({
  value,
  onChange,
  all = false,
  disabled,
  required,
  error,
  validate,
}: {
  value: string
  onChange: (id: string) => void
  all?: boolean
  disabled?: boolean
  required?: boolean
  error?: string
  validate?: (value: string) => string | undefined
}) {
  const directory = useRegistrationDirectory()
  return (
    <div className="max-w-full min-w-0">
      <Choice
        label="Type"
        name="organization_type_id"
        required={required}
        error={error}
        validate={validate}
        value={value || "all"}
        onChange={(id) => onChange(id === "all" ? "" : id)}
        disabled={disabled || directory.isPending || directory.isError}
        options={[
          ...(all ? [{ value: "all", label: "All types" }] : []),
          ...(directory.data?.organizationTypes ?? []).map((row) => ({
            value: row.id,
            label: row.name,
          })),
        ]}
      />
      <QueryState
        error={directory.error}
        retry={() => void directory.refetch()}
      />
    </div>
  )
}
export function TypeName({ id }: { id: string }) {
  const directory = useRegistrationDirectory()
  return (
    <>
      {directory.data?.organizationTypes.find((row) => row.id === id)?.name ??
        "Type unavailable"}
    </>
  )
}
// Existing organization-type admin API is used only where its permission is granted.
export function AdminTypeChoice({
  value,
  onChange,
  disabled,
  required,
  error,
  validate,
}: {
  value: string
  onChange: (id: string) => void
  disabled?: boolean
  required?: boolean
  error?: string
  validate?: (value: string) => string | undefined
}) {
  const types = useOrganizationTypes()
  return (
    <Choice
      label="Organization / Institution type"
      name="organization_type_id"
      required={required}
      error={error}
      validate={validate}
      value={value}
      onChange={onChange}
      disabled={disabled || types === null}
      options={(types ?? []).map((row) => ({ value: row.id, label: row.name }))}
    />
  )
}
export function LocationFilter({
  value,
  onChange,
  disabled,
  dzongkhag = false,
}: {
  value: LocationSummary | null
  onChange: (location: LocationSummary | null) => void
  disabled?: boolean
  dzongkhag?: boolean
}) {
  const hierarchy = useLocationHierarchy()
  const types = hierarchy.data?.types ?? []
  const allowed = dzongkhag
    ? types.filter((row) => row.code === "DZONGKHAG").map((row) => row.id)
    : undefined
  return (
    <div className="grid min-w-0 gap-4 sm:grid-cols-2 lg:col-span-2">
      <LocationSearchSelect
        value={value}
        onValueChange={onChange}
        types={types}
        allowedTypeIds={allowed}
        disabled={disabled || hierarchy.isPending || hierarchy.isError}
        label={dzongkhag ? "Dzongkhag" : "Location"}
      />
      <QueryState
        error={hierarchy.error}
        retry={() => void hierarchy.refetch()}
      />
    </div>
  )
}
export function LocationName({ id }: { id: string | null }) {
  const query = useLocationPath(id ?? "")
  if (!id) return <span>—</span>
  return (
    <QueryState
      loading={query.isPending}
      error={query.error}
      retry={() => void query.refetch()}
    >
      {query.data && (
        <span>{query.data.locations.map((row) => row.name).join(" / ")}</span>
      )}
    </QueryState>
  )
}
export function OrganizationName({ id }: { id: string | null }) {
  const access = usePermissions(),
    allowed = access.can("organizations.read")
  const query = useOrganization(allowed ? (id ?? "") : "")
  const publicQuery = useQuery({
    queryKey: ["management", "public-organization", id],
    queryFn: ({ signal }) => getPublicOrganization(id!, signal),
    enabled: Boolean(id) && !allowed,
  })
  if (!id) return <span>Independent volunteer</span>
  const selected = allowed ? query : publicQuery
  return (
    <QueryState
      loading={selected.isPending}
      error={selected.error}
      retry={() => void selected.refetch()}
    >
      {selected.data?.name}
    </QueryState>
  )
}
export function OrganizationChoice({
  value,
  onChange,
  disabled,
  hideSinglePage = false,
  searchInDropdown = false,
}: {
  value: { id: string; name: string } | null
  onChange: (row: { id: string; name: string } | null) => void
  disabled?: boolean
  hideSinglePage?: boolean
  searchInDropdown?: boolean
}) {
  const [search, setSearch] = useState(""),
    [page, setPage] = useState(1)
  const owner = useCurrentUser().data?.id
  const term = useDebouncedValue(search.trim())
  const query = useManagementQuery({
    queryKey: ["management", "organizations", "choice-page", term, page],
    queryFn: ({ signal }) => getManagedOrganizationOptions(term, page, signal),
    enabled: !searchInDropdown,
  })
  const infinite = useInfiniteQuery({
    queryKey: ["management", "organizations", owner, "choice", term],
    queryFn: ({ pageParam, signal }) =>
      getManagedOrganizationOptions(term, pageParam, signal),
    initialPageParam: 1,
    getNextPageParam: (last) =>
      last.meta.has_next ? last.meta.page + 1 : undefined,
    enabled: Boolean(owner && searchInDropdown),
    retry: retryChoice,
  })
  const rows = query.data?.data ?? [],
    options =
      value && !rows.some((row) => row.id === value.id)
        ? [value, ...rows]
        : rows
  if (searchInDropdown) {
    const seen = new Set<string>()
    const results = (infinite.data?.pages ?? [])
      .flatMap((result) => result.data)
      .filter((row) => {
        if (seen.has(row.id)) return false
        seen.add(row.id)
        return true
      })
    return (
      <RemoteSearchChoice
        label="Organization / Institution"
        showOrganizationLogos
        placeholder="Select an Organization / Institution"
        searchLabel="Search Organizations / Institutions"
        value={value}
        onChange={onChange}
        options={results.map((row) => ({
          id: row.id,
          name: row.name,
          logoFileId: row.logo_file_id,
        }))}
        search={search}
        onSearchChange={setSearch}
        loading={
          search.trim() !== term || (!infinite.data && infinite.isPending)
        }
        error={!infinite.data ? infinite.error : null}
        onRetry={() => void infinite.refetch()}
        hasNextPage={Boolean(infinite.hasNextPage)}
        loadingMore={infinite.isFetchingNextPage}
        fetching={infinite.isFetching}
        nextPageError={infinite.isFetchNextPageError}
        onLoadMore={() => infinite.fetchNextPage({ cancelRefetch: false })}
        disabled={disabled}
      />
    )
  }
  return (
    <div className="space-y-3">
      <SearchField
        label="Search organizations / institutions"
        value={search}
        onChange={(next) => {
          setSearch(next)
          setPage(1)
        }}
        disabled={disabled}
      />
      <Choice
        label="Organization / Institution"
        value={value?.id ?? "all"}
        onChange={(id) =>
          onChange(options.find((row) => row.id === id) ?? null)
        }
        disabled={disabled || query.isPending || query.isError}
        options={[
          { value: "all", label: "No organization / institution selected" },
          ...options.map((row) => ({ value: row.id, label: row.name })),
        ]}
      />
      <QueryState error={query.error} retry={() => void query.refetch()} />
      {query.data &&
        (!hideSinglePage || query.data.meta.total_items > 20 || page > 1) && (
          <DataTablePagination
            page={page}
            pageSize={20}
            totalItems={query.data.meta.total_items}
            onPageChange={setPage}
          />
        )}
    </div>
  )
}
export function UserChoice({
  purpose,
  value,
  onChange,
  disabled,
  label = "Existing user",
  searchLabel = "Search existing users",
  emptyLabel = "Select a user",
  hideSinglePage = false,
  searchInDropdown = false,
}: {
  purpose: PeoplePurpose
  value: { id: string; name: string } | null
  onChange: (user: { id: string; name: string } | null) => void
  disabled?: boolean
  label?: string
  searchLabel?: string
  emptyLabel?: string
  hideSinglePage?: boolean
  searchInDropdown?: boolean
}) {
  const [search, setSearch] = useState(""),
    [page, setPage] = useState(1)
  const owner = useCurrentUser().data?.id
  const term = useDebouncedValue(search.trim())
  const query = useManagementQuery({
    queryKey: ["management", "people", purpose, term, page],
    queryFn: ({ signal }) => getPeopleOptions(purpose, term, page, signal),
    enabled: !searchInDropdown,
  })
  const infinite = useInfiniteQuery({
    queryKey: ["management", "people", purpose, owner, "choice", term],
    queryFn: ({ pageParam, signal }) =>
      getPeopleOptions(purpose, term, pageParam, signal),
    initialPageParam: 1,
    getNextPageParam: (last) =>
      last.meta.has_next ? last.meta.page + 1 : undefined,
    enabled: Boolean(owner && searchInDropdown),
    retry: retryChoice,
  })
  const rows = query.data?.data ?? []
  const options =
    value && !rows.some((row) => row.id === value.id) ? [value, ...rows] : rows
  if (searchInDropdown) {
    const seen = new Set<string>()
    const results = (infinite.data?.pages ?? [])
      .flatMap((result) => result.data)
      .filter((row) => {
        if (seen.has(row.id)) return false
        seen.add(row.id)
        return true
      })
      .map((row) => ({
        id: row.id,
        name: row.name,
        avatarFileId: row.avatar_file_id,
      }))
    return (
      <RemoteSearchChoice
        label={label}
        showUserAvatars
        placeholder={emptyLabel}
        searchLabel={searchLabel}
        value={value}
        onChange={onChange}
        options={results}
        search={search}
        onSearchChange={setSearch}
        loading={
          search.trim() !== term || (!infinite.data && infinite.isPending)
        }
        error={!infinite.data ? infinite.error : null}
        onRetry={() => void infinite.refetch()}
        hasNextPage={Boolean(infinite.hasNextPage)}
        loadingMore={infinite.isFetchingNextPage}
        fetching={infinite.isFetching}
        nextPageError={infinite.isFetchNextPageError}
        onLoadMore={() => infinite.fetchNextPage({ cancelRefetch: false })}
        disabled={disabled}
      />
    )
  }
  return (
    <div className="space-y-3">
      <SearchField
        label={searchLabel}
        value={search}
        onChange={(next) => {
          setSearch(next)
          setPage(1)
        }}
        disabled={disabled}
      />
      <Choice
        label={label}
        value={value?.id ?? "none"}
        onChange={(id) =>
          onChange(options.find((row) => row.id === id) ?? null)
        }
        disabled={disabled || query.isPending || query.isError}
        options={[
          { value: "none", label: emptyLabel },
          ...options.map((row) => ({ value: row.id, label: row.name })),
        ]}
      />
      <QueryState error={query.error} retry={() => void query.refetch()} />
      {query.data &&
        (!hideSinglePage || query.data.meta.total_items > 20 || page > 1) && (
          <DataTablePagination
            page={page}
            pageSize={20}
            totalItems={query.data.meta.total_items}
            onPageChange={setPage}
          />
        )}
    </div>
  )
}
