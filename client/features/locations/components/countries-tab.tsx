"use client"
import { useState } from "react"
import { Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useAdminCountries } from "@/features/locations/hooks/use-admin-locations"
import {
  LocationToolbar,
  StatusChoice,
} from "@/features/locations/components/location-toolbar"
import {
  Choice,
  SearchField,
} from "@/features/management/components/workflow-ui"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  ManagementPagination,
  LifecycleControl,
  DeleteRecordDialog,
  QueryState,
  RecordsTable,
  RowActions,
  TableCell,
  TableRow,
} from "@/features/locations/components/management-controls"
import { CountryForm } from "@/features/locations/components/record-forms"
import { statusParams } from "@/features/locations/lib/location-utils"
import type { Country, StatusFilter } from "@/features/locations/types"

export function CountriesTab() {
  const access = usePermissions(),
    [search, setSearch] = useState(""),
    [status, setStatus] = useState<StatusFilter>("active"),
    [structured, setStructured] = useState("all"),
    [page, setPage] = useState(1),
    [form, setForm] = useState<Country | null | undefined>(undefined),
    [deleting, setDeleting] = useState<Country | null>(null)
  const query = useAdminCountries({
    page,
    page_size: 20,
    search: useDebouncedValue(search.trim()),
    ...statusParams(status),
    structured_locations_enabled:
      structured === "all" ? undefined : structured === "yes",
  })
  if (form !== undefined)
    return (
      <CountryForm
        key={form?.id ?? "new"}
        row={form ?? undefined}
        onClose={() => setForm(undefined)}
      />
    )
  return (
    <section className="space-y-4">
      {deleting && (
        <DeleteRecordDialog
          resource="countries"
          row={deleting}
          countryId={deleting.id}
          onClose={() => setDeleting(null)}
        />
      )}
      <LocationToolbar
        title="Countries"
        description="Manage country records and availability for registration."
        action={
          access.can("locations.countries.create") ? (
            <Button className="h-9" onClick={() => setForm(null)}>
              <Plus />
              Add Country
            </Button>
          ) : undefined
        }
        activeCount={
          [search.trim(), status !== "active", structured !== "all"].filter(
            Boolean
          ).length
        }
        onClear={() => {
          setSearch("")
          setStatus("active")
          setStructured("all")
          setPage(1)
        }}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        total={query.data?.meta.total_items}
        noun="countries"
      >
        <SearchField
          label="Search countries"
          value={search}
          onChange={(value) => {
            setSearch(value)
            setPage(1)
          }}
        />
        <StatusChoice
          value={status}
          onChange={(value) => {
            setStatus(value)
            setPage(1)
          }}
        />
        <Choice
          label="Structured Locations"
          value={structured}
          onChange={(value) => {
            setStructured(value)
            setPage(1)
          }}
          options={[
            { value: "all", label: "All countries" },
            { value: "yes", label: "Structured" },
            { value: "no", label: "Not configured" },
          ]}
        />
      </LocationToolbar>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
        emptyMessage="No countries found. Try clearing the search or filters."
        emptyAction={
          page > 1 ? (
            <Button variant="outline" onClick={() => setPage(1)}>
              Return to first page
            </Button>
          ) : undefined
        }
      >
        <RecordsTable
          headers={[
            "Country",
            "ISO 2",
            "ISO 3",
            "Numeric Code",
            "Structured Locations",
            "Status",
            "Actions",
          ]}
          footer={
            <ManagementPagination
              page={page}
              pageSize={20}
              totalItems={query.data?.meta.total_items ?? 0}
              onPageChange={setPage}
            />
          }
        >
          {query.data?.data.map((row) => (
            <TableRow key={row.id}>
              <TableCell className="px-4 font-medium">{row.name}</TableCell>
              <TableCell>{row.iso2}</TableCell>
              <TableCell>{row.iso3}</TableCell>
              <TableCell>{row.numeric_code ?? "—"}</TableCell>
              <TableCell>
                <Badge variant="outline">
                  {row.structured_locations_enabled
                    ? "Structured"
                    : "Not Configured"}
                </Badge>
              </TableCell>
              <TableCell>
                <LifecycleControl
                  resource="countries"
                  row={row}
                  countryId={row.id}
                />
              </TableCell>
              <TableCell>
                <RowActions
                  name={row.name}
                  remove={
                    access.can("locations.countries.delete")
                      ? () => setDeleting(row)
                      : undefined
                  }
                  edit={
                    access.can("locations.countries.update")
                      ? () => setForm(row)
                      : undefined
                  }
                />
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
    </section>
  )
}
