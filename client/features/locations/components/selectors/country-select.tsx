"use client"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import {
  Choice,
  QueryState,
} from "@/features/locations/components/management-controls"

export type CountrySelectProps = {
  value: string
  onValueChange: (id: string) => void
  structuredOnly?: boolean
  disabled?: boolean
  placeholder?: string
  label?: string
  id?: string
  required?: boolean
}
export function CountrySelect({
  value,
  onValueChange,
  structuredOnly = false,
  disabled,
  placeholder,
  label = "Country",
  id,
  required,
}: CountrySelectProps) {
  const query = useCountryOptions(structuredOnly)
  return (
    <div className="min-w-0 space-y-2">
      <Choice
        id={id}
        required={required}
        label={label}
        value={value}
        onChange={onValueChange}
        disabled={disabled || query.isPending || query.isError}
        placeholder={
          query.isPending
            ? "Loading countries…"
            : (placeholder ?? "Select a country")
        }
        searchable
        options={(query.data ?? []).map((country) => ({
          value: country.id,
          label: country.name,
        }))}
      />
      <QueryState
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.isPending && !query.isError && !query.data?.length}
        emptyMessage="No active countries available."
      />
    </div>
  )
}
