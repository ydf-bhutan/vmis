"use client"
import { MapPinned } from "lucide-react"
import { nextSortDirection, type SortDirection } from "@/lib/table-sort"
import { useState, type ReactNode } from "react"
import { Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  useAdminLocations,
  useAdminTypeOptions,
} from "@/features/locations/hooks/use-admin-locations"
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
  RecordPage,
  RecordsTable,
  RowActions,
  TableCell,
  TableRow,
} from "@/features/locations/components/management-controls"
import { LocationTree } from "@/features/locations/components/location-tree"
import { LocationForm } from "@/features/locations/components/location-form"
import { MoveLocationForm } from "@/features/locations/components/move-location-form"
import { SelectionPath } from "@/features/locations/components/selectors/location-search-select"
import { statusParams } from "@/features/locations/lib/location-utils"
import type {
  Country,
  LocationSummary,
  StatusFilter,
} from "@/features/locations/types"

import {
  CatalogBulkProvider,
  CatalogBulkActions,
  BulkSelectAll,
  BulkSelectRow,
} from "@/features/catalog-management/components/catalog-bulk-actions"
import { useLocationBulkActions } from "@/features/locations/hooks/use-location-mutations"

export function LocationsTab({
  country,
  countryControl,
  onConfigure,
}: {
  country: Country
  countryControl: ReactNode
  onConfigure: () => void
}) {
  const access = usePermissions(),
    [search, setSearch] = useState(""),
    [status, setStatus] = useState<StatusFilter>("active"),
    [type, setType] = useState("all"),
    [view, setView] = useState("tree"),
    [page, setPage] = useState(1),
    [sortOrder, setSortOrder] = useState<SortDirection>("asc"),
    [rootOnly, setRootOnly] = useState(false)
  const [edit, setEdit] = useState<LocationSummary | null | undefined>(
      undefined
    ),
    [move, setMove] = useState<LocationSummary | null>(null),
    [path, setPath] = useState<LocationSummary | null>(null),
    [deleting, setDeleting] = useState<LocationSummary | null>(null)
  const term = useDebouncedValue(search.trim()),
    filtering = Boolean(term) || type !== "all" || status === "inactive",
    tree = view === "tree" && !filtering
  const types = useAdminTypeOptions(
    country.id,
    access.can("locations.read_inactive")
  )
  const query = useAdminLocations(
    {
      country_id: country.id,
      page,
      page_size: 20,
      root_only: tree || rootOnly,
      search: term,
      location_type_id: type === "all" ? undefined : type,
      ...statusParams(status),
      sort: tree ? "sort_order" : sortOrder === "asc" ? "name" : "-name",
    },
    country.structured_locations_enabled
  )
  const bulk = useLocationBulkActions("areas", country.id)
  if (!country.structured_locations_enabled)
    return (
      <section className="space-y-4">
        <LocationToolbar
          title={`Locations in ${country.name}`}
          description="Select a country to manage its geographic areas."
          onRefresh={() => void types.refetch()}
          refreshing={types.isFetching}
          primaryControl={
            <div className="w-full sm:max-w-sm">{countryControl}</div>
          }
        />
        <QueryState
          empty
          emptyMessage="Structured location data has not been configured for this country."
          emptyAction={
            access.can("locations.types.create") ? (
              <Button variant="outline" onClick={onConfigure}>
                Configure Location Types
              </Button>
            ) : undefined
          }
        />
      </section>
    )
  if (edit !== undefined)
    return (
      <LocationForm
        country={country}
        id={edit?.id}
        onClose={() => setEdit(undefined)}
      />
    )
  if (move)
    return (
      <MoveLocationForm
        country={country}
        row={move}
        onClose={() => setMove(null)}
      />
    )
  if (path)
    return (
      <RecordPage
        title={`Path for ${path.name}`}
        description="Country and location ancestors from the public lookup API."
        onClose={() => setPath(null)}
      >
        <SelectionPath id={path.id} />
      </RecordPage>
    )
  const hasFilters = Boolean(
    [
      search.trim(),
      type !== "all",
      status !== "active",
      rootOnly && !tree,
    ].filter(Boolean).length || page > 1
  )
  const showEmptyCreate =
    query.isSuccess && types.isSuccess && !query.data.data.length && !hasFilters
  return (
    <CatalogBulkProvider
      records={query.data?.data ?? []}
      scope={JSON.stringify([
        sortOrder,
        country.id,
        page,
        search,
        status,
        type,
        view,
        rootOnly,
      ])}
      disabled={query.isFetching}
      onDelete={
        access.can("locations.areas.delete") ? bulk.onDelete : undefined
      }
      onDeactivate={
        access.can("locations.areas.deactivate") ? bulk.onDeactivate : undefined
      }
      onReactivate={
        access.can("locations.areas.activate") ? bulk.onReactivate : undefined
      }
      onComplete={bulk.onComplete}
    >
      <section className="space-y-4">
        <LocationToolbar
          title={`Locations in ${country.name}`}
          description="Browse the hierarchy or switch to a table to manage locations."
          secondaryActions={<CatalogBulkActions />}
          action={
            !showEmptyCreate && access.can("locations.areas.create") ? (
              <Button onClick={() => setEdit(null)}>
                <Plus />
                Add Location
              </Button>
            ) : undefined
          }
          activeCount={
            [
              search.trim(),
              type !== "all",
              status !== "active",
              rootOnly && !tree,
            ].filter(Boolean).length
          }
          onClear={() => {
            setSearch("")
            setType("all")
            setStatus("active")
            setRootOnly(false)
            setPage(1)
          }}
          onRefresh={() => {
            void query.refetch()
            void types.refetch()
          }}
          refreshing={query.isFetching || types.isFetching}
          filters={
            <>
              {countryControl}
              {!tree && (
                <Choice
                  label="Scope"
                  value={rootOnly ? "roots" : "all"}
                  onChange={(value) => {
                    setRootOnly(value === "roots")
                    setPage(1)
                  }}
                  options={[
                    { value: "all", label: "All locations" },
                    { value: "roots", label: "Root locations" },
                  ]}
                />
              )}
            </>
          }
          primaryControl={
            <SearchField
              label="Search locations"
              value={search}
              onChange={(value) => {
                setSearch(value)
                setPage(1)
              }}
            />
          }
        >
          <Choice
            label="Location Type"
            value={type}
            onChange={(value) => {
              setType(value)
              setPage(1)
            }}
            options={[
              { value: "all", label: "All types" },
              ...(types.data ?? []).map((row) => ({
                value: row.id,
                label: row.name,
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
          <Choice
            label="View"
            value={view}
            onChange={(value) => {
              setView(value)
              setPage(1)
            }}
            options={[
              { value: "tree", label: "Tree" },
              { value: "table", label: "Table" },
            ]}
          />
        </LocationToolbar>
        {filtering && view === "tree" && (
          <p className="text-xs text-muted-foreground">
            Matching locations are shown as a table while filters are applied.
          </p>
        )}
        <QueryState
          emptyTitle={hasFilters ? "No matching records" : "No locations yet"}
          emptyIcon={MapPinned}
          emptyMessage={
            hasFilters
              ? "Try another search or clear your filters."
              : "Locations will appear here once they have been added."
          }
          emptyAction={
            hasFilters ? (
              <Button
                variant="outline"
                onClick={() => {
                  setSearch("")
                  setType("all")
                  setStatus("active")
                  setRootOnly(false)
                  setPage(1)
                }}
              >
                Clear filters
              </Button>
            ) : access.can("locations.areas.create") ? (
              <Button onClick={() => setEdit(null)}>
                <Plus />
                Add Location
              </Button>
            ) : undefined
          }
          loading={query.isPending || types.isPending}
          error={query.error ?? types.error}
          retry={() => {
            void query.refetch()
            void types.refetch()
          }}
          empty={!query.data?.data.length}
        >
          {tree ? (
            <LocationTree
              rows={query.data?.data ?? []}
              countryId={country.id}
              types={types.data ?? []}
              includeInactive={status === "all"}
              onEdit={setEdit}
              onMove={setMove}
              onPath={setPath}
              onDelete={setDeleting}
              footer={
                <ManagementPagination
                  page={page}
                  pageSize={20}
                  totalItems={query.data?.meta.total_items ?? 0}
                  onPageChange={setPage}
                />
              }
            />
          ) : (
            <RecordsTable
              selection={
                (access.can("locations.areas.delete") ||
                  access.can("locations.areas.deactivate") ||
                  access.can("locations.areas.activate")) && <BulkSelectAll />
              }
              headers={["Name", "Type", "Parent", "Status", "Actions"]}
              sort={{
                column: 0,
                direction: sortOrder,
                onToggle: () => {
                  setSortOrder(nextSortDirection(sortOrder))
                  setPage(1)
                },
              }}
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
                  <TableCell className="max-w-56 px-4 font-medium break-words whitespace-normal">
                    <BulkSelectRow id={row.id} name={row.name}>
                      {row.name}
                    </BulkSelectRow>
                  </TableCell>
                  <TableCell>
                    {types.data?.find(
                      (type) => type.id === row.location_type_id
                    )?.name ?? "Location"}
                  </TableCell>
                  <TableCell>
                    {row.parent_id ? (
                      row.is_active ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setPath(row)}
                        >
                          View path
                        </Button>
                      ) : (
                        "Child location"
                      )
                    ) : (
                      "Country root"
                    )}
                  </TableCell>
                  <TableCell>
                    <LifecycleControl
                      resource="areas"
                      row={row}
                      countryId={country.id}
                    />
                  </TableCell>
                  <TableCell>
                    <RowActions
                      name={row.name}
                      remove={
                        access.can("locations.areas.delete")
                          ? () => setDeleting(row)
                          : undefined
                      }
                      edit={
                        access.can("locations.areas.update")
                          ? () => setEdit(row)
                          : undefined
                      }
                      move={
                        access.can("locations.areas.move")
                          ? () => setMove(row)
                          : undefined
                      }
                      extra={
                        row.is_active
                          ? { label: "View path", action: () => setPath(row) }
                          : undefined
                      }
                    />
                  </TableCell>
                </TableRow>
              ))}
            </RecordsTable>
          )}
        </QueryState>
        {deleting && (
          <DeleteRecordDialog
            resource="areas"
            row={deleting}
            countryId={country.id}
            onClose={() => setDeleting(null)}
          />
        )}
      </section>
    </CatalogBulkProvider>
  )
}
