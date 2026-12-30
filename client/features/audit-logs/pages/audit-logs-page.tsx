"use client"

import { useDeferredValue, useRef, useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import Link from "next/link"
import { toast } from "sonner"
import { Download, FileClock, SlidersHorizontal } from "lucide-react"

import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { SearchField } from "@/components/search-field"
import { Button } from "@/components/ui/button"
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { StatusBadge } from "@/components/ui/status-badge"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  Table,
  TableFrame,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { UserChoice } from "@/features/management/components/management-selectors"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { formatAuditLabel } from "../lib/format-audit-label"
import {
  exportAuditLogs,
  getAuditLogs,
  type AuditFilters,
} from "../api/audit-logs-api"
import { downloadAuditLogs } from "../lib/export-audit-logs"

const empty = {
  action: "",
  outcome: "",
  actor_id: "",
  start: "",
  end: "",
} satisfies Omit<AuditFilters, "search">

const outcomes = {
  all: "All outcomes",
  succeeded: "Succeeded",
  denied: "Denied",
  failed: "Failed",
  unavailable: "Unavailable",
} as const
const filterFields = [
  ["action", "Action", "text"],
  ["start", "From date (UTC)", "date"],
  ["end", "Before date (UTC)", "date"],
] as const

export function AuditLogsPage() {
  const access = usePermissions()
  const userId = useCurrentUser().data?.id
  const [search, setSearch] = useState("")
  const [draft, setDraft] = useState(empty)
  const [applied, setApplied] = useState(empty)
  const [names, setNames] = useState<Record<string, string>>({})
  const [filterError, setFilterError] = useState("")
  const [filtersOpen, setFiltersOpen] = useState(false)
  const filterTrigger = useRef<HTMLButtonElement>(null)
  const [page, setPage] = useState(1)
  const deferredSearch = useDeferredValue(search)
  const filters = { ...applied, search: deferredSearch }
  const allowed = access.can("audit_logs.read")
  const query = useQuery({
    queryKey: ["audit-logs", userId, "list", page, filters],
    queryFn: ({ signal }) => getAuditLogs(page, filters, signal),
    enabled: allowed && Boolean(userId),
  })
  const download = useMutation({
    mutationFn: () => exportAuditLogs(filters),
    onSuccess: downloadAuditLogs,
    onError: (error) => toast.error(error.message),
  })
  const logs = query.data?.data ?? []
  const activeCount = Object.values(applied).filter((value) =>
    value.trim()
  ).length
  const outcome = draft.outcome || "all"

  function closeFilters() {
    setFiltersOpen(false)
    filterTrigger.current?.focus()
  }

  function clearFilters() {
    setDraft(empty)
    setApplied(empty)
    setFilterError("")
    setPage(1)
  }
  function applyFilters() {
    if (draft.start && draft.end && draft.start >= draft.end) {
      setFilterError("The before date must be after the start date.")
      return
    }
    setFilterError("")
    setApplied(draft)
    setPage(1)
    closeFilters()
  }
  function reset() {
    setSearch("")
    clearFilters()
  }

  return (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <header className="mb-5 space-y-1 sm:mb-6">
        <PageTitle icon={FileClock}>Audit Logs</PageTitle>
        <p className="max-w-prose text-sm text-muted-foreground">
          Review account security activity, administrative changes, and cleanup
          history.
        </p>
      </header>
      {access.isLoading ? (
        <p role="status">Checking access…</p>
      ) : !allowed ? (
        <p role="alert">You need permission to view audit logs.</p>
      ) : (
        <>
          <Collapsible
            className="mb-4 space-y-3"
            open={filtersOpen}
            onOpenChange={(open) => {
              if (open) {
                setDraft(applied)
                setFilterError("")
              }
              setFiltersOpen(open)
            }}
          >
            <ListToolbar
              primaryControl={
                <SearchField
                  label="Search audit logs"
                  value={search}
                  maxLength={255}
                  onChange={(value) => {
                    setSearch(value)
                    setPage(1)
                  }}
                />
              }
              onRefresh={() => void query.refetch()}
              refreshing={query.isFetching}
              refreshLabel="Reload audit logs"
              actions={
                <>
                  <CollapsibleTrigger
                    render={
                      <Button
                        ref={filterTrigger}
                        variant="outline"
                        className="bg-card"
                      />
                    }
                  >
                    <SlidersHorizontal aria-hidden="true" />
                    Filters{activeCount > 0 ? ` (${activeCount})` : ""}
                  </CollapsibleTrigger>
                  {access.can("audit_logs.export") && (
                    <Button
                      variant="outline"
                      className="bg-card"
                      disabled={
                        !logs.length ||
                        query.isFetching ||
                        download.isPending ||
                        search !== deferredSearch
                      }
                      onClick={() => download.mutate()}
                    >
                      <Download aria-hidden="true" />
                      {download.isPending ? "Exporting…" : "Export CSV"}
                    </Button>
                  )}
                </>
              }
            />
            <CollapsibleContent>
              <form
                aria-label="Audit log filters"
                className="space-y-4 rounded-lg border bg-card p-4"
                onSubmit={(event) => {
                  event.preventDefault()
                  applyFilters()
                }}
              >
                <div className="grid gap-x-4 gap-y-3 min-[360px]:grid-cols-2 lg:grid-cols-3">
                  <div className="min-w-0 min-[360px]:col-span-2 sm:col-span-1">
                    <UserChoice
                      purpose="audit-logs"
                      searchInDropdown
                      label="Person"
                      searchLabel="Search people in the audit log"
                      emptyLabel="Anyone"
                      value={
                        draft.actor_id
                          ? {
                              id: draft.actor_id,
                              name: names[draft.actor_id] ?? "",
                            }
                          : null
                      }
                      onChange={(next) => {
                        if (next) setNames({ ...names, [next.id]: next.name })
                        setDraft({ ...draft, actor_id: next?.id ?? "" })
                      }}
                    />
                  </div>
                  {filterFields.map(([key, label, type]) => (
                    <div
                      className={
                        type === "date"
                          ? "min-w-0 space-y-1.5"
                          : "min-w-0 space-y-1.5 min-[360px]:col-span-2 sm:col-span-1"
                      }
                      key={key}
                    >
                      <Label htmlFor={`audit-${key}`}>{label}</Label>
                      <Input
                        id={`audit-${key}`}
                        type={type}
                        value={draft[key]}
                        maxLength={100}
                        placeholder={
                          key === "action" ? "e.g. SIGN_IN" : undefined
                        }
                        onChange={(event) =>
                          setDraft({ ...draft, [key]: event.target.value })
                        }
                      />
                    </div>
                  ))}
                  <div className="min-w-0 space-y-1.5 min-[360px]:col-span-2 sm:col-span-1">
                    <Label htmlFor="audit-outcome">Outcome</Label>
                    <Select
                      items={outcomes}
                      value={outcome}
                      onValueChange={(value) =>
                        setDraft({
                          ...draft,
                          outcome: value === "all" ? "" : (value ?? ""),
                        })
                      }
                    >
                      <SelectTrigger id="audit-outcome" className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {Object.entries(outcomes).map(([value, label]) => (
                          <SelectItem key={value} value={value}>
                            {label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </div>
                {filterError && (
                  <p role="alert" className="text-sm text-destructive">
                    {filterError}
                  </p>
                )}
                <div className="flex flex-wrap items-center justify-end gap-2 border-t pt-3">
                  <Button
                    type="button"
                    variant="ghost"
                    disabled={
                      !activeCount && !Object.values(draft).some(Boolean)
                    }
                    onClick={() => {
                      clearFilters()
                      closeFilters()
                    }}
                  >
                    Clear filters
                  </Button>
                  <Button type="submit">Apply filters</Button>
                </div>
              </form>
            </CollapsibleContent>
          </Collapsible>
          {query.isError && (
            <p role="alert" className="mb-4 text-sm text-destructive">
              {query.error.message} Use Reload to try again.
            </p>
          )}
          {query.isPending ? (
            <p role="status" className="p-5 text-sm text-muted-foreground">
              Loading audit logs…
            </p>
          ) : !logs.length ? (
            !query.isError && (
              <ListEmptyState
                icon={FileClock}
                title="No audit records found"
                description="Recorded actions appear here when they are available."
                filtered={Object.values(filters).some(Boolean) || page > 1}
                onReset={reset}
              />
            )
          ) : (
            <TableFrame aria-busy={query.isFetching}>
              <Table responsive className="w-full text-sm">
                <TableHeader>
                  <TableRow>
                    {[
                      "Actor",
                      "Timestamp",
                      "Action",
                      "Target",
                      "Outcome",
                      "Details",
                    ].map((label) => (
                      <TableHead key={label}>{label}</TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {logs.map((log) => (
                    <TableRow key={log.id}>
                      <TableCell mobile="title" className="break-all">
                        <div className="font-medium">
                          {log.actor.type === "unknown"
                            ? "Unknown actor"
                            : log.actor.name}
                        </div>
                        {log.actor.email && (
                          <div className="text-xs text-muted-foreground">
                            {log.actor.email}
                          </div>
                        )}
                      </TableCell>
                      <TableCell mobileLabel="Timestamp">
                        <time dateTime={log.created_at}>
                          {new Date(log.created_at).toLocaleString()}
                        </time>
                      </TableCell>
                      <TableCell mobileLabel="Action" className="break-words">
                        {formatAuditLabel(log.action)}
                      </TableCell>
                      <TableCell
                        mobile="wide"
                        mobileLabel="Target"
                        className="break-words"
                      >
                        {log.target.name === "Unavailable"
                          ? formatAuditLabel(log.entity_type)
                          : log.target.name}
                        <div className="text-xs break-all text-muted-foreground">
                          {log.target.email ?? log.entity_id}
                        </div>
                      </TableCell>
                      <TableCell mobileLabel="Outcome">
                        <StatusBadge className="capitalize">
                          {log.outcome}
                        </StatusBadge>
                      </TableCell>
                      <TableCell mobile="action">
                        <Button
                          variant="ghost"
                          size="sm"
                          nativeButton={false}
                          aria-label={`View audit event: ${log.action}`}
                          render={
                            <Link href={`/dashboard/audit-logs/${log.id}`} />
                          }
                        >
                          View
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <DataTablePagination
                page={page}
                pageSize={20}
                totalItems={query.data?.meta.total_items ?? 0}
                onPageChange={setPage}
              />
            </TableFrame>
          )}
        </>
      )}
    </main>
  )
}
