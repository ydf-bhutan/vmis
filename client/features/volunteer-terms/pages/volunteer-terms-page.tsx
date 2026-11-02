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
import { CalendarClock, Plus, Search } from "lucide-react"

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
import { volunteerTermKeys } from "@/features/volunteer-terms/api/query-keys"
import {
  deleteVolunteerTerm,
  updateVolunteerTermStatus,
} from "@/features/volunteer-terms/api/volunteer-terms-api"
import { useVolunteerTerms } from "@/features/volunteer-terms/hooks/use-volunteer-terms"

import { CatalogRowActions } from "@/features/catalog-management/components/catalog-row-actions"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"

import {
  CatalogBulkProvider,
  CatalogBulkActions,
  BulkSelectAll,
  BulkSelectRow,
} from "@/features/catalog-management/components/catalog-bulk-actions"

type StatusFilter = "ALL" | "ACTIVE" | "INACTIVE"

export function VolunteerTermsPage() {
  const access = usePermissions()
  const queryClient = useQueryClient()
  const termsQuery = useVolunteerTerms()
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState<StatusFilter>("ALL")
  const [page, setPage] = useState(1)
  const [sortOrder, setSortOrder] = useState<SortDirection>("asc")
  const pageSize = 10
  const terms = useMemo(() => termsQuery.data ?? [], [termsQuery.data])

  const statusMutation = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      updateVolunteerTermStatus(id, active),
    onSuccess: async (_, variables) => {
      toast.success(
        variables.active
          ? "Volunteer term activated."
          : "Volunteer term deactivated."
      )
      await queryClient.invalidateQueries({ queryKey: volunteerTermKeys.all })
      await queryClient.invalidateQueries({
        queryKey: ["registration", "directory"],
      })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not update volunteer term status."
      ),
  })

  const filtered = useMemo(
    () =>
      terms
        .filter((term) => {
          const matchesSearch = `${term.name} ${term.description ?? ""}`
            .toLowerCase()
            .includes(search.trim().toLowerCase())
          const matchesStatus =
            status === "ALL" || (status === "ACTIVE") === term.is_active
          return matchesSearch && matchesStatus
        })
        .sort(
          (a, b) =>
            a.name.localeCompare(b.name) * (sortOrder === "asc" ? 1 : -1)
        ),
    [terms, search, status, sortOrder]
  )
  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize))
  const currentPage = Math.min(page, pageCount)
  const visible = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  const hasFilters = Boolean(search.trim() || status !== "ALL")
  const showEmptyCreate =
    termsQuery.isSuccess && filtered.length === 0 && !hasFilters
  return (
    <CatalogBulkProvider
      records={visible}
      scope={JSON.stringify([currentPage, search, status, sortOrder])}
      disabled={termsQuery.isFetching}
      onDelete={
        access.can("volunteer_terms.delete") ? deleteVolunteerTerm : undefined
      }
      onDeactivate={
        access.can("volunteer_terms.deactivate")
          ? (id) => updateVolunteerTermStatus(id, false)
          : undefined
      }
      onReactivate={
        access.can("volunteer_terms.deactivate")
          ? (id) => updateVolunteerTermStatus(id, true)
          : undefined
      }
      onComplete={() =>
        queryClient.invalidateQueries({ queryKey: volunteerTermKeys.all })
      }
    >
      <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
        <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
          <div>
            <PageTitle icon={CalendarClock}>
              Volunteer Term Management
            </PageTitle>
            <p className="mt-1 text-sm text-muted-foreground">
              Manage approved volunteer terms and membership validity periods.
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
                placeholder="Search volunteer terms"
                aria-label="Search volunteer terms"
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
            {!showEmptyCreate && access.can("volunteer_terms.create") && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/volunteer-terms/new" />}
                className="gap-2"
              >
                <Plus className="size-4" /> Add Volunteer Term
              </Button>
            )}
          </div>
        </div>

        {termsQuery.isError ? (
          <div
            role="alert"
            className="mb-4 rounded-md border border-destructive/30 bg-card px-4 py-3 text-sm"
          >
            <span>Volunteer terms could not be loaded.</span>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => void termsQuery.refetch()}
              className="ml-2 h-auto p-0"
            >
              Retry
            </Button>
          </div>
        ) : null}

        {termsQuery.isPending ? (
          <div
            role="status"
            aria-label="Loading volunteer terms"
            className="overflow-hidden rounded-lg border border-border bg-card"
          >
            <div className="grid grid-cols-5 gap-4 border-b border-border bg-muted/60 px-4 py-3">
              {Array.from({ length: 5 }, (_, index) => (
                <Skeleton key={index} className="h-4" />
              ))}
            </div>
            <div className="divide-y divide-border">
              {Array.from({ length: 6 }, (_, row) => (
                <div
                  key={row}
                  className="grid grid-cols-5 items-center gap-4 px-4 py-4"
                >
                  {Array.from({ length: 5 }, (_, column) => (
                    <Skeleton
                      key={column}
                      className={column === 0 ? "h-4 w-8" : "h-4 w-full"}
                    />
                  ))}
                </div>
              ))}
            </div>
          </div>
        ) : termsQuery.isError &&
          filtered.length === 0 ? null : filtered.length === 0 ? (
          <ListEmptyState
            icon={CalendarClock}
            title={"No volunteer terms yet"}
            description={
              "Volunteer terms will appear here once they have been added."
            }
            filtered={hasFilters}
            onReset={() => {
              setSearch("")
              setStatus("ALL")
              setPage(1)
            }}
            createAction={
              access.can("volunteer_terms.create") && (
                <Button
                  nativeButton={false}
                  render={<Link href="/dashboard/volunteer-terms/new" />}
                  className="gap-2"
                >
                  <Plus className="size-4" /> Add Volunteer Term
                </Button>
              )
            }
          />
        ) : (
          <div className="overflow-hidden rounded-lg border border-border bg-card">
            <div className="overflow-x-auto">
              <Table className="w-full min-w-[760px] table-fixed border-collapse text-left text-sm">
                <colgroup>
                  <col className="w-[25%]" />
                  <col className="w-[12%]" />
                  <col className="w-[37%]" />
                  <col className="w-[20%]" />
                  <col className="w-[6%]" />
                </colgroup>
                <TableHeader className="bg-muted/60 text-xs font-medium text-muted-foreground">
                  <TableRow>
                    <SortableTableHead
                      scope="col"
                      className="px-4 py-2"
                      label="Term Name"
                      direction={sortOrder}
                      onSort={() => {
                        setSortOrder(nextSortDirection(sortOrder))
                        setPage(1)
                      }}
                      selection={<BulkSelectAll />}
                    />
                    <TableHead scope="col" className="px-4 py-2">
                      Duration (years)
                    </TableHead>
                    <TableHead scope="col" className="px-4 py-2">
                      Description
                    </TableHead>
                    <TableHead scope="col" className="px-4 py-2">
                      Status
                    </TableHead>
                    <TableHead scope="col" className="px-2 py-2">
                      <span className="sr-only">Actions</span>
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody className="divide-y divide-border">
                  {visible.map((term) => (
                    <TableRow key={term.id} className="hover:bg-muted/30">
                      <TableCell
                        className="truncate px-4 py-2 font-medium"
                        title={term.name}
                      >
                        <BulkSelectRow id={term.id} name={term.name}>
                          {term.name}
                        </BulkSelectRow>
                      </TableCell>
                      <TableCell className="px-4 py-2 tabular-nums">
                        {term.duration_years}
                      </TableCell>
                      <TableCell
                        className="truncate px-4 py-2 text-muted-foreground"
                        title={term.description || "No description"}
                      >
                        {term.description || "—"}
                      </TableCell>
                      <TableCell className="px-4 py-2">
                        <div className="flex items-center gap-2">
                          <Switch
                            checked={term.is_active}
                            onCheckedChange={(active) =>
                              statusMutation.mutate({ id: term.id, active })
                            }
                            disabled={statusMutation.isPending}
                            aria-label={`${term.is_active ? "Deactivate" : "Activate"} ${term.name}`}
                          />
                          <StatusBadge>
                            {term.is_active ? "Active" : "Inactive"}
                          </StatusBadge>
                        </div>
                      </TableCell>
                      <TableCell className="px-2 py-2">
                        <CatalogRowActions
                          name={term.name}
                          singular="Volunteer term"
                          editHref={`/dashboard/volunteer-terms/${term.id}/edit`}
                          canEdit={access.can("volunteer_terms.update")}
                          canDelete={access.can("volunteer_terms.delete")}
                          onDelete={async () => {
                            await deleteVolunteerTerm(term.id)
                            await queryClient.invalidateQueries({
                              queryKey: volunteerTermKeys.all,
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
