"use client"
import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useManagementQuery } from "../hooks/use-management-mutation"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { useRegistrationDirectory } from "@/features/registration/hooks/use-registration-directory"
import { useOrganizationTypes } from "@/features/organization-types/hooks/use-organization-types"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { CountrySelect } from "@/features/locations/components/selectors/country-select"
import { LocationSearchSelect } from "@/features/locations/components/selectors/location-search-select"
import {
  useCountryLocationTypes,
  useLocationPath,
} from "@/features/locations/hooks/use-public-locations"
import type { LocationSummary } from "@/features/locations/types"
import {
  useOrganizations,
  useOrganization,
} from "@/features/organizations/hooks/use-organizations"
import { getPublicOrganization } from "@/features/organizations/api/organizations-api"
import { findAssignableUsers } from "../api/management-api"
import { Choice, SearchField, QueryState } from "./workflow-ui"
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
        label="Organization / Institution type"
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
  countryId,
  onCountryChange,
  structuredOnly = true,
}: {
  value: LocationSummary | null
  onChange: (location: LocationSummary | null) => void
  disabled?: boolean
  dzongkhag?: boolean
  countryId?: string
  onCountryChange?: (id: string) => void
  structuredOnly?: boolean
}) {
  const [selectedCountry, setCountry] = useState("")
  const country = countryId ?? (selectedCountry || value?.country_id || "")
  const types = useCountryLocationTypes(country)
  const allowed = dzongkhag
    ? (types.data ?? [])
        .filter((row) => row.code === "DZONGKHAG")
        .map((row) => row.id)
    : undefined
  return (
    <div className="grid min-w-0 gap-4 sm:grid-cols-2 lg:col-span-2">
      <CountrySelect
        label={dzongkhag ? "Country (select Bhutan)" : "Country"}
        value={country}
        onValueChange={(id) => {
          setCountry(id)
          onCountryChange?.(id)
          onChange(null)
        }}
        disabled={disabled}
        structuredOnly={structuredOnly}
      />
      <LocationSearchSelect
        countryId={country}
        value={value}
        onValueChange={onChange}
        types={types.data}
        allowedTypeIds={allowed}
        disabled={disabled || !country || types.isPending || types.isError}
        label={dzongkhag ? "Dzongkhag" : "Location"}
      />
      <QueryState error={types.error} retry={() => void types.refetch()} />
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
        <span>
          {[
            query.data.country.name,
            ...query.data.locations.map((row) => row.name),
          ].join(" / ")}
        </span>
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
}: {
  value: { id: string; name: string } | null
  onChange: (row: { id: string; name: string } | null) => void
  disabled?: boolean
}) {
  const [search, setSearch] = useState(""),
    [page, setPage] = useState(1)
  const term = useDebouncedValue(search.trim()),
    query = useOrganizations({
      search: term,
      page,
      page_size: 20,
      status: "ACTIVE",
    })
  const rows = query.data?.data ?? [],
    options =
      value && !rows.some((row) => row.id === value.id)
        ? [value, ...rows]
        : rows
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
      {query.data && (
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
  value,
  onChange,
  disabled,
  label = "Existing user",
  searchLabel = "Search existing users",
  emptyLabel = "Select a user",
}: {
  value: { id: string; name: string } | null
  onChange: (user: { id: string; name: string } | null) => void
  disabled?: boolean
  label?: string
  searchLabel?: string
  emptyLabel?: string
}) {
  const [search, setSearch] = useState(""),
    [page, setPage] = useState(1)
  const term = useDebouncedValue(search.trim())
  const query = useManagementQuery({
    queryKey: ["management", "assignable-users", term, page],
    queryFn: ({ signal }) => findAssignableUsers(term, page, signal),
  })
  const rows = (query.data?.data ?? []).map((row) => ({
    id: row.id,
    name: row.full_name || row.email,
  }))
  const options =
    value && !rows.some((row) => row.id === value.id) ? [value, ...rows] : rows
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
      {query.data && (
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
