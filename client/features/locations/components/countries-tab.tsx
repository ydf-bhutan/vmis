"use client"
import { Globe } from "lucide-react"
import { nextSortDirection, type SortDirection } from "@/lib/table-sort"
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

import {
  CatalogBulkProvider,
  CatalogBulkActions,
  BulkSelectAll,
  BulkSelectRow,
} from "@/features/catalog-management/components/catalog-bulk-actions"
import { useLocationBulkActions } from "@/features/locations/hooks/use-location-mutations"

export function CountriesTab() {
  const access = usePermissions(),
    [search, setSearch] = useState(""),
    [status, setStatus] = useState<StatusFilter>("active"),
    [structured, setStructured] = useState("all"),
    [page, setPage] = useState(1),
    [sortOrder, setSortOrder] = useState<SortDirection>("asc"),
    [form, setForm] = useState<Country | null | undefined>(undefined),
    [deleting, setDeleting] = useState<Country | null>(null)
  const query = useAdminCountries({
    sort: sortOrder === "asc" ? "name" : "-name",
    page,
    page_size: 20,
    search: useDebouncedValue(search.trim()),
    ...statusParams(status),
    structured_locations_enabled:
      structured === "all" ? undefined : structured === "yes",
  })
  const bulk = useLocationBulkActions("countries", "")
  if (form !== undefined)
    return (
      <CountryForm
        key={form?.id ?? "new"}
        row={form ?? undefined}
        onClose={() => setForm(undefined)}
      />
    )
  const hasFilters = Boolean(
    [search.trim(), status !== "active", structured !== "all"].filter(Boolean)
      .length || page > 1
  )
  const showEmptyCreate =
    query.isSuccess && !query.data.data.length && !hasFilters
  return (
    <CatalogBulkProvider
      records={query.data?.data ?? []}
      scope={JSON.stringify([sortOrder, page, search, status, structured])}
      disabled={query.isFetching}
      onDelete={
        access.can("locations.countries.delete") ? bulk.onDelete : undefined
      }
      onDeactivate={
        access.can("locations.countries.deactivate")
          ? bulk.onDeactivate
          : undefined
      }
      onReactivate={
        access.can("locations.countries.activate")
          ? bulk.onReactivate
          : undefined
      }
      onComplete={bulk.onComplete}
    >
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
            <>
              <CatalogBulkActions />
              {!showEmptyCreate && access.can("locations.countries.create") ? (
                <Button onClick={() => setForm(null)}>
                  <Plus />
                  Add Country
                </Button>
              ) : undefined}
            </>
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
          emptyTitle={hasFilters ? "No matching records" : "No countries yet"}
          emptyIcon={Globe}
          emptyMessage={
            hasFilters
              ? "Try another search or clear your filters."
              : "Countries will appear here once they have been added."
          }
          emptyAction={
            hasFilters ? (
              <Button
                variant="outline"
                onClick={() => {
                  setSearch("")
                  setStatus("active")
                  setStructured("all")
                  setPage(1)
                }}
              >
                Clear filters
              </Button>
            ) : access.can("locations.countries.create") ? (
              <Button onClick={() => setForm(null)}>
                <Plus />
                Add Country
              </Button>
            ) : undefined
          }
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
          empty={!query.data?.data.length}
        >
          <RecordsTable
            selection={
              (access.can("locations.countries.delete") ||
                access.can("locations.countries.deactivate") ||
                access.can("locations.countries.activate")) && <BulkSelectAll />
            }
            sort={{
              column: 0,
              direction: sortOrder,
              onToggle: () => {
                setSortOrder(nextSortDirection(sortOrder))
                setPage(1)
              },
            }}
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
                <TableCell className="px-4 font-medium">
                  <BulkSelectRow id={row.id} name={row.name}>
                    {row.name}
                  </BulkSelectRow>
                </TableCell>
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
    </CatalogBulkProvider>
  )
}
