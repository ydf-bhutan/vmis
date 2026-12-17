"use client"
import { ListToolbar } from "@/components/list-toolbar"
import { SearchField } from "@/components/search-field"
import { StatusBadge } from "@/components/ui/status-badge"
import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { nextSortDirection, type SortDirection } from "@/lib/table-sort"
import { SortableTableHead } from "@/components/ui/table-sort"
import { CatalogStatusFilter } from "@/features/catalog-management/components/catalog-status-filter"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  EllipsisVertical,
  Pencil,
  Plus,
  SlidersHorizontal,
  Trash2,
  Trophy,
} from "lucide-react"
import { toast } from "sonner"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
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
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { Choice } from "@/features/locations/components/management-controls"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { deleteBadgeRule, setBadgeStatus } from "../api/badges-api"
import { ArtworkThumbnail } from "../components/artwork-thumbnail"
import {
  badgeKeys,
  useBadgeArtwork,
  useBadgeOptions,
  useBadgeRules,
} from "../hooks/use-badges"
import {
  badgeLabels,
  thresholdLabel,
  type BadgeFilters,
  type BadgeRule,
} from "../types/badge-rule"

import {
  CatalogBulkProvider,
  CatalogBulkActions,
  BulkSelectionHead,
  BulkSelectionCell,
} from "@/features/catalog-management/components/catalog-bulk-actions"

function BadgeRuleName({ record }: { record: BadgeRule }) {
  const artwork = useBadgeArtwork(record.id, record.badge_file_id)

  return (
    <div className="flex min-w-0 items-center gap-2.5">
      <ArtworkThumbnail src={artwork.data} />
      <span className="min-w-0 truncate">{record.name}</span>
    </div>
  )
}

