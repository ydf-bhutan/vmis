"use client"

import { useEffect, useId, useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Building2, ChevronLeft, ChevronRight, Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Combobox,
  ComboboxContent,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
  ComboboxTrigger,
} from "@/components/ui/combobox"
import {
  Field,
  FieldLabel,
  FieldDescription,
  FieldError,
} from "@/components/ui/field"
import { findOrganizations } from "@/features/registration/api/registration-api"
import { OrganizationLogo } from "@/features/organizations/components/organization-logo"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse } from "@/lib/api/types"
import type {
  DirectoryItem,
  Organization,
} from "@/features/registration/types/api"

export function OrganizationPicker({
  locationId,
  countryId,
  selected,
  selectedName,
  onSelect,
  onRequest,
  error,
  disabled = false,
  unfiltered = false,
  organizationTypes = [],
  label: fieldLabel = "Organization / Institution",
}: {
  locationId: string
  countryId: string
  selected: string
  selectedName?: string
  onSelect: (organization: Organization) => void
  onRequest: () => void
  error?: string
  disabled?: boolean
  unfiltered?: boolean
  organizationTypes?: DirectoryItem[]
  label?: string
}) {
  const id = useId()
  const searchRef = useRef<HTMLInputElement>(null)
  const listRef = useRef<HTMLDivElement>(null)
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState("")
  const [debounced, setDebounced] = useState("")
  const [page, setPage] = useState(1)
  const [selectedOrganization, setSelectedOrganization] =
    useState<Organization | null>(null)
  const selectedDetails = useQuery({
    queryKey: ["registration", "organization-detail", selected],
    queryFn: async ({ signal }) =>
      (
        await apiRequest<ApiResponse<Organization>>(
          `/api/v1/organizations/${encodeURIComponent(selected)}`,
          { signal }
        )
      ).data,
    enabled: Boolean(selected) && selectedOrganization?.id !== selected,
    retry: false,
    staleTime: 60_000,
  })
  const [localOnly, setLocalOnly] = useState(Boolean(locationId))
  const searchCountry = unfiltered ? "" : countryId
  const searchLocation = unfiltered || !localOnly ? "" : locationId
  const searchPending = search.trim() !== debounced
  const unavailable = disabled || (!unfiltered && !countryId)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(search.trim()), 250)
    return () => clearTimeout(timer)
  }, [search])
  const results = useQuery({
    queryKey: [
      "registration",
      "organizations",
      searchCountry,
      searchLocation,
      debounced,
      page,
    ],
    queryFn: ({ signal }) =>
      findOrganizations(searchLocation, debounced, page, signal, searchCountry),
    enabled: open && !unavailable && !searchPending,
    staleTime: 60_000,
  })
  const loading = searchPending || results.isPending || results.isFetching
  const ready = !loading && results.isSuccess
  const rows = ready ? results.data.data : []
  const meta = ready ? results.data.meta : null
  const lastPage = Math.max(1, meta?.total_pages ?? 1)
  // A deletion may remove the last page while the picker is open.
  if (ready && page > lastPage) setPage(lastPage)
  function changeSearch(value: string) {
    setSearch(value)
    if (value.trim() !== search.trim()) setPage(1)
    if (listRef.current) listRef.current.scrollTop = 0
  }
  function changePage(next: number) {
    setPage(next)
    if (listRef.current) listRef.current.scrollTop = 0
    searchRef.current?.focus()
  }
  const selectedLabel = selected
    ? selectedName || "Selected organization / institution"
    : `Search and select an ${fieldLabel.toLowerCase()}`
  const selectedRow =
    rows.find((row) => row.id === selected) ??
    (selectedOrganization?.id === selected
      ? selectedOrganization
      : selectedDetails.data)
  return (
    <Field data-invalid={Boolean(error)} className="min-w-0">
      <FieldLabel htmlFor={id}>
        {fieldLabel} <span aria-hidden="true">*</span>
      </FieldLabel>
      <Combobox<string>
        items={rows.map((row) => row.id)}
        filter={null}
        value={selected || null}
        open={open && !unavailable}
        disabled={unavailable}
        inputValue={search}
        autoHighlight
        itemToStringLabel={(value) =>
          rows.find((row) => row.id === value)?.name ??
          (value === selected ? (selectedName ?? "") : "")
        }
        onInputValueChange={(value, details) => {
          if (
            details.reason === "input-change" ||
            details.reason === "input-clear"
          )
            changeSearch(value)
        }}
        onOpenChange={(next) => {
          setOpen(next)
          if (next) {
            changeSearch("")
            setPage(1)
          }
        }}
        onValueChange={(value) => {
          const row = rows.find((item) => item.id === value)
          if (row) {
            setSelectedOrganization(row)
            onSelect(row)
          }
        }}
      >
        <ComboboxTrigger
          id={id}
          aria-label={fieldLabel}
          aria-required="true"
          aria-invalid={Boolean(error)}
          aria-describedby={`${id}-help${error ? ` ${id}-error` : ""}`}
          render={
            <Button
              type="button"
              variant="outline"
              className="w-full min-w-0 justify-between font-normal"
            />
          }
        >
          {selected && selectedRow ? (
            <OrganizationLogo
              fileId={selectedRow.logo_file_id}
              path={`/api/v1/organizations/${encodeURIComponent(selectedRow.id)}/logo-url`}
              className="size-6 shrink-0"
              decorative
            />
          ) : (
            <Building2
              aria-hidden="true"
              className="shrink-0 text-muted-foreground"
            />
          )}
          <span
            className={`min-w-0 flex-1 truncate text-left ${selected ? "" : "text-muted-foreground"}`}
            title={selected ? selectedLabel : undefined}
          >
            {selectedLabel}
          </span>
        </ComboboxTrigger>
        <ComboboxContent
          initialFocus={searchRef}
          className="flex max-h-[min(26rem,var(--available-height))] w-[var(--anchor-width)] max-w-[calc(100vw-2rem)] min-w-0 flex-col [&>[data-slot=input-group]]:m-2 [&>[data-slot=input-group]]:mb-1 [&>[data-slot=input-group]]:w-auto"
        >
          <ComboboxInput
            ref={searchRef}
            showTrigger={false}
            aria-label="Search organizations / institutions"
            placeholder="Search by organization / institution name or acronym…"
            maxLength={255}
            autoComplete="off"
          />
          {!unfiltered && locationId && (
            <div className="px-2 pt-2">
              <Button
                type="button"
                size="sm"
                variant="outline"
                aria-pressed={localOnly}
                disabled={loading && !results.isPending}
                onClick={() => {
                  setLocalOnly((current) => !current)
                  setPage(1)
                  searchRef.current?.focus()
                }}
              >
                {localOnly
                  ? "Search across the country"
                  : "Limit to selected Dzongkhag"}
              </Button>
            </div>
          )}
          {loading && (
            <div
              className="space-y-2 p-3"
              role="status"
              aria-label="Loading organizations / institutions"
            >
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-9 w-full" />
              <span className="sr-only">
                Loading Organizations / Institutions…
              </span>
            </div>
          )}
          {!loading && results.isError && (
            <div role="alert" className="space-y-2 p-3 text-sm">
              <p>Organizations / Institutions could not be loaded.</p>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => void results.refetch()}
              >
                Try again
              </Button>
            </div>
          )}
          {ready && !rows.length && (
            <div className="space-y-3 p-4">
              <p role="status" className="text-sm text-muted-foreground">
                {debounced
                  ? "No matching organizations / institutions. Try another name or request to add yours below."
                  : "No approved organizations / institutions found. You can request to add yours below."}
              </p>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => {
                  setOpen(false)
                  onRequest()
                }}
              >
                <Plus aria-hidden="true" />
                Request a new Organization / Institution
              </Button>
            </div>
          )}
          <ComboboxList
            ref={listRef}
            aria-label="Organization / Institution search results"
            aria-busy={loading}
            className="max-h-none min-h-0 flex-1 space-y-1 px-2 pt-1 pb-2"
            data-lenis-prevent
          >
            {(value: string) => {
              const row = rows.find((item) => item.id === value)!
              const type = organizationTypes.find(
                (item) => item.id === row.organization_type_id
              )?.name
              const detail = type ?? ""
              return (
                <ComboboxItem
                  key={value}
                  value={value}
                  className="items-center gap-3 px-3 py-2.5 pr-9"
                  aria-label={row.name}
                >
                  <OrganizationLogo
                    fileId={row.logo_file_id}
                    path={`/api/v1/organizations/${encodeURIComponent(row.id)}/logo-url`}
                    className="size-9 shrink-0"
                    decorative
                  />
                  <div className="min-w-0 flex-1">
                    <span className="line-clamp-2 font-medium [overflow-wrap:anywhere]">
                      {row.name}
                    </span>
                    {detail && (
                      <span className="mt-0.5 line-clamp-2 text-xs [overflow-wrap:anywhere] text-muted-foreground">
                        {detail}
                      </span>
                    )}
                  </div>
                </ComboboxItem>
              )
            }}
          </ComboboxList>
          {meta && (
            <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-t px-3 py-2.5">
              <p
                role="status"
                aria-live="polite"
                className="text-xs text-muted-foreground"
              >
                {meta.total_items
                  ? `${(page - 1) * meta.page_size + 1}–${Math.min(page * meta.page_size, meta.total_items)} of ${meta.total_items}`
                  : "0 organizations / institutions"}
                {meta.total_pages > 1 && (
                  <span className="block">
                    Page {page} of {meta.total_pages}
                  </span>
                )}
              </p>
              {meta.total_pages > 1 && (
                <div className="flex gap-1">
                  <Button
                    type="button"
                    variant="outline"
                    size="icon-sm"
                    aria-label="Previous organization / institution page"
                    disabled={!meta.has_previous}
                    onClick={() => changePage(page - 1)}
                  >
                    <ChevronLeft />
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="icon-sm"
                    aria-label="Next organization / institution page"
                    disabled={!meta.has_next}
                    onClick={() => changePage(page + 1)}
                  >
                    <ChevronRight />
                  </Button>
                </div>
              )}
            </div>
          )}
        </ComboboxContent>
      </Combobox>
      <FieldDescription id={`${id}-help`}>
        {selected
          ? "Your selection is kept while you search other results."
          : `Choose the ${fieldLabel.toLowerCase()} you belong to.`}
      </FieldDescription>
      {error && <FieldError id={`${id}-error`}>{error}</FieldError>}
      <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
        <span className="text-xs text-muted-foreground">
          Can&apos;t find your Organization / Institution?
        </span>
        <Button
          type="button"
          size="sm"
          variant="ghost"
          onClick={onRequest}
          disabled={unavailable}
        >
          <Plus aria-hidden="true" />
          Request to add an Organization / Institution
        </Button>
      </div>
    </Field>
  )
}
