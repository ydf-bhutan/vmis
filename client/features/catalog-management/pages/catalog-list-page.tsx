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
import {
  BadgeCheck,
  BriefcaseBusiness,
  Plus,
  Search,
  Shapes,
} from "lucide-react"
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
  catalogKeys,
  deleteCatalogRecord,
  setCatalogStatus,
  type CatalogFilters,
} from "../api/catalog-api"
import { useCatalog, useDebouncedSearch } from "../hooks/use-catalog"
import {
  catalogConfig,
  type CatalogKind,
  type CatalogRecord,
} from "../types/catalog"

import { CatalogRowActions } from "../components/catalog-row-actions"

import {
  CatalogBulkProvider,
  CatalogBulkActions,
  BulkSelectAll,
  BulkSelectRow,
} from "@/features/catalog-management/components/catalog-bulk-actions"

function Content({ kind }: { kind: CatalogKind }) {
  const config = catalogConfig[kind]
  const Icon =
    kind === "event-types"
      ? Shapes
      : kind === "occupations"
        ? BriefcaseBusiness
        : BadgeCheck
  const access = usePermissions()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState<CatalogFilters["status"]>("all")
  const [page, setPage] = useState(1)
  const [sortOrder, setSortOrder] = useState<SortDirection>("asc")
  const debouncedSearch = useDebouncedSearch(search.trim())
  const query = useCatalog(kind, {
    page,
    search: debouncedSearch,
    status,
    sort_order: sortOrder,
  })
  const hasFilters = Boolean(search.trim() || status !== "all" || page > 1)
  const showEmptyCreate =
    query.isSuccess && !query.data.data.length && !hasFilters
  const totalPages = Math.max(1, query.data?.meta.total_pages ?? 1)
  if (query.data && page > totalPages) setPage(totalPages)

  const invalidate = () =>
    queryClient.invalidateQueries({ queryKey: catalogKeys.all(kind) })
  const statusMutation = useMutation({
    mutationFn: ({
      record,
      active,
    }: {
      record: CatalogRecord
      active: boolean
    }) => setCatalogStatus(kind, record.id, active),
    onSuccess: async (record) => {
      toast.success(
        `${config.singular} ${record.is_active ? "activated" : "deactivated"}.`
      )
      await invalidate()
    },
    onError: (error) => toast.error(error.message),
  })
  const canEdit = access.can(`${config.permission}.update`)
  const canStatus = access.can(`${config.permission}.deactivate`)
  const busy = statusMutation.isPending

  return (
    <CatalogBulkProvider
      records={query.data?.data ?? []}
      scope={JSON.stringify([kind, page, search, status, sortOrder])}
      disabled={query.isFetching || search.trim() !== debouncedSearch}
      onDelete={
        access.can(`${config.permission}.delete`)
          ? (id) => deleteCatalogRecord(kind, id)
          : undefined
      }
      onDeactivate={
        canStatus ? (id) => setCatalogStatus(kind, id, false) : undefined
      }
      onReactivate={
        canStatus ? (id) => setCatalogStatus(kind, id, true) : undefined
      }
      onComplete={invalidate}
    >
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
        <PageTitle icon={Icon}>{config.title}</PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          {config.description}
        </p>
        <div className="mt-7 mb-4 flex flex-wrap items-center gap-3">
          <div className="relative w-full sm:w-[280px]">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              maxLength={255}
              onChange={(event) => {
                setSearch(event.target.value)
                setPage(1)
              }}
              aria-label={`Search ${config.plural}`}
              placeholder={`Search ${config.plural}`}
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
            {!showEmptyCreate && access.can(`${config.permission}.create`) && (
              <Button
                nativeButton={false}
                render={<Link href={`/dashboard/${kind}/new`} />}
              >
                <Plus className="size-4" />
                Add {config.singular}
              </Button>
            )}
          </div>
        </div>
        {query.isError ? (
          <div role="alert" className="rounded-lg border bg-card p-5">
            <p>{query.error.message || `Could not load ${config.plural}.`}</p>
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
            aria-label={`Loading ${config.plural}`}
            className="space-y-4 rounded-lg border bg-card p-5"
          >
            {Array.from({ length: 6 }, (_, index) => (
              <Skeleton key={index} className="h-6 w-full" />
            ))}
          </div>
        ) : query.data.data.length === 0 ? (
          <ListEmptyState
            icon={Icon}
            title={`No ${config.plural} yet`}
            description={`No ${config.plural} have been added yet.`}
            filtered={hasFilters}
            onReset={() => {
              setSearch("")
              setStatus("all")
              setPage(1)
            }}
            createAction={
              access.can(`${config.permission}.create`) && (
                <Button
                  nativeButton={false}
                  render={<Link href={`/dashboard/${kind}/new`} />}
                >
                  <Plus className="size-4" />
                  Add {config.singular}
                </Button>
              )
            }
          />
        ) : (
          <div className="min-w-0 overflow-hidden rounded-lg border bg-card">
            <Table className="min-w-[760px] table-fixed text-sm">
              <TableHeader>
                <TableRow>
                  {(canStatus || access.can(`${config.permission}.delete`)) && (
                    <TableHead className="w-12 pl-4">
                      <BulkSelectAll />
                    </TableHead>
                  )}
                  <SortableTableHead
                    className="w-[34%]"
                    label={`${config.singular} Name`}
                    direction={sortOrder}
                    onSort={() => {
                      setSortOrder(nextSortDirection(sortOrder))
                      setPage(1)
                    }}
                  />
                  <TableHead>Description</TableHead>
                  <TableHead className="w-40">Status</TableHead>
                  <TableHead className="w-20">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.data.map((record) => (
                  <TableRow key={record.id}>
                    {(canStatus ||
                      access.can(`${config.permission}.delete`)) && (
                      <TableCell className="pl-4">
                        <BulkSelectRow id={record.id} name={record.name} />
                      </TableCell>
                    )}
                    <TableCell
                      className="truncate font-medium"
                      title={record.name}
                    >
                      {record.name}
                    </TableCell>
                    <TableCell
                      className="truncate text-muted-foreground"
                      title={record.description ?? undefined}
                    >
                      {record.description || (
                        <span className="italic">No description</span>
                      )}
                    </TableCell>
                    <TableCell>
                      <div className="flex items-center gap-2">
                        <Switch
                          checked={record.is_active}
                          disabled={!canStatus || busy}
                          onCheckedChange={(active) =>
                            statusMutation.mutate({ record, active })
                          }
                          aria-label={`${record.is_active ? "Deactivate" : "Activate"} ${record.name}`}
                        />
                        <StatusBadge>
                          {record.is_active ? "Active" : "Inactive"}
                        </StatusBadge>
                      </div>
                    </TableCell>
                    <TableCell>
                      <CatalogRowActions
                        name={record.name}
                        singular={config.singular}
                        editHref={`/dashboard/${kind}/${record.id}/edit`}
                        canEdit={canEdit}
                        canDelete={access.can(`${config.permission}.delete`)}
                        onDelete={async () => {
                          await deleteCatalogRecord(kind, record.id)
                          await invalidate()
                        }}
                      />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <DataTablePagination
              page={Math.min(page, totalPages)}
              pageSize={10}
              totalItems={query.data.meta.total_items}
              onPageChange={setPage}
            />
          </div>
        )}
      </main>
    </CatalogBulkProvider>
  )
}

export function CatalogListPage({ kind }: { kind: CatalogKind }) {
  return (
    <PermissionGate permissions={`${catalogConfig[kind].permission}.read`}>
      <Content key={kind} kind={kind} />
    </PermissionGate>
  )
}