function Content() {
  const access = usePermissions(),
    queryClient = useQueryClient()
  const [search, setSearch] = useState("")
  const debounced = useDebouncedSearch(search.trim())
  const [page, setPage] = useState(1)
  const [filters, setFilters] = useState<Omit<BadgeFilters, "page" | "search">>(
    { status: "all", recipient: "all", measurement: "all", method: "all" }
  )
  const [sortOrder, setSortOrder] = useState<SortDirection>("asc")
  const [expanded, setExpanded] = useState(false)
  const [deleting, setDeleting] = useState<BadgeRule | null>(null)
  const query = useBadgeRules({
      ...filters,
      page,
      search: debounced,
      sort_order: sortOrder,
    }),
    options = useBadgeOptions()
  const pages = Math.max(1, query.data?.meta.total_pages ?? 1)
  if (query.data && page > pages) setPage(pages)
  const invalidate = () =>
    queryClient.invalidateQueries({ queryKey: badgeKeys.all })
  const status = useMutation({
    mutationFn: ({ record, active }: { record: BadgeRule; active: boolean }) =>
      setBadgeStatus(record.id, active),
    onSuccess: async (record) => {
      toast.success(`Rule ${record.is_active ? "activated" : "deactivated"}.`)
      await invalidate()
    },
    onError: (error) => toast.error(error.message),
  })
  const remove = useMutation({
    mutationFn: deleteBadgeRule,
    onSuccess: async () => {
      setDeleting(null)
      toast.success("Badge rule deleted.")
      await invalidate()
    },
    onError: (error) => toast.error(error.message),
  })
  const busy = status.isPending || remove.isPending
  const canEdit = access.can("badge_rules.update"),
    canDelete = access.can("badge_rules.delete")
  function filter(key: keyof typeof filters, value: string) {
    setFilters({ ...filters, [key]: value })
    setPage(1)
  }
  const count = [filters.recipient, filters.measurement, filters.method].filter(
    (value) => value !== "all"
  ).length
  const hasFilters = Boolean(
    search.trim() || filters.status !== "all" || count > 0 || page > 1
  )
  const showEmptyCreate =
    query.isSuccess && !query.data.data.length && !hasFilters
  return (
    <CatalogBulkProvider
      records={query.data?.data ?? []}
      scope={JSON.stringify([page, search, filters, sortOrder])}
      disabled={query.isFetching || search.trim() !== debounced}
      onDelete={canDelete ? deleteBadgeRule : undefined}
      onDeactivate={
        access.can("badge_rules.deactivate")
          ? (id) => setBadgeStatus(id, false)
          : undefined
      }
      onReactivate={
        access.can("badge_rules.deactivate")
          ? (id) => setBadgeStatus(id, true)
          : undefined
      }
      onComplete={invalidate}
    >
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
        <PageTitle icon={Trophy}>Badge and Milestone Rule Management</PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Create and manage recognition rules for volunteer or coordinator
          milestones.
        </p>
        <ListToolbar
          onRefresh={() => void query.refetch()}
          refreshing={query.isFetching}
          className="mt-7 mb-4"
          activeCount={count + Number(filters.status !== "all")}
          secondaryActions={<CatalogBulkActions />}
          actions={
            !showEmptyCreate &&
            access.can("badge_rules.create") && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/badge-rules/new" />}
                variant="default"
              >
                <Plus className="size-4" />
                Add Rule
              </Button>
            )
          }
          primaryControl={
            <SearchField
              label="Search rules"
              value={search}
              maxLength={255}
              onChange={(next) => {
                setSearch(next)
                setPage(1)
              }}
            />
          }
          details={
            expanded && (
              <div
                id="badge-filters"
                className="space-y-4 py-2 @min-3xl/list-toolbar:rounded-lg @min-3xl/list-toolbar:border @min-3xl/list-toolbar:bg-card @min-3xl/list-toolbar:p-4"
              >
                {options.isError ? (
                  <div role="alert" className="text-sm">
                    {options.error.message}
                    <Button
                      variant="ghost"
                      onClick={() => void options.refetch()}
                    >
                      Retry filters
                    </Button>
                  </div>
                ) : (
                  <div className="grid gap-4 @min-sm/list-toolbar:grid-cols-2 @min-4xl/list-toolbar:grid-cols-4">
                    <Choice
                      label="Recipient"
                      value={filters.recipient}
                      onChange={(v) => filter("recipient", v)}
                      disabled={options.isPending}
                      options={[
                        { value: "all", label: "All recipients" },
                        ...(options.data?.eligible_user_types ?? []),
                      ]}
                    />
                    <Choice
                      label="Measurement"
                      value={filters.measurement}
                      onChange={(v) => filter("measurement", v)}
                      disabled={options.isPending}
                      options={[
                        { value: "all", label: "All measurements" },
                        ...(options.data?.measurement_types ?? []),
                      ]}
                    />
                    <Choice
                      label="Award Method"
                      value={filters.method}
                      onChange={(v) => filter("method", v)}
                      disabled={options.isPending}
                      options={[
                        { value: "all", label: "All methods" },
                        ...(options.data?.award_methods ?? []),
                      ]}
                    />
                  </div>
                )}
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setFilters({
                      status: "all",
                      recipient: "all",
                      measurement: "all",
                      method: "all",
                    })
                    setPage(1)
                  }}
                >
                  Reset filters
                </Button>
              </div>
            )
          }
        >
          <CatalogStatusFilter
            value={filters.status}
            onChange={(value) => filter("status", value)}
          />
          <Button
            variant="outline"
            className="bg-card"
            onClick={() => setExpanded(!expanded)}
            aria-expanded={expanded}
            aria-controls="badge-filters"
          >
            <SlidersHorizontal className="size-4" />
            More filters{count ? ` (${count})` : ""}
          </Button>
        </ListToolbar>
        {query.isError ? (
          <div role="alert" className="rounded-lg border bg-card p-5">
            <p>{query.error.message}</p>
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
            aria-label="Loading badge rules"
            className="space-y-4 rounded-lg border bg-card p-5"
          >
            {Array.from({ length: 5 }, (_, i) => (
              <Skeleton key={i} className="h-6 w-full" />
            ))}
          </div>
        ) : query.data.data.length === 0 ? (
          <ListEmptyState
            icon={Trophy}
            title={"No badge rules yet"}
            description={
              "Recognition rules will appear here once they have been added."
            }
            filtered={hasFilters}
            onReset={() => {
              setSearch("")
              setFilters({
                status: "all",
                recipient: "all",
                measurement: "all",
                method: "all",
              })
              setPage(1)
            }}
            createAction={
              access.can("badge_rules.create") && (
                <Button
                  nativeButton={false}
                  render={<Link href="/dashboard/badge-rules/new" />}
                  variant="default"
                >
                  <Plus className="size-4" />
                  Add Rule
                </Button>
              )
            }
          />
        ) : (
          <TableFrame>
            <Table responsive className="min-w-[1100px] table-fixed text-sm">
              <TableHeader>
                <TableRow>
                  <BulkSelectionHead />
                  <SortableTableHead
                    className="w-[20%]"
                    label="Badge or Milestone"
                    direction={sortOrder}
                    onSort={() => {
                      setSortOrder(nextSortDirection(sortOrder))
                      setPage(1)
                    }}
                  />
                  <TableHead className="w-[20%]">Measurement</TableHead>
                  <TableHead className="w-[17%]">Required Threshold</TableHead>
                  <TableHead className="w-28">Award Method</TableHead>
                  <TableHead className="w-[14%]">Recipient</TableHead>
                  <TableHead className="w-40">Status</TableHead>
                  <TableHead className="w-20">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.data.map((record) => (
                  <TableRow key={record.id}>
                    <BulkSelectionCell id={record.id} name={record.name} />
                    <TableCell
                      mobile="title"
                      className="truncate font-medium"
                      title={record.name}
                    >
                      <BadgeRuleName record={record} />
                    </TableCell>
                    <TableCell
                      mobileLabel="Measurement"
                      className="truncate"
                      title={badgeLabels[record.measurement_type]}
                    >
                      {badgeLabels[record.measurement_type]}
                    </TableCell>
                    <TableCell
                      mobileLabel="Required Threshold"
                      className="truncate"
                      title={thresholdLabel(record)}
                    >
                      {thresholdLabel(record)}
                    </TableCell>
                    <TableCell mobileLabel="Award Method">
                      {badgeLabels[record.award_method]}
                    </TableCell>
                    <TableCell
                      mobileLabel="Recipient"
                      className="truncate"
                      title={badgeLabels[record.eligible_user_type]}
                    >
                      {badgeLabels[record.eligible_user_type]}
                    </TableCell>
                    <TableCell mobile="status">
                      <div className="flex items-center gap-2">
                        <Switch
                          checked={record.is_active}
                          disabled={
                            !access.can("badge_rules.deactivate") || busy
                          }
                          aria-label={`${record.is_active ? "Deactivate" : "Activate"} ${record.name}`}
                          onCheckedChange={(active) =>
                            status.mutate({ record, active })
                          }
                        />
                        <StatusBadge>
                          {record.is_active ? "Active" : "Inactive"}
                        </StatusBadge>
                      </div>
                    </TableCell>
                    <TableCell mobile="action">
                      {canEdit || canDelete ? (
                        <DropdownMenu>
                          <DropdownMenuTrigger
                            render={
                              <Button
                                variant="ghost"
                                size="icon-sm"
                                disabled={busy}
                                aria-label={`Actions for ${record.name}`}
                              />
                            }
                          >
                            <EllipsisVertical className="size-4" />
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end">
                            {canEdit && (
                              <DropdownMenuItem
                                render={
                                  <Link
                                    href={`/dashboard/badge-rules/${record.id}/edit`}
                                  />
                                }
                              >
                                <Pencil className="size-4" />
                                Edit
                              </DropdownMenuItem>
                            )}
                            {canDelete && (
                              <DropdownMenuItem
                                className="text-destructive"
                                onClick={() => {
                                  remove.reset()
                                  setDeleting(record)
                                }}
                              >
                                <Trash2 className="size-4" />
                                Delete
                              </DropdownMenuItem>
                            )}
                          </DropdownMenuContent>
                        </DropdownMenu>
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <DataTablePagination
              page={Math.min(page, pages)}
              pageSize={10}
              totalItems={query.data.meta.total_items}
              onPageChange={setPage}
            />
          </TableFrame>
        )}
        <AlertDialog
          open={Boolean(deleting)}
          onOpenChange={(open) => {
            if (!open && !remove.isPending) setDeleting(null)
          }}
        >
          <AlertDialogPortal>
            <AlertDialogBackdrop />
            <AlertDialogPopup>
              <AlertDialogTitle>Delete Badge Rule?</AlertDialogTitle>
              <AlertDialogDescription className="wrap-anywhere">
                Permanently delete “{deleting?.name}” and its rule definition?
                This cannot be undone. Deactivate it to preserve the record.
              </AlertDialogDescription>
              {remove.isError && (
                <p role="alert" className="text-sm text-destructive">
                  {remove.error.message}
                </p>
              )}
              <div className="flex justify-end gap-2">
                <Button
                  variant="outline"
                  disabled={remove.isPending}
                  onClick={() => setDeleting(null)}
                >
                  Cancel
                </Button>
                <Button
                  variant="destructive"
                  disabled={remove.isPending}
                  onClick={() => deleting && remove.mutate(deleting.id)}
                >
                  {remove.isPending ? "Deleting…" : "Delete"}
                </Button>
              </div>
            </AlertDialogPopup>
          </AlertDialogPortal>
        </AlertDialog>
      </main>
    </CatalogBulkProvider>
  )
}
export function BadgeRulesPage() {
  return (
    <PermissionGate permissions="badge_rules.read">
      <Content />
    </PermissionGate>
  )
}
