"use client"
import { StatusBadge } from "@/components/ui/status-badge"
import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import {
  CatalogStatusFilter,
  type CatalogStatus,
} from "@/features/catalog-management/components/catalog-status-filter"
import { SortableTableHead } from "@/components/ui/table-sort"
import { nextSortDirection, type SortDirection } from "@/lib/table-sort"

import { useMemo, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import Link from "next/link"
import { Folder, Plus, Search } from "lucide-react"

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
import {
  deleteResourceCategory,
  updateResourceCategoryStatus,
} from "@/features/resource-categories/api/resource-categories-api"
import { resourceCategoryKeys } from "@/features/resource-categories/api/query-keys"
import { useResourceCategories } from "@/features/resource-categories/hooks/use-resource-categories"

import { CatalogRowActions } from "@/features/catalog-management/components/catalog-row-actions"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"

import {
  CatalogBulkProvider,
  CatalogBulkActions,
  BulkSelectAll,
  BulkSelectRow,
} from "@/features/catalog-management/components/catalog-bulk-actions"

type StatusFilter = "ALL" | "ACTIVE" | "INACTIVE"

export function ResourceCategoriesPage() {
  const access = usePermissions()
  const queryClient = useQueryClient()
  const categoriesQuery = useResourceCategories()
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState<StatusFilter>("ALL")
  const [page, setPage] = useState(1)
  const [sortOrder, setSortOrder] = useState<SortDirection>("asc")
  const pageSize = 10
  const categories = useMemo(
    () => categoriesQuery.data ?? [],
    [categoriesQuery.data]
  )

  const statusMutation = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      updateResourceCategoryStatus(id, active),
    onSuccess: async (_, variables) => {
      toast.success(
        variables.active
          ? "Resource category activated."
          : "Resource category deactivated."
      )
      await queryClient.invalidateQueries({
        queryKey: resourceCategoryKeys.all,
      })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not update category status."
      ),
  })

  const filtered = useMemo(
    () =>
      categories
        .filter((category) => {
          const matchesSearch = `${category.name} ${category.description ?? ""}`
            .toLowerCase()
            .includes(search.trim().toLowerCase())
          const matchesStatus =
            status === "ALL" || (status === "ACTIVE") === category.is_active
          return matchesSearch && matchesStatus
        })
        .sort(
          (a, b) =>
            a.name.localeCompare(b.name) * (sortOrder === "asc" ? 1 : -1)
        ),
    [categories, search, status, sortOrder]
  )
  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize))
  const currentPage = Math.min(page, pageCount)
  const visible = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  const hasFilters = Boolean(search.trim() || status !== "ALL")
  const showEmptyCreate =
    categoriesQuery.isSuccess && filtered.length === 0 && !hasFilters
  return (
    <CatalogBulkProvider
      records={visible}
      scope={JSON.stringify([currentPage, search, status, sortOrder])}
      disabled={categoriesQuery.isFetching}
      onDelete={
        access.can("resource_categories.delete")
          ? deleteResourceCategory
          : undefined
      }
      onDeactivate={
        access.can("resource_categories.deactivate")
          ? (id) => updateResourceCategoryStatus(id, false)
          : undefined
      }
      onReactivate={
        access.can("resource_categories.deactivate")
          ? (id) => updateResourceCategoryStatus(id, true)
          : undefined
      }
      onComplete={() =>
        queryClient.invalidateQueries({ queryKey: resourceCategoryKeys.all })
      }
    >
      <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
        <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
          <div>
            <PageTitle icon={Folder}>Resource Category Management</PageTitle>
            <p className="mt-1 text-sm text-muted-foreground">
              Organize the categories used to classify volunteer resources.
            </p>
          </div>
        </div>

        <div className="mb-4 flex flex-wrap items-center gap-3">
          <div className="contents">
            <div className="relative w-full sm:w-[280px]">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value)
                  setPage(1)
                }}
                placeholder="Search resource categories"
                aria-label="Search resource categories"
                className="bg-card pl-9"
              />
            </div>
            <div>
              <CatalogStatusFilter
                value={status.toLowerCase() as CatalogStatus}
                onChange={(value) => {
                  setStatus(value.toUpperCase() as StatusFilter)
                  setPage(1)
                }}
              />
            </div>
          </div>
          <div className="ml-auto flex max-w-full flex-wrap items-center justify-end gap-2">
            <CatalogBulkActions />{" "}
            {!showEmptyCreate && access.can("resource_categories.create") && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/resource-categories/new" />}
                className="gap-2"
              >
                <Plus className="size-4" /> Add Resource Category
              </Button>
            )}
          </div>
        </div>

        {categoriesQuery.isError ? (
          <div
            role="alert"
            className="mb-4 rounded-md border border-destructive/30 bg-card px-4 py-3 text-sm"
          >
            <span>Resource categories could not be loaded.</span>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => void categoriesQuery.refetch()}
              className="ml-2 h-auto p-0"
            >
              Retry
            </Button>
          </div>
        ) : null}

        {categoriesQuery.isPending ? (
          <div
            role="status"
            aria-label="Loading resource categories"
            className="overflow-hidden rounded-lg border border-border bg-card"
          >
            <div className="grid grid-cols-4 gap-4 border-b border-border bg-muted/60 px-4 py-3">
              {Array.from({ length: 4 }, (_, index) => (
                <Skeleton key={index} className="h-4" />
              ))}
            </div>
            <div className="divide-y divide-border">
              {Array.from({ length: 6 }, (_, row) => (
                <div
                  key={row}
                  className="grid grid-cols-4 items-center gap-4 px-4 py-4"
                >
                  {Array.from({ length: 4 }, (_, column) => (
                    <Skeleton
                      key={column}
                      className={column === 0 ? "h-4 w-8" : "h-4 w-full"}
                    />
                  ))}
                </div>
              ))}
            </div>
          </div>
        ) : categoriesQuery.isError &&
          filtered.length === 0 ? null : filtered.length === 0 ? (
          <ListEmptyState
            icon={Folder}
            title={"No resource categories yet"}
            description={
              "Resource categories will appear here once they have been added."
            }
            filtered={hasFilters}
            onReset={() => {
              setSearch("")
              setStatus("ALL")
              setPage(1)
            }}
            createAction={
              access.can("resource_categories.create") && (
                <Button
                  nativeButton={false}
                  render={<Link href="/dashboard/resource-categories/new" />}
                  className="gap-2"
                >
                  <Plus className="size-4" /> Add Resource Category
                </Button>
              )
            }
          />
        ) : (
          <div className="overflow-hidden rounded-lg border border-border bg-card">
            <div className="overflow-x-auto">
              <Table className="w-full min-w-[760px] table-fixed border-collapse text-left text-sm">
                <colgroup>
                  <col className="w-[29%]" />
                  <col className="w-[40%]" />
                  <col className="w-[25%]" />
                  <col className="w-[6%]" />
                </colgroup>
                <TableHeader className="bg-muted/60 text-xs font-medium text-muted-foreground">
                  <TableRow>
                    <SortableTableHead
                      className="px-4 py-2"
                      label="Resource Category Name"
                      direction={sortOrder}
                      onSort={() => {
                        setSortOrder(nextSortDirection(sortOrder))
                        setPage(1)
                      }}
                      selection={<BulkSelectAll />}
                    />
                    <TableHead className="px-4 py-2">Description</TableHead>
                    <TableHead className="px-4 py-2">Status</TableHead>
                    <TableHead className="px-2 py-2">
                      <span className="sr-only">Actions</span>
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody className="divide-y divide-border">
                  {visible.map((category) => (
                    <TableRow key={category.id} className="hover:bg-muted/30">
                      <TableCell
                        className="truncate px-4 py-2 font-medium"
                        title={category.name}
                      >
                        <BulkSelectRow id={category.id} name={category.name}>
                          {category.name}
                        </BulkSelectRow>
                      </TableCell>
                      <TableCell
                        className="truncate px-4 py-2 text-muted-foreground"
                        title={category.description ?? "No description"}
                      >
                        {category.description || (
                          <span className="italic">No description</span>
                        )}
                      </TableCell>
                      <TableCell className="px-4 py-2">
                        <div className="flex items-center gap-2">
                          <Switch
                            checked={category.is_active}
                            onCheckedChange={(active) =>
                              statusMutation.mutate({ id: category.id, active })
                            }
                            disabled={statusMutation.isPending}
                            aria-label={`${category.is_active ? "Deactivate" : "Activate"} ${category.name}`}
                          />
                          <StatusBadge>
                            {category.is_active ? "Active" : "Inactive"}
                          </StatusBadge>
                        </div>
                      </TableCell>
                      <TableCell className="px-2 py-2">
                        <CatalogRowActions
                          name={category.name}
                          singular="Resource category"
                          editHref={`/dashboard/resource-categories/${category.id}/edit`}
                          canEdit={access.can("resource_categories.update")}
                          canDelete={access.can("resource_categories.delete")}
                          onDelete={async () => {
                            await deleteResourceCategory(category.id)
                            await queryClient.invalidateQueries({
                              queryKey: resourceCategoryKeys.all,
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
              page={currentPage}
              pageSize={pageSize}
              totalItems={filtered.length}
              onPageChange={setPage}
            />
          </div>
        )}
      </main>
    </CatalogBulkProvider>
  )
}
