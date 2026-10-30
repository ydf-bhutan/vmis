"use client"

import { useEffect, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import {
  Field,
  FieldLabel,
  FieldDescription,
  FieldError,
} from "@/components/ui/field"
import { findOrganizations } from "@/features/registration/api/registration-api"
import type { Organization } from "@/features/registration/types/api"

export function OrganizationPicker({
  locationId,
  countryId,
  selected,
  selectedName,
  onSelect,
  onRequest,
  error,
  disabled = false,
}: {
  locationId: string
  countryId: string
  selected: string
  selectedName?: string
  onSelect: (organization: Organization) => void
  onRequest: () => void
  error?: string
  disabled?: boolean
}) {
  const [search, setSearch] = useState("")
  const [debounced, setDebounced] = useState("")
  const [page, setPage] = useState(1)
  const [localOnly, setLocalOnly] = useState(Boolean(locationId))
  const searchPending = search.trim() !== debounced
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(search.trim()), 250)
    return () => clearTimeout(timer)
  }, [search])
  const results = useQuery({
    queryKey: [
      "registration",
      "organizations",
      countryId,
      localOnly ? locationId : "",
      debounced,
      page,
    ],
    queryFn: ({ signal }) =>
      findOrganizations(
        localOnly ? locationId : "",
        debounced,
        page,
        signal,
        countryId
      ),
    enabled: Boolean(countryId) && !searchPending,
  })
  return (
    <Field data-invalid={Boolean(error)}>
      <FieldLabel htmlFor="organization-search">Organization *</FieldLabel>
      <Input
        id="organization-search"
        value={search}
        onChange={(event) => {
          setSearch(event.target.value)
          setPage(1)
        }}
        placeholder="Search approved organizations"
        maxLength={255}
        disabled={disabled || !countryId}
        aria-invalid={Boolean(error)}
        aria-describedby="organization-search-help"
      />
      <FieldDescription id="organization-search-help">
        {localOnly
          ? "Showing organizations in your selected Dzongkhag."
          : "Showing organizations across your selected country."}{" "}
        Organizations without a recorded location are also included. Select one
        result to continue.
      </FieldDescription>
      {locationId && (
        <Button
          type="button"
          variant="outline"
          aria-pressed={localOnly}
          disabled={disabled || searchPending}
          onClick={() => {
            setLocalOnly((value) => !value)
            setPage(1)
          }}
        >
          {localOnly
            ? "Search across the country"
            : "Limit to selected Dzongkhag"}
        </Button>
      )}
      {selected && selectedName && (
        <p role="status" className="rounded-lg border bg-muted/25 p-3 text-sm">
          Selected organization:{" "}
          <span className="font-medium">{selectedName}</span>
        </p>
      )}
      {(results.isPending || searchPending) && countryId && (
        <p role="status" className="text-sm text-muted-foreground">
          Loading organizations…
        </p>
      )}
      {results.isError && (
        <div role="alert" className="text-sm text-destructive">
          {results.error.message}
          <Button
            type="button"
            variant="link"
            onClick={() => void results.refetch()}
          >
            Try again
          </Button>
        </div>
      )}
      {results.data && (
        <>
          <RadioGroup
            disabled={disabled || searchPending || results.isFetching}
            value={selected}
            onValueChange={(id) => {
              const organization = results.data.data.find(
                (item) => item.id === id
              )
              if (organization) onSelect(organization)
            }}
            aria-label="Organization search results"
          >
            {results.data.data.map((organization) => (
              <FieldLabel
                key={organization.id}
                htmlFor={`organization-${organization.id}`}
              >
                <RadioGroupItem
                  id={`organization-${organization.id}`}
                  value={organization.id}
                />
                {organization.name}
              </FieldLabel>
            ))}
          </RadioGroup>
          {!results.data.data.length && (
            <p
              role="status"
              className="rounded-xl border border-dashed p-4 text-sm text-muted-foreground"
            >
              {localOnly
                ? "No matching approved organization in this Dzongkhag. Try searching across the country or request to add yours below."
                : "No matching approved organization. Try a different name or request to add yours below."}
            </p>
          )}
          {(page > 1 || results.data.meta.has_next) && (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={
                  disabled || page === 1 || results.isFetching || searchPending
                }
                onClick={() => setPage((current) => current - 1)}
              >
                Previous results
              </Button>
              <span className="text-xs text-muted-foreground">Page {page}</span>
              <Button
                type="button"
                variant="outline"
                disabled={
                  disabled ||
                  !results.data.meta.has_next ||
                  results.isFetching ||
                  searchPending
                }
                onClick={() => setPage((current) => current + 1)}
              >
                More results
              </Button>
            </div>
          )}
        </>
      )}
      {error && <FieldError>{error}</FieldError>}
      <Button
        type="button"
        variant="link"
        className="self-start"
        onClick={onRequest}
        disabled={disabled || !countryId}
      >
        Request to add an organization
      </Button>
    </Field>
  )
}
