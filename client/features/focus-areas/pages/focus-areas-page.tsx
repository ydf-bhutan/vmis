"use client"
import { ListToolbar } from "@/components/list-toolbar"
import { SearchField } from "@/components/search-field"
import { StatusBadge } from "@/components/ui/status-badge"
import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { CatalogStatusFilter } from "@/features/catalog-management/components/catalog-status-filter"
import { SortableTableHead } from "@/components/ui/table-sort"
import { nextSortDirection, type SortDirection } from "@/lib/table-sort"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Goal, Plus } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"

import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import {
  Table,
  TableFrame,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  deleteOpportunityCatalogRecord,
  opportunityCatalogKeys,
  setOpportunityCatalogStatus,
  type OpportunityCatalogFilters,
} from "@/features/opportunity-catalogs/api/catalog-api"
import {
  useOpportunityCatalog,
  useDebouncedCatalogSearch,
} from "@/features/opportunity-catalogs/hooks/use-opportunity-catalog"

import { CatalogRowActions } from "@/features/catalog-management/components/catalog-row-actions"

import {
  CatalogBulkProvider,
  CatalogBulkActions,
  BulkSelectAll,
  BulkSelectRow,
} from "@/features/catalog-management/components/catalog-bulk-actions"

function Content() {
  const access = usePermissions()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState("")
  const [status, setStatus] =
    useState<OpportunityCatalogFilters["status"]>("all")
  const [sortOrder, setSortOrder] = useState<SortDirection>("asc")
  const [page, setPage] = useState(1)
  const debouncedSearch = useDebouncedCatalogSearch(search)
  const query = useOpportunityCatalog("focus-areas", {
    page,
    search: debouncedSearch,
    status,
    sort_by: "name",
    sort_order: sortOrder,
  })
  const statusMutation = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      setOpportunityCatalogStatus("focus-areas", id, active),
    onSuccess: async (record) => {
      toast.success(
        `Focus area ${record.is_active ? "activated" : "deactivated"}.`
      )
      await queryClient.invalidateQueries({
        queryKey: opportunityCatalogKeys.all("focus-areas"),
      })
    },
    onError: (error) => toast.error(error.message),
  })
  const hasFilters = Boolean(search.trim() || status !== "all" || page > 1)
  const showEmptyCreate =
    query.isSuccess && !query.data.data.length && !hasFilters
  const totalPages = Math.max(1, query.data?.meta.total_pages ?? 1)
  if (query.data && page > totalPages) setPage(totalPages)

  return (
    <CatalogBulkProvider
      records={query.data?.data ?? []}
      scope={JSON.stringify([page, search, status, sortOrder])}
      disabled={query.isFetching || search !== debouncedSearch}
      onDelete={
        access.can("focus_areas.delete")
          ? (id) => deleteOpportunityCatalogRecord("focus-areas", id)
          : undefined
      }
      onDeactivate={
        access.can("focus_areas.deactivate")
          ? (id) => setOpportunityCatalogStatus("focus-areas", id, false)
          : undefined
      }
      onReactivate={
        access.can("focus_areas.deactivate")
          ? (id) => setOpportunityCatalogStatus("focus-areas", id, true)
          : undefined
      }
      onComplete={() =>
        queryClient.invalidateQueries({
          queryKey: opportunityCatalogKeys.all("focus-areas"),
        })
      }
    >
      <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
        <div className="mb-6 flex flex-wrap justify-between gap-4">
          <div>
            <PageTitle icon={Goal}>Focus Areas</PageTitle>
            <p className="mt-1 text-sm text-muted-foreground">
              Manage focus areas used for volunteer opportunities.
            </p>
          </div>
        </div>
        <ListToolbar
          onRefresh={() => void query.refetch()}
          refreshing={query.isFetching}
          className="mb-4"
          secondaryActions={<CatalogBulkActions />}
          actions={
            !showEmptyCreate &&
            access.can("focus_areas.create") && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/focus-areas/new" />}
                className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
              >
                <Plus className="size-4" />
                Add Focus Area
              </Button>
            )
          }
          primaryControl={
            <SearchField
              label="Search focus areas"
              value={search}
              maxLength={255}
              onChange={(next) => {
                setSearch(next)
                setPage(1)
              }}
            />
          }
        >
          <CatalogStatusFilter
            value={status}
            onChange={(value) => {
              setStatus(value)
              setPage(1)
            }}
          />
        </ListToolbar>
        {query.isError ? (
          <div role="alert" className="rounded-lg border bg-card p-5">
            <p>{query.error.message || "Could not load focus areas."}</p>
            <Button
              variant="outline"
              className="mt-3"
              onClick={() => void query.refetch()}
            >
              Retry
            </Button>
          </div>
        ) : query.isPending ? (
          <div
            role="status"
            aria-label="Loading focus areas"
            className="space-y-3 rounded-lg border bg-card p-4"
          >
            {Array.from({ length: 7 }, (_, index) => (
              <Skeleton key={index} className="h-7 w-full" />
            ))}
          </div>
        ) : query.data.data.length === 0 ? (
          <ListEmptyState
            icon={Goal}
            title={"No focus areas yet"}
            description={
              "Focus areas will appear here once they have been added."
            }
            filtered={hasFilters}
            onReset={() => {
              setSearch("")
              setStatus("all")
              setPage(1)
            }}
            createAction={
              access.can("focus_areas.create") && (
                <Button
                  nativeButton={false}
                  render={<Link href="/dashboard/focus-areas/new" />}
                  className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
                >
                  <Plus className="size-4" />
                  Add Focus Area
                </Button>
              )
            }
          />
        ) : (
          <TableFrame>
            <Table
              responsive
              className="w-full min-w-[900px] border-collapse text-left text-sm"
            >
              <TableHeader>
                <TableRow>
                  <SortableTableHead
                    className="w-[30%] px-3 py-2"
                    label="Focus Area Name"
                    direction={sortOrder}
                    onSort={() => {
                      setSortOrder(nextSortDirection(sortOrder))
                      setPage(1)
                    }}
                    selection={<BulkSelectAll />}
                  />
                  <TableHead className="px-3 py-2">
                    Focus Area Description
                  </TableHead>
                  <TableHead className="w-36 px-3 py-2">Status</TableHead>
                  <TableHead className="w-20 px-3 py-2">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.data.map((area) => (
                  <TableRow key={area.id}>
                    <TableCell mobile="title" className="px-3 py-2 font-medium">
                      <BulkSelectRow id={area.id} name={area.name}>
                        <Link
                          href={`/dashboard/focus-areas/${area.id}/edit`}
                          className="hover:text-primary-text"
                        >
                          {area.name}
                        </Link>
                      </BulkSelectRow>
                    </TableCell>
                    <TableCell
                      mobile="wide"
                      mobileLabel="Focus Area Description"
                      className="px-3 py-2"
                    >
                      {area.description || (
                        <span className="text-muted-foreground italic">
                          No description
                        </span>
                      )}
                    </TableCell>
                    <TableCell mobile="status" className="px-3 py-2">
                      <div className="flex items-center gap-2">
                        <Switch
                          checked={area.is_active}
                          disabled={
                            !access.can("focus_areas.deactivate") ||
                            statusMutation.isPending
                          }
                          onCheckedChange={(active) =>
                            statusMutation.mutate({ id: area.id, active })
                          }
                          aria-label={`${area.is_active ? "Deactivate" : "Activate"} ${area.name}`}
                        />
                        <StatusBadge>
                          {area.is_active ? "Active" : "Inactive"}
                        </StatusBadge>
                      </div>
                    </TableCell>
                    <TableCell mobile="action" className="px-3 py-2">
                      <CatalogRowActions
                        name={area.name}
                        singular="Focus area"
                        editHref={`/dashboard/focus-areas/${area.id}/edit`}
                        canEdit={access.can("focus_areas.update")}
                        canDelete={access.can("focus_areas.delete")}
                        onDelete={async () => {
                          await deleteOpportunityCatalogRecord(
                            "focus-areas",
                            area.id
                          )
                          await queryClient.invalidateQueries({
                            queryKey: opportunityCatalogKeys.all("focus-areas"),
                          })
                        }}
                      />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>

            <DataTablePagination
              page={Math.min(page, totalPages)}
              pageSize={query.data.meta.page_size}
              totalItems={query.data.meta.total_items}
              onPageChange={setPage}
            />
          </TableFrame>
        )}
      </main>
    </CatalogBulkProvider>
  )
}

export function FocusAreasPage() {
  return (
    <PermissionGate permissions="focus_areas.read">
      <Content />
    </PermissionGate>
  )
}
