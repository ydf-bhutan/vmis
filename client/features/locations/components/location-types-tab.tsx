"use client"
import { useState, type ReactNode } from "react"
import { Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useAdminLocationTypes } from "@/features/locations/hooks/use-admin-locations"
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
import { LocationTypeForm } from "@/features/locations/components/record-forms"
import {
  readableLabel,
  statusParams,
} from "@/features/locations/lib/location-utils"
import {
  locationCategories,
  type Country,
  type LocationType,
  type LocationCategory,
  type StatusFilter,
} from "@/features/locations/types"

export function LocationTypesTab({
  country,
  countryControl,
}: {
  country: Country
  countryControl: ReactNode
}) {
  const access = usePermissions(),
    [search, setSearch] = useState(""),
    [status, setStatus] = useState<StatusFilter>("active"),
    [category, setCategory] = useState("all"),
    [page, setPage] = useState(1),
    [form, setForm] = useState<LocationType | null | undefined>(undefined),
    [deleting, setDeleting] = useState<LocationType | null>(null)
  const query = useAdminLocationTypes({
    country_id: country.id,
    page,
    page_size: 20,
    search: useDebouncedValue(search.trim()),
    ...statusParams(status),
    category: category === "all" ? undefined : (category as LocationCategory),
  })
  if (form !== undefined)
    return (
      <LocationTypeForm
        key={form?.id ?? "new"}
        row={form ?? undefined}
        country={country}
        onClose={() => setForm(undefined)}
      />
    )
  return (
    <section className="space-y-4">
      {deleting && (
        <DeleteRecordDialog
          resource="types"
          row={deleting}
          countryId={country.id}
          onClose={() => setDeleting(null)}
        />
      )}
      <LocationToolbar
        title={`Location types in ${country.name}`}
        description="Define the levels and categories used in this country's hierarchy."
        action={
          access.can("locations.types.create") ? (
            <Button className="h-9" onClick={() => setForm(null)}>
              <Plus />
              Add Location Type
            </Button>
          ) : undefined
        }
        activeCount={
          [search.trim(), status !== "active", category !== "all"].filter(
            Boolean
          ).length
        }
        onClear={() => {
          setSearch("")
          setStatus("active")
          setCategory("all")
          setPage(1)
        }}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        total={query.data?.meta.total_items}
        noun="location types"
        filters={countryControl}
      >
        <SearchField
          label="Search location types"
          value={search}
          onChange={(value) => {
            setSearch(value)
            setPage(1)
          }}
        />
        <Choice
          label="Category"
          value={category}
          onChange={(value) => {
            setCategory(value)
            setPage(1)
          }}
          options={[
            { value: "all", label: "All categories" },
            ...locationCategories.map((value) => ({
              value,
              label: readableLabel(value),
            })),
          ]}
        />
        <StatusChoice
          value={status}
          onChange={(value) => {
            setStatus(value)
            setPage(1)
          }}
        />
      </LocationToolbar>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
        emptyMessage="No location types found. Try clearing the search or filters."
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
            "Name",
            "Code",
            "Category",
            "Level",
            "Required",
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
              <TableCell>{row.code}</TableCell>
              <TableCell>{readableLabel(row.category)}</TableCell>
              <TableCell>{row.level_order}</TableCell>
              <TableCell>{row.is_required ? "Yes" : "No"}</TableCell>
              <TableCell>
                <LifecycleControl
                  resource="types"
                  row={row}
                  countryId={country.id}
                />
              </TableCell>
              <TableCell>
                <RowActions
                  name={row.name}
                  remove={
                    access.can("locations.types.delete")
                      ? () => setDeleting(row)
                      : undefined
                  }
                  edit={
                    access.can("locations.types.update")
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
