"use client"

import { validateGeography } from "../lib/validation"
import { Button } from "@/components/ui/button"
import {
  RegistrationField,
  type RegistrationFieldProps,
} from "./registration-field"
import { useQuery } from "@tanstack/react-query"
import { publicCatalog } from "../api/registration-api"
import type { OrganizationDraft } from "../types/registration"
import type { DirectoryItem, RegistrationCountry } from "../types/api"
import { bhutanAreaLabels } from "../lib/bhutan-areas"

type GeographyField = "country" | "dzongkhag" | "gewog" | "chiwog"

// `gewog` holds the selected Gewog or Thromde; `chiwog` holds its Chiwog or
// Demkhong. Draft keys stay unchanged so saved drafts keep working.
export function RegistrationLocationFields({
  draft,
  countries,
  districts,
  onChange,
  errors,
  disabled = false,
}: {
  draft: OrganizationDraft
  countries: RegistrationCountry[]
  districts: DirectoryItem[]
  onChange: (name: GeographyField, value: string) => void
  errors: Partial<Record<keyof OrganizationDraft, string>>
  disabled?: boolean
}) {
  const bhutan = countries.find((row) => row.id === draft.country)?.is_bhutan
  const children = (parent: string, code: string, enabled = true) => ({
    queryKey: [
      "registration",
      "location-children",
      draft.country,
      parent,
      code,
    ],
    queryFn: ({ signal }: { signal: AbortSignal }) =>
      publicCatalog<DirectoryItem>(
        `/locations/${encodeURIComponent(parent)}/children?location_type_code=${code}`,
        signal
      ),
    enabled: Boolean(bhutan && parent && enabled),
  })
  const gewogs = useQuery(children(draft.dzongkhag, "GEWOG"))
  const thromdes = useQuery(children(draft.dzongkhag, "THROMDE"))
  const thromdeSelected = Boolean(
    draft.gewog && thromdes.data?.some((row) => row.id === draft.gewog)
  )
  // Wait for Thromdes so a restored selection loads the matching subdivision.
  const jurisdictionKnown = thromdes.isSuccess || thromdes.isError
  const chiwogs = useQuery(
    children(draft.gewog, "CHIWOG", jurisdictionKnown && !thromdeSelected)
  )
  const demkhongs = useQuery(
    children(draft.gewog, "DEMKHONG", jurisdictionKnown && thromdeSelected)
  )
  const subdivisions = thromdeSelected ? demkhongs : chiwogs
  const labels = bhutanAreaLabels({
    hasThromde: Boolean(thromdes.data?.length),
    thromdeSelected,
    jurisdictionSelected: Boolean(draft.gewog),
  })
  const jurisdictionOptions = [...(thromdes.data ?? []), ...(gewogs.data ?? [])]
  const jurisdictionsLoading =
    Boolean(draft.dzongkhag) && (gewogs.isFetching || thromdes.isFetching)
  const field = (
    name: GeographyField,
    label: string,
    options: DirectoryItem[],
    props: Partial<RegistrationFieldProps<GeographyField>> = {}
  ) => (
    <RegistrationField
      name={name}
      label={label}
      value={draft[name]}
      onChange={(fieldName, next) =>
        onChange(fieldName, next === "__clear_location__" ? "" : next)
      }
      options={[
        ...((name === "gewog" || name === "chiwog") && draft[name]
          ? [{ label: "Clear selection", value: "__clear_location__" }]
          : []),
        ...options.map((row) => ({ label: row.name, value: row.id })),
      ]}
      error={errors[name]}
      disabled={disabled}
      {...props}
      optional={!props.required}
      validate={(value) => validateGeography({ ...draft, [name]: value })[name]}
    />
  )
  const failures = [
    { query: gewogs, label: "Gewogs" },
    { query: thromdes, label: "Thromdes" },
    {
      query: subdivisions,
      label: thromdeSelected ? "Demkhongs" : "Chiwogs",
    },
  ].filter(({ query }) => query.isError)
  return (
    <div className="grid gap-5 sm:grid-cols-2">
      {field("country", "Country", countries, {
        required: true,
        searchable: true,
        placeholder: "Select your country",
      })}
      {bhutan && (
        <>
          {field("dzongkhag", "Dzongkhag", districts, {
            required: true,
            searchable: true,
            placeholder: "Search or select a Dzongkhag",
            description: districts.length
              ? undefined
              : "No active Dzongkhag is available. Please contact support.",
          })}
          {field("gewog", labels.jurisdiction, jurisdictionOptions, {
            searchable: true,
            disabled:
              disabled ||
              !draft.dzongkhag ||
              gewogs.isPending ||
              thromdes.isPending,
            placeholder: draft.dzongkhag
              ? jurisdictionsLoading
                ? "Loading areas..."
                : `Select ${labels.jurisdiction} (optional)`
              : "Select Dzongkhag first",
            description: !draft.dzongkhag
              ? undefined
              : gewogs.isSuccess &&
                  thromdes.isSuccess &&
                  !jurisdictionOptions.length
                ? "No areas are listed yet. You can continue with your Dzongkhag."
                : thromdes.data?.length
                  ? "Choose the Thromde if you live within the city (municipal) area."
                  : undefined,
          })}
          {field("chiwog", labels.subdivision, subdivisions.data ?? [], {
            searchable: true,
            disabled:
              disabled ||
              !draft.gewog ||
              !jurisdictionKnown ||
              subdivisions.isPending,
            placeholder: draft.gewog
              ? subdivisions.isFetching || !jurisdictionKnown
                ? `Loading ${labels.subdivisionPlural}...`
                : `Select ${labels.subdivision} (optional)`
              : `Select ${labels.jurisdiction} first`,
            description:
              draft.gewog && subdivisions.isSuccess && !subdivisions.data.length
                ? `No ${labels.subdivisionPlural} are listed yet. You can continue with your ${thromdeSelected ? "Thromde" : "Gewog"}.`
                : undefined,
          })}
          {failures.map(({ query, label }) => (
            <div
              key={label}
              role="alert"
              className="flex flex-wrap items-center gap-x-2 text-sm text-destructive sm:col-span-2"
            >
              Could not load {label}.
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => void query.refetch()}
              >
                Try again
              </Button>
            </div>
          ))}
        </>
      )}
    </div>
  )
}
