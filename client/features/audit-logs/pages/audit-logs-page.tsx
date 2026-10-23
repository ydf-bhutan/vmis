"use client"

import { useDeferredValue, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import Link from "next/link"
import { toast } from "sonner"
import {
  Download,
  FileClock,
  EllipsisVertical,
  RefreshCw,
  Search,
} from "lucide-react"

import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { auditQueryKeys, getAuditLogs } from "../api/audit-logs-api"
import { downloadAuditLogs } from "../lib/export-audit-logs"

export function AuditLogsPage() {
  const access = usePermissions()
  const [search, setSearch] = useState("")
  const [action, setAction] = useState("ALL")
  const [page, setPage] = useState(1)
  const deferredSearch = useDeferredValue(search)
  const allowed = access.can("audit_logs.read")
  const query = useQuery({
    queryKey: auditQueryKeys.list(page, deferredSearch, action),
    queryFn: ({ signal }) => getAuditLogs(page, deferredSearch, action, signal),
    enabled: allowed,
  })
  const logs = query.data?.data ?? []

  return (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <h1 className="flex items-center gap-2 text-xl font-medium tracking-tight">
        <FileClock className="size-5" />
        Audit Logs
      </h1>
      <p className="mt-1 mb-6 text-sm text-muted-foreground">
        Review recorded actions, including who deleted an account, when, and
        why.
      </p>
      {access.isLoading ? (
        <p role="status">Checking access…</p>
      ) : !allowed ? (
        <p role="alert">You need permission to view audit logs.</p>
      ) : (
        <>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex w-full flex-wrap items-center gap-3 sm:w-auto">
              <div className="relative w-full sm:w-[320px]">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  value={search}
                  onChange={(event) => {
                    setSearch(event.target.value)
                    setPage(1)
                  }}
                  maxLength={255}
                  placeholder="Search user, email, reason or record ID"
                  aria-label="Search audit logs"
                  className="h-9 bg-card pl-9"
                />
              </div>
              <Select
                value={action}
                onValueChange={(value) => {
                  setAction(value ?? "ALL")
                  setPage(1)
                }}
              >
                <SelectTrigger
                  aria-label="Filter audit action"
                  className="w-full sm:w-44"
                >
                  <SelectValue>
                    {action === "DELETED" ? "User deletions" : "All actions"}
                  </SelectValue>
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ALL">All actions</SelectItem>
                  <SelectItem value="DELETED">User deletions</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="outline"
                size="icon-sm"
                onClick={() => void query.refetch()}
                disabled={query.isFetching}
                aria-label="Reload audit logs"
              >
                <RefreshCw className="size-4" />
              </Button>
              <Button
                variant="outline"
                disabled={!logs.length || query.isFetching}
                onClick={() => {
                  downloadAuditLogs(logs)
                  toast.success(
                    `Exported ${logs.length} audit records from this page.`
                  )
                }}
                className="h-9 gap-2"
              >
                <Download className="size-4" />
                Export Page (CSV)
              </Button>
            </div>
          </div>
          {query.isError ? (
            <p role="alert" className="mb-4 text-sm text-destructive">
              {query.error.message} Use Reload to try again.
            </p>
          ) : null}
          <div
            className="overflow-hidden rounded-lg border border-border bg-card"
            aria-busy={query.isFetching}
          >
            <div className="overflow-x-auto">
              <Table className="w-full min-w-[1000px] text-sm">
                <TableHeader className="bg-muted/60">
                  <TableRow>
                    {[
                      "Administrator / Actor",
                      "Timestamp",
                      "Action",
                      "Affected record",
                      "Reason / Details",
                      "View",
                    ].map((label) => (
                      <TableHead key={label} className="px-3 py-2">
                        {label}
                      </TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {logs.map((log) => (
                    <TableRow key={log.id}>
                      <TableCell className="px-3 py-3">
                        <div className="font-medium">{log.actor.name}</div>
                        <div className="text-xs text-muted-foreground">
                          {log.actor.email}
                        </div>
                      </TableCell>
                      <TableCell className="px-3 py-3 whitespace-nowrap">
                        <time dateTime={log.timestamp}>
                          {new Date(log.timestamp).toLocaleString()}
                        </time>
                      </TableCell>
                      <TableCell className="px-3 py-3">{log.action}</TableCell>
                      <TableCell className="max-w-64 px-3 py-3">
                        <div className="font-medium">{log.target.name}</div>
                        <div className="text-xs text-muted-foreground">
                          {log.target.email}
                        </div>
                        <div className="text-xs break-all text-muted-foreground">
                          {log.target.id}
                        </div>
                      </TableCell>
                      <TableCell className="max-w-80 px-3 py-3">
                        <p className="line-clamp-2 break-words">
                          {log.description}
                        </p>
                      </TableCell>
                      <TableCell className="px-3 py-3">
                        <Button
                          variant="ghost"
                          size="icon-sm"
                          aria-label={`View audit details for ${log.target.name}: ${log.action}`}
                          nativeButton={false}
                          render={
                            <Link href={`/dashboard/audit-logs/${log.id}`} />
                          }
                        >
                          <EllipsisVertical className="size-4" />
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                  {!logs.length ? (
                    <TableRow>
                      <TableCell
                        colSpan={6}
                        className="px-4 py-12 text-center"
                        role={query.isPending ? "status" : undefined}
                      >
                        {query.isPending
                          ? "Loading audit logs…"
                          : query.isError
                            ? "Audit logs could not be loaded."
                            : "No audit logs match your search or action filter."}
                      </TableCell>
                    </TableRow>
                  ) : null}
                </TableBody>
              </Table>
            </div>
            <DataTablePagination
              page={page}
              pageSize={20}
              totalItems={query.data?.meta.total_items ?? 0}
              onPageChange={setPage}
            />
          </div>
          <p className="mt-3 text-xs text-muted-foreground">
            Recorded actions are read-only. Deleted accounts remain identifiable
            in their audit history.
          </p>
        </>
      )}
    </main>
  )
}
