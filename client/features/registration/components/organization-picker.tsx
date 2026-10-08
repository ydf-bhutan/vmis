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
  onSelect,
  onRequest,
  error,
}: {
  locationId: string
  countryId: string
  selected: string
  onSelect: (organization: Organization) => void
  onRequest: () => void
  error?: string
}) {
  const [search, setSearch] = useState("")
  const [debounced, setDebounced] = useState("")
  const [page, setPage] = useState(1)
  const [localOnly, setLocalOnly] = useState(false)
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
    enabled: Boolean(countryId),
  })
  return (
    <Field data-invalid={Boolean(error)}>
      <FieldLabel htmlFor="organization-search">
        Find your organization *
      </FieldLabel>
      <Input
        id="organization-search"
        value={search}
        onChange={(event) => {
          setSearch(event.target.value)
          setPage(1)
        }}
        placeholder="Search approved organizations"
        maxLength={255}
        disabled={!countryId}
        aria-invalid={Boolean(error)}
      />
      <FieldDescription>
        Search approved organizations in your selected country. Organizations
        without a recorded location are included.
      </FieldDescription>
      {locationId && (
        <Button
          type="button"
          variant="outline"
          aria-pressed={localOnly}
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
      {results.isPending && countryId && (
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
              No matching approved organization. Request to add yours below.
            </p>
          )}
          <div className="flex items-center justify-between gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={page === 1 || results.isFetching}
              onClick={() => setPage((current) => current - 1)}
            >
              Previous results
            </Button>
            <span className="text-xs text-muted-foreground">Page {page}</span>
            <Button
              type="button"
              variant="outline"
              disabled={!results.data.meta.has_next || results.isFetching}
              onClick={() => setPage((current) => current + 1)}
            >
              More results
            </Button>
          </div>
        </>
      )}
      {error && <FieldError>{error}</FieldError>}
      <Button
        type="button"
        variant="link"
        className="self-start"
        onClick={onRequest}
      >
        Request to add an organization
      </Button>
    </Field>
  )
}
