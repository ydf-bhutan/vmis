"use client"

import { SearchField } from "@/components/search-field"
import { useDeferredValue, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import Link from "next/link"
import { toast } from "sonner"
import { Download, FileClock, EllipsisVertical, RefreshCw } from "lucide-react"

import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import {
  Table,
  TableFrame,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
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
      <PageTitle icon={FileClock}>Audit Logs</PageTitle>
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
          <ListToolbar
            className="mb-4"
            actions={
              <>
                <Button
                  variant="outline"
                  size="icon"
                  onClick={() => void query.refetch()}
                  disabled={query.isFetching}
                  aria-label="Reload audit logs"
                >
                  <RefreshCw
                    className={
                      query.isFetching ? "motion-safe:animate-spin" : undefined
                    }
                  />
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
                  className="gap-2"
                >
                  <Download className="size-4" />
                  Export Page (CSV)
                </Button>
              </>
            }
            primaryControl={
              <SearchField
                label="Search audit logs"
                value={search}
                onChange={(next) => {
                  setSearch(next)
                  setPage(1)
                }}
                maxLength={255}
              />
            }
          >
            <Select
              value={action}
              onValueChange={(value) => {
                setAction(value ?? "ALL")
                setPage(1)
              }}
            >
              <SelectTrigger
                aria-label="Filter audit action"
                className="w-44 max-w-full"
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
          </ListToolbar>
          {query.isError ? (
            <p role="alert" className="mb-4 text-sm text-destructive">
              {query.error.message} Use Reload to try again.
            </p>
          ) : null}
          {query.isPending ? (
            <p role="status" className="p-5 text-sm text-muted-foreground">
              Loading audit logs...
            </p>
          ) : query.isError && logs.length === 0 ? null : logs.length === 0 ? (
            <ListEmptyState
              icon={FileClock}
              title={"No audit records yet"}
              description={
                "Recorded actions will appear here when they are available."
              }
              filtered={Boolean(search.trim() || action !== "ALL" || page > 1)}
              onReset={() => {
                setSearch("")
                setAction("ALL")
                setPage(1)
              }}
            />
          ) : (
            <TableFrame aria-busy={query.isFetching}>
              <Table responsive className="w-full min-w-[1000px] text-sm">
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
                      <TableCell mobile="title" className="px-3 py-3">
                        <div className="font-medium">{log.actor.name}</div>
                        <div className="text-xs text-muted-foreground">
                          {log.actor.email}
                        </div>
                      </TableCell>
                      <TableCell
                        mobileLabel="Timestamp"
                        className="px-3 py-3 whitespace-nowrap"
                      >
                        <time dateTime={log.timestamp}>
                          {new Date(log.timestamp).toLocaleString()}
                        </time>
                      </TableCell>
                      <TableCell mobileLabel="Action" className="px-3 py-3">
                        {log.action}
                      </TableCell>
                      <TableCell
                        mobile="wide"
                        mobileLabel="Affected record"
                        className="max-w-64 px-3 py-3"
                      >
                        <div className="font-medium">{log.target.name}</div>
                        <div className="text-xs text-muted-foreground">
                          {log.target.email}
                        </div>
                        <div className="text-xs break-all text-muted-foreground">
                          {log.target.id}
                        </div>
                      </TableCell>
                      <TableCell
                        mobile="wide"
                        mobileLabel="Reason / Details"
                        className="max-w-80 px-3 py-3"
                      >
                        <p className="line-clamp-2 break-words">
                          {log.description}
                        </p>
                      </TableCell>
                      <TableCell mobile="action" className="px-3 py-3">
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
          <p className="mt-3 text-xs text-muted-foreground">
            Recorded actions are read-only. Deleted accounts remain identifiable
            in their audit history.
          </p>
        </>
      )}
    </main>
  )
}
