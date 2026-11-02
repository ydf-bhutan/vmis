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
import Link from "next/link"
import { toast } from "sonner"
import { Building2, Plus, Search } from "lucide-react"

import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { Skeleton } from "@/components/ui/skeleton"
import { DataTablePagination } from "@/components/ui/data-table-pagination"

import { useOrganizationTypesQuery } from "@/features/organization-types/hooks/use-organization-types"
import {
  updateOrganizationTypeStatus,
  deleteOrganizationType,
  importBrowserOrganizationTypes,
} from "@/features/organization-types/api/organization-types-api"

import { CatalogRowActions } from "@/features/catalog-management/components/catalog-row-actions"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"

import {
  CatalogBulkProvider,
  CatalogBulkActions,
  BulkSelectAll,
  BulkSelectRow,
} from "@/features/catalog-management/components/catalog-bulk-actions"

import { useQueryClient } from "@tanstack/react-query"

type Sort = "NUMBER" | "NAME"

export function OrganizationTypesPage() {
  const access = usePermissions()
  const queryClient = useQueryClient()
  const organizationTypesQuery = useOrganizationTypesQuery()
  const organizationTypes = useMemo(
    () =>
      organizationTypesQuery.data ??
      (organizationTypesQuery.isPending ? null : []),
    [organizationTypesQuery.data, organizationTypesQuery.isPending]
  )
  const [search, setSearch] = useState("")
  const [sort, setSort] = useState<Sort>("NUMBER")
  const [sortOrder, setSortOrder] = useState<SortDirection>("asc")
  const [range, setRange] = useState("ALL")
  const [page, setPage] = useState(1)
  const [importing, setImporting] = useState(false)
  const filtered = useMemo(
    () =>
      (organizationTypes ?? [])
        .filter((organizationType) => {
          return (
            `${organizationType.number} ${organizationType.name} ${organizationType.description}`
              .toLowerCase()
              .includes(search.trim().toLowerCase()) &&
            (range === "ALL" ||
              (range === "ACTIVE"
                ? organizationType.active
                : !organizationType.active))
          )
        })
        .sort(
          (a, b) =>
            (sort === "NAME"
              ? a.name.localeCompare(b.name)
              : a.number - b.number) * (sortOrder === "asc" ? 1 : -1)
        ),
    [organizationTypes, search, sort, range, sortOrder]
  )
  const pageSize = 10
  const currentPage = Math.min(
    page,
    Math.max(1, Math.ceil(filtered.length / pageSize))
  )
  const visible = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  const hasFilters = Boolean(search.trim() || range !== "ALL")
  const showEmptyCreate =
    organizationTypesQuery.isSuccess && filtered.length === 0 && !hasFilters
  return (
    <CatalogBulkProvider
      records={visible.map((row) => ({ ...row, is_active: row.active }))}
      scope={JSON.stringify([currentPage, search, sort, range, sortOrder])}
      disabled={organizationTypes === null}
      onDelete={
        access.can("organizations.types.delete")
          ? deleteOrganizationType
          : undefined
      }
      onDeactivate={
        access.can("organizations.types.manage")
          ? (id) => updateOrganizationTypeStatus(id, false)
          : undefined
      }
      onReactivate={
        access.can("organizations.types.manage")
          ? (id) => updateOrganizationTypeStatus(id, true)
          : undefined
      }
      onComplete={() =>
        queryClient.invalidateQueries({ queryKey: ["organization-types"] })
      }
    >
      <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
        <div className="mb-6 flex flex-wrap justify-between">
          <div>
            <PageTitle icon={Building2}>
              Organization / Institution Type
            </PageTitle>
            <p className="mt-1 text-sm text-muted-foreground">
              Manage the types used to classify Organizations / Institutions in
              VMIS.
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
                placeholder="Search types"
                aria-label="Search organization / institution types"
                className="bg-card pl-9"
              />
            </div>
            <CatalogStatusFilter
              value={range.toLowerCase() as CatalogStatus}
              onChange={(value) => {
                setRange(value.toUpperCase())
                setPage(1)
              }}
            />
          </div>
          <div className="ml-auto flex max-w-full flex-wrap items-center justify-end gap-2">
            <CatalogBulkActions />
            <Button
              variant="outline"
              disabled={importing}
              onClick={async () => {
                setImporting(true)
                try {
                  toast.success(
                    `Imported ${await importBrowserOrganizationTypes()} browser records.`
                  )
                } catch (cause) {
                  toast.error(
                    cause instanceof Error ? cause.message : "Import failed."
                  )
                } finally {
                  setImporting(false)
                }
              }}
            >
              Import browser records
            </Button>
            {!showEmptyCreate && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/organization-types/new" />}
                className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
              >
                <Plus className="size-4" />
                Add Type
              </Button>
            )}
          </div>
        </div>
        {organizationTypesQuery.isError && !organizationTypes?.length ? (
          <div
            role="alert"
            className="rounded-lg border border-border bg-card p-5"
          >
            <p>Organization / Institution types could not be loaded.</p>
            <Button
              variant="outline"
              className="mt-3"
              onClick={() => void organizationTypesQuery.refetch()}
            >
              Retry
            </Button>
          </div>
        ) : organizationTypes === null ? (
          <div
            role="status"
            aria-label="Loading organization / institution types"
            className="space-y-3 rounded-lg border border-border bg-card p-4"
          >
            {Array.from({ length: 7 }, (_, index) => (
              <Skeleton key={index} className="h-7 w-full" />
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <ListEmptyState
            icon={Building2}
            title={"No organization / institution types yet"}
            description={
              "Organization / Institution types will appear here once they have been added."
            }
            filtered={hasFilters}
            onReset={() => {
              setSearch("")
              setRange("ALL")
              setPage(1)
            }}
            createAction={
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/organization-types/new" />}
                className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
              >
                <Plus className="size-4" />
                Add Type
              </Button>
            }
          />
        ) : (
          <div className="overflow-hidden rounded-lg border border-border bg-card">
            <div className="overflow-x-auto">
              <Table className="w-full min-w-[800px] table-fixed border-collapse text-left text-sm">
                <colgroup>
                  <col className="w-[10%]" />
                  <col className="w-[25%]" />
                  <col className="w-[40%]" />
                  <col className="w-[18%]" />
                  <col className="w-[7%]" />
                </colgroup>
                <TableHeader className="border-b border-border bg-background text-xs font-medium text-muted-foreground">
                  <TableRow>
                    <SortableTableHead
                      className="w-24 px-3 py-2"
                      label="No"
                      direction={sort === "NUMBER" ? sortOrder : undefined}
                      onSort={() => {
                        setSortOrder(
                          sort === "NUMBER"
                            ? nextSortDirection(sortOrder)
                            : "asc"
                        )
                        setSort("NUMBER")
                        setPage(1)
                      }}
                      selection={<BulkSelectAll />}
                    />
                    <SortableTableHead
                      className="w-[25%] px-3 py-2"
                      label="Type Name"
                      direction={sort === "NAME" ? sortOrder : undefined}
                      onSort={() => {
                        setSortOrder(
                          sort === "NAME" ? nextSortDirection(sortOrder) : "asc"
                        )
                        setSort("NAME")
                        setPage(1)
                      }}
                    />
                    <TableHead className="px-3 py-2">Description</TableHead>
                    <TableHead className="px-3 py-2">Status</TableHead>
                    <TableHead className="px-3 py-2">
                      <span className="sr-only">Actions</span>
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody className="divide-y divide-border">
                  {visible.map((organizationType) => (
                    <TableRow
                      key={organizationType.id}
                      className="hover:bg-muted"
                    >
                      <TableCell className="px-3 py-2">
                        <BulkSelectRow
                          id={organizationType.id}
                          name={organizationType.name}
                        >
                          {organizationType.number}
                        </BulkSelectRow>
                      </TableCell>
                      <TableCell className="px-3 py-2">
                        <Link
                          href={`/dashboard/organization-types/${organizationType.id}/edit`}
                          className="hover:underline"
                        >
                          {organizationType.name}
                        </Link>
                      </TableCell>
                      <TableCell
                        className="truncate px-3 py-2 text-sm"
                        title={organizationType.description}
                      >
                        {organizationType.description}
                      </TableCell>
                      <TableCell className="px-3 py-2">
                        <div className="flex items-center gap-2 whitespace-nowrap">
                          <Switch
                            checked={organizationType.active}
                            aria-label={`${organizationType.active ? "Deactivate" : "Activate"} ${organizationType.name}`}
                            onCheckedChange={async (active) => {
                              try {
                                await updateOrganizationTypeStatus(
                                  organizationType.id,
                                  active
                                )
                              } catch {
                                toast.error("Unable to save the status change.")
                              }
                            }}
                          />
                          <StatusBadge>
                            {organizationType.active ? "Active" : "Inactive"}
                          </StatusBadge>
                        </div>
                      </TableCell>
                      <TableCell className="px-3 py-2">
                        <CatalogRowActions
                          name={organizationType.name}
                          singular="Organization / Institution type"
                          editHref={`/dashboard/organization-types/${organizationType.id}/edit`}
                          canEdit={access.can("organizations.types.manage")}
                          canDelete={access.can("organizations.types.delete")}
                          onDelete={async () => {
                            await deleteOrganizationType(organizationType.id)
                            await queryClient.invalidateQueries({
                              queryKey: ["organization-types"],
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
        <p className="mt-3 text-xs text-muted-foreground">
          Active types are available when registering an Organization /
          Institution.
        </p>
      </main>
    </CatalogBulkProvider>
  )
}
