"use client"
import { StatusBadge } from "@/components/ui/status-badge"
import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { CatalogStatusFilter } from "@/features/catalog-management/components/catalog-status-filter"
import { SortableTableHead } from "@/components/ui/table-sort"
import { nextSortDirection, type SortDirection } from "@/lib/table-sort"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Heart, Plus, Search } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"

import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import {
  Table,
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
  const query = useOpportunityCatalog("gnh-pillars", {
    page,
    search: debouncedSearch,
    status,
    sort_by: "name",
    sort_order: sortOrder,
  })
  const statusMutation = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      setOpportunityCatalogStatus("gnh-pillars", id, active),
    onSuccess: async (record) => {
      toast.success(
        `GNH pillar ${record.is_active ? "activated" : "deactivated"}.`
      )
      await queryClient.invalidateQueries({
        queryKey: opportunityCatalogKeys.all("gnh-pillars"),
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
        access.can("gnh_pillars.delete")
          ? (id) => deleteOpportunityCatalogRecord("gnh-pillars", id)
          : undefined
      }
      onDeactivate={
        access.can("gnh_pillars.deactivate")
          ? (id) => setOpportunityCatalogStatus("gnh-pillars", id, false)
          : undefined
      }
      onReactivate={
        access.can("gnh_pillars.deactivate")
          ? (id) => setOpportunityCatalogStatus("gnh-pillars", id, true)
          : undefined
      }
      onComplete={() =>
        queryClient.invalidateQueries({
          queryKey: opportunityCatalogKeys.all("gnh-pillars"),
        })
      }
    >
      <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
        <div className="mb-6 flex flex-wrap justify-between gap-4">
          <div>
            <PageTitle icon={Heart}>GNH Pillars</PageTitle>
            <p className="mt-1 text-sm text-muted-foreground">
              Manage the Gross National Happiness pillars used for volunteer
              opportunities.
            </p>
          </div>
        </div>
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <div className="relative w-full sm:w-[280px]">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              maxLength={255}
              onChange={(event) => {
                setSearch(event.target.value)
                setPage(1)
              }}
              placeholder="Search GNH pillars"
              aria-label="Search GNH pillars"
              className="bg-card pl-9"
            />
          </div>
          <CatalogStatusFilter
            value={status}
            onChange={(value) => {
              setStatus(value)
              setPage(1)
            }}
          />
          <div className="ml-auto flex max-w-full flex-wrap items-center justify-end gap-2">
            <CatalogBulkActions />{" "}
            {!showEmptyCreate && access.can("gnh_pillars.create") && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/gnh-pillars/new" />}
                className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
              >
                <Plus className="size-4" />
                Add GNH Pillar
              </Button>
            )}
          </div>
        </div>
        {query.isError ? (
          <div role="alert" className="rounded-lg border bg-card p-5">
            <p>{query.error.message || "Could not load GNH pillars."}</p>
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
            aria-label="Loading GNH pillars"
            className="space-y-3 rounded-lg border bg-card p-4"
          >
            {Array.from({ length: 7 }, (_, index) => (
              <Skeleton key={index} className="h-7 w-full" />
            ))}
          </div>
        ) : query.data.data.length === 0 ? (
          <ListEmptyState
            icon={Heart}
            title={"No GNH pillars yet"}
            description={
              "GNH pillars will appear here once they have been added."
            }
            filtered={hasFilters}
            onReset={() => {
              setSearch("")
              setStatus("all")
              setPage(1)
            }}
            createAction={
              access.can("gnh_pillars.create") && (
                <Button
                  nativeButton={false}
                  render={<Link href="/dashboard/gnh-pillars/new" />}
                  className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
                >
                  <Plus className="size-4" />
                  Add GNH Pillar
                </Button>
              )
            }
          />
        ) : (
          <div className="overflow-hidden rounded-lg border border-border bg-card">
            <div className="overflow-x-auto">
              <Table className="w-full min-w-[900px] border-collapse text-left text-sm">
                <TableHeader>
                  <TableRow>
                    <SortableTableHead
                      className="w-[35%] px-3 py-2"
                      label="GNH Pillar Name"
                      direction={sortOrder}
                      onSort={() => {
                        setSortOrder(nextSortDirection(sortOrder))
                        setPage(1)
                      }}
                      selection={<BulkSelectAll />}
                    />
                    <TableHead className="px-3 py-2">GNH Description</TableHead>
                    <TableHead className="w-36 px-3 py-2">Status</TableHead>
                    <TableHead className="w-20 px-3 py-2">Action</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {query.data.data.map((pillar) => (
                    <TableRow key={pillar.id}>
                      <TableCell className="px-3 py-2 font-medium">
                        <BulkSelectRow id={pillar.id} name={pillar.name}>
                          <Link
                            href={`/dashboard/gnh-pillars/${pillar.id}/edit`}
                            className="hover:text-primary-text"
                          >
                            {pillar.name}
                          </Link>
                        </BulkSelectRow>
                      </TableCell>
                      <TableCell className="px-3 py-2">
                        {pillar.description || (
                          <span className="text-muted-foreground italic">
                            No description
                          </span>
                        )}
                      </TableCell>
                      <TableCell className="px-3 py-2">
                        <div className="flex items-center gap-2">
                          <Switch
                            checked={pillar.is_active}
                            disabled={
                              !access.can("gnh_pillars.deactivate") ||
                              statusMutation.isPending
                            }
                            onCheckedChange={(active) =>
                              statusMutation.mutate({ id: pillar.id, active })
                            }
                            aria-label={`${pillar.is_active ? "Deactivate" : "Activate"} ${pillar.name}`}
                          />
                          <StatusBadge>
                            {pillar.is_active ? "Active" : "Inactive"}
                          </StatusBadge>
                        </div>
                      </TableCell>
                      <TableCell className="px-3 py-2">
                        <CatalogRowActions
                          name={pillar.name}
                          singular="GNH pillar"
                          editHref={`/dashboard/gnh-pillars/${pillar.id}/edit`}
                          canEdit={access.can("gnh_pillars.update")}
                          canDelete={access.can("gnh_pillars.delete")}
                          onDelete={async () => {
                            await deleteOpportunityCatalogRecord(
                              "gnh-pillars",
                              pillar.id
                            )
                            await queryClient.invalidateQueries({
                              queryKey:
                                opportunityCatalogKeys.all("gnh-pillars"),
                            })
                          }}
                        />
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
            <DataTablePagination
              page={Math.min(page, totalPages)}
              pageSize={query.data.meta.page_size}
              totalItems={query.data.meta.total_items}
              onPageChange={setPage}
            />
          </div>
        )}
      </main>
    </CatalogBulkProvider>
  )
}

export function GnhPillarsPage() {
  return (
    <PermissionGate permissions="gnh_pillars.read">
      <Content />
    </PermissionGate>
  )
}
