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

type GeographyField = "country" | "dzongkhag" | "gewog" | "chiwog"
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
  const bhutan =
    countries.find((row) => row.id === draft.country)?.iso2 === "BT"
  const children = (parent: string, code: string) => ({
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
    enabled: bhutan && Boolean(parent),
  })
  const gewogs = useQuery(children(draft.dzongkhag, "GEWOG"))
  const chiwogs = useQuery(children(draft.gewog, "CHIWOG"))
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
      onChange={onChange}
      options={options.map((row) => ({ label: row.name, value: row.id }))}
      error={errors[name]}
      disabled={disabled}
      {...props}
      optional={!props.required}
      validate={(value) => validateGeography({ ...draft, [name]: value })[name]}
    />
  )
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
          {field("gewog", "Gewog", gewogs.data ?? [], {
            searchable: true,
            disabled: disabled || !draft.dzongkhag || gewogs.isPending,
            placeholder: draft.dzongkhag
              ? gewogs.isFetching
                ? "Loading Gewogs..."
                : "Select Gewog (optional)"
              : "Select Dzongkhag first",
            description:
              draft.dzongkhag && gewogs.isSuccess && !gewogs.data.length
                ? "No Gewogs are listed yet. You can continue with your Dzongkhag."
                : undefined,
          })}
          {field("chiwog", "Chiwog", chiwogs.data ?? [], {
            searchable: true,
            disabled: disabled || !draft.gewog || chiwogs.isPending,
            placeholder: draft.gewog
              ? chiwogs.isFetching
                ? "Loading Chiwogs..."
                : "Select Chiwog (optional)"
              : "Select Gewog first",
            description:
              draft.gewog && chiwogs.isSuccess && !chiwogs.data.length
                ? "No chiwogs are listed yet. You can continue with your Gewog."
                : undefined,
          })}
          {(draft.gewog || draft.chiwog) && (
            <div className="flex flex-wrap gap-2 sm:col-span-2">
              {draft.gewog && (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={disabled}
                  onClick={() => onChange("gewog", "")}
                >
                  Clear optional Gewog and Chiwog
                </Button>
              )}
              {draft.chiwog && (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={disabled}
                  onClick={() => onChange("chiwog", "")}
                >
                  Clear Chiwog
                </Button>
              )}
            </div>
          )}
          {[gewogs, chiwogs].map(
            (query, index) =>
              query.isError && (
                <div
                  key={index}
                  role="alert"
                  className="text-sm text-destructive"
                >
                  Could not load {index === 0 ? "Gewogs" : "chiwogs"}.{" "}
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => void query.refetch()}
                  >
                    Try again
                  </Button>
                </div>
              )
          )}
        </>
      )}
    </div>
  )
}
