"use client"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  BadgeCheck,
  BriefcaseBusiness,
  MoreVertical,
  Pencil,
  Plus,
  Search,
  Shapes,
  SlidersHorizontal,
  Trash2,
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
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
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
  const [deleting, setDeleting] = useState<CatalogRecord | null>(null)
  const debouncedSearch = useDebouncedSearch(search.trim())
  const query = useCatalog(kind, { page, search: debouncedSearch, status })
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
  const deleteMutation = useMutation({
    mutationFn: (record: CatalogRecord) => deleteCatalogRecord(kind, record.id),
    onSuccess: async () => {
      setDeleting(null)
      toast.success(`${config.singular} deleted.`)
      await invalidate()
    },
    onError: (error) => toast.error(error.message),
  })
  const canEdit = access.can(`${config.permission}.update`)
  const canDelete = access.can(`${config.permission}.delete`)
  const canStatus = access.can(`${config.permission}.deactivate`)
  const busy = statusMutation.isPending || deleteMutation.isPending

  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight sm:text-2xl">
        <Icon className="size-5 shrink-0" />
        {config.title}
      </h1>
      <p className="mt-1 text-sm text-muted-foreground">{config.description}</p>
      <div className="mt-7 mb-4 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
        <div className="relative w-full sm:max-w-xs">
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
            className="h-9 bg-card pl-9"
          />
        </div>
        <DropdownMenu>
          <DropdownMenuTrigger
            render={<Button variant="outline" className="h-9 bg-card" />}
          >
            <SlidersHorizontal className="size-4" />
            {status === "all"
              ? "Filters"
              : status === "active"
                ? "Active"
                : "Inactive"}
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start">
            <DropdownMenuRadioGroup
              value={status}
              onValueChange={(value) => {
                setStatus(value as CatalogFilters["status"])
                setPage(1)
              }}
            >
              <DropdownMenuRadioItem value="all">
                All statuses
              </DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="active">
                Active
              </DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="inactive">
                Inactive
              </DropdownMenuRadioItem>
            </DropdownMenuRadioGroup>
          </DropdownMenuContent>
        </DropdownMenu>
        {access.can(`${config.permission}.create`) && (
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href={`/dashboard/${kind}/new`} />}
            className="h-9 bg-card sm:ml-auto"
          >
            <Plus className="size-4" />
            Add {config.singular}
          </Button>
        )}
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
      ) : (
        <div className="min-w-0 overflow-hidden rounded-lg border bg-card">
          <Table className="min-w-[760px] table-fixed text-sm">
            <TableHeader>
              <TableRow>
                <TableHead className="w-14 pl-4">No</TableHead>
                <TableHead className="w-[34%]">
                  {config.singular} Name
                </TableHead>
                <TableHead>Description</TableHead>
                <TableHead className="w-40">Status</TableHead>
                <TableHead className="w-20">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {query.data.data.map((record, index) => (
                <TableRow key={record.id}>
                  <TableCell className="pl-4">
                    {(page - 1) * 10 + index + 1}
                  </TableCell>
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
                              aria-label={`Actions for ${record.name}`}
                              disabled={busy}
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
                                  href={`/dashboard/${kind}/${record.id}/edit`}
                                />
                              }
                            >
                              <Pencil className="size-4" />
                              Edit
                            </DropdownMenuItem>
                          )}
                          {canDelete && (
                            <DropdownMenuItem
                              onClick={() => {
                                deleteMutation.reset()
                                setDeleting(record)
                              }}
                              className="text-destructive"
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
              {query.data.data.length === 0 && (
                <TableRow>
                  <TableCell colSpan={5} className="py-14 text-center">
                    <Icon className="mx-auto mb-3 size-8 text-muted-foreground" />
                    <p className="font-medium">No {config.plural} found</p>
                    <p className="mt-1 text-muted-foreground">
                      {search || status !== "all"
                        ? "Try a different search or filter."
                        : `Add a ${config.singular.toLowerCase()} to get started.`}
                    </p>
                  </TableCell>
                </TableRow>
              )}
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
      <AlertDialog
        open={Boolean(deleting)}
        onOpenChange={(open) => {
          if (!open && !deleteMutation.isPending) setDeleting(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Delete {config.singular}?</AlertDialogTitle>
            <AlertDialogDescription className="wrap-anywhere">
              Permanently delete “{deleting?.name}”? This cannot be undone. You
              can deactivate it to keep the record instead.
            </AlertDialogDescription>
            {deleteMutation.isError && (
              <p role="alert" className="text-sm text-destructive">
                {deleteMutation.error.message}
              </p>
            )}
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={deleteMutation.isPending}
                onClick={() => setDeleting(null)}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={deleteMutation.isPending}
                onClick={() => deleting && deleteMutation.mutate(deleting)}
              >
                {deleteMutation.isPending ? "Deleting…" : "Delete"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}

export function CatalogListPage({ kind }: { kind: CatalogKind }) {
  return (
    <PermissionGate permissions={`${catalogConfig[kind].permission}.read`}>
      <Content key={kind} kind={kind} />
    </PermissionGate>
  )
}
