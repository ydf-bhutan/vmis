"use client"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  MoreVertical,
  Pencil,
  Plus,
  Search,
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
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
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
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { Choice } from "@/features/locations/components/management-controls"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { deleteBadgeRule, setBadgeStatus } from "../api/badges-api"
import { badgeKeys, useBadgeOptions, useBadgeRules } from "../hooks/use-badges"
import {
  badgeLabels,
  thresholdLabel,
  type BadgeFilters,
  type BadgeRule,
} from "../types/badge-rule"

function Content() {
  const access = usePermissions(),
    queryClient = useQueryClient()
  const [search, setSearch] = useState("")
  const debounced = useDebouncedSearch(search.trim())
  const [page, setPage] = useState(1)
  const [filters, setFilters] = useState<Omit<BadgeFilters, "page" | "search">>(
    { status: "all", recipient: "all", measurement: "all", method: "all" }
  )
  const [expanded, setExpanded] = useState(false)
  const [deleting, setDeleting] = useState<BadgeRule | null>(null)
  const query = useBadgeRules({ ...filters, page, search: debounced }),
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
  const count = Object.values(filters).filter((value) => value !== "all").length
  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <h1 className="flex items-start gap-2 text-xl font-semibold tracking-tight sm:text-2xl">
        <Trophy className="mt-0.5 size-5 shrink-0" />
        Badge and Milestone Rule Management
      </h1>
      <p className="mt-1 text-sm text-muted-foreground">
        Create and manage recognition rules for volunteer or coordinator
        milestones.
      </p>
      <div className="mt-7 mb-4 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
        <div className="relative w-full sm:max-w-xs">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            className="h-9 bg-card pl-9"
            value={search}
            maxLength={255}
            onChange={(e) => {
              setSearch(e.target.value)
              setPage(1)
            }}
            placeholder="Search rules"
            aria-label="Search rules"
          />
        </div>
        <Button
          variant="outline"
          className="h-9 bg-card"
          onClick={() => setExpanded(!expanded)}
          aria-expanded={expanded}
          aria-controls="badge-filters"
        >
          <SlidersHorizontal className="size-4" />
          Filters{count ? ` (${count})` : ""}
        </Button>
        {access.can("badge_rules.create") && (
          <Button
            nativeButton={false}
            render={<Link href="/dashboard/badge-rules/new" />}
            variant="outline"
            className="h-9 bg-card sm:ml-auto"
          >
            <Plus className="size-4" />
            Add Rule
          </Button>
        )}
      </div>
      {expanded && (
        <div
          id="badge-filters"
          className="mb-4 space-y-4 rounded-lg border bg-card p-4"
        >
          {options.isError ? (
            <div role="alert" className="text-sm">
              {options.error.message}
              <Button variant="link" onClick={() => void options.refetch()}>
                Retry filters
              </Button>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Choice
                label="Status"
                value={filters.status}
                onChange={(v) => filter("status", v)}
                options={[
                  { value: "all", label: "All statuses" },
                  { value: "active", label: "Active" },
                  { value: "inactive", label: "Inactive" },
                ]}
              />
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
      )}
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
      ) : (
        <div className="min-w-0 overflow-hidden rounded-lg border bg-card">
          <Table className="min-w-[1100px] table-fixed text-sm">
            <TableHeader>
              <TableRow>
                <TableHead className="w-14 pl-4">No.</TableHead>
                <TableHead className="w-[20%]">Badge or Milestone</TableHead>
                <TableHead className="w-[20%]">Measurement</TableHead>
                <TableHead className="w-[17%]">Required Threshold</TableHead>
                <TableHead className="w-28">Award Method</TableHead>
                <TableHead className="w-[14%]">Recipient</TableHead>
                <TableHead className="w-40">Status</TableHead>
                <TableHead className="w-20">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {query.data.data.map((record, i) => (
                <TableRow key={record.id}>
                  <TableCell className="pl-4">
                    {(page - 1) * 10 + i + 1}
                  </TableCell>
                  <TableCell
                    className="truncate font-medium"
                    title={record.name}
                  >
                    {record.name}
                  </TableCell>
                  <TableCell
                    className="truncate"
                    title={badgeLabels[record.measurement_type]}
                  >
                    {badgeLabels[record.measurement_type]}
                  </TableCell>
                  <TableCell
                    className="truncate"
                    title={thresholdLabel(record)}
                  >
                    {thresholdLabel(record)}
                  </TableCell>
                  <TableCell>{badgeLabels[record.award_method]}</TableCell>
                  <TableCell
                    className="truncate"
                    title={badgeLabels[record.eligible_user_type]}
                  >
                    {badgeLabels[record.eligible_user_type]}
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <Switch
                        checked={record.is_active}
                        disabled={!access.can("badge_rules.deactivate") || busy}
                        aria-label={`${record.is_active ? "Deactivate" : "Activate"} ${record.name}`}
                        onCheckedChange={(active) =>
                          status.mutate({ record, active })
                        }
                      />
                      <Badge
                        variant="outline"
                        className={
                          record.is_active
                            ? "text-foreground"
                            : "text-muted-foreground"
                        }
                      >
                        {record.is_active ? "Active" : "Inactive"}
                      </Badge>
                    </div>
                  </TableCell>
                  <TableCell>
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
                          <MoreVertical className="size-4" />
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
              {!query.data.data.length && (
                <TableRow>
                  <TableCell colSpan={8} className="py-14 text-center">
                    <Trophy className="mx-auto mb-3 size-8 text-muted-foreground" />
                    <p className="font-medium">No badge rules found</p>
                    <p className="mt-1 text-muted-foreground">
                      {search || count
                        ? "Try a different search or filter."
                        : "Add a recognition rule to get started."}
                    </p>
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
          <DataTablePagination
            page={Math.min(page, pages)}
            pageSize={10}
            totalItems={query.data.meta.total_items}
            onPageChange={setPage}
          />
        </div>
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
  )
}
export function BadgeRulesPage() {
  return (
    <PermissionGate permissions="badge_rules.read">
      <Content />
    </PermissionGate>
  )
}
