"use client"

import { SearchField } from "@/components/search-field"
import { StatusBadge } from "@/components/ui/status-badge"

import Link from "next/link"
import { useState } from "react"
import { EllipsisVertical, Eye, FileText } from "lucide-react"
import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableFrame,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useEventReports } from "@/features/events/hooks/use-events"
import { formatEventDate } from "@/features/events/lib/event-time"

function statusLabel(status: string) {
  if (status === "ARCHIVED") return "Finalized"
  return status.charAt(0) + status.slice(1).toLowerCase().replaceAll("_", " ")
}

export function EventReportsPage() {
  return (
    <PermissionGate permissions="events.read">
      <EventReportsContent />
    </PermissionGate>
  )
}

function EventReportsContent() {
  const permissions = usePermissions()
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState("ALL")
  const query = useEventReports(page, search, status)
  const result = query.data
  const hasFilters = Boolean(search.trim()) || status !== "ALL"

  return (
    <div className="space-y-6 p-4 md:p-6">
      <header className="space-y-1">
        <PageTitle icon={FileText}>Event Reports</PageTitle>
        <p className="text-sm text-muted-foreground">
          View submitted reports for events in your permission scope.
        </p>
      </header>

      <ListToolbar
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        className="rounded-lg border border-border bg-card p-3"
        primaryControl={
          <SearchField
            label="Search event reports"
            value={search}
            onChange={(value) => {
              setSearch(value)
              setPage(1)
            }}
          />
        }
      >
        <Select
          value={status}
          onValueChange={(value) => {
            setStatus(value ?? "ALL")
            setPage(1)
          }}
        >
          <SelectTrigger
            className="w-full sm:w-52"
            aria-label="Filter by event status"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">All event statuses</SelectItem>
            <SelectItem value="OPEN">Open</SelectItem>
            <SelectItem value="FULL">Full</SelectItem>
            <SelectItem value="COMPLETED">Completed</SelectItem>
            <SelectItem value="ARCHIVED">Finalized</SelectItem>
          </SelectContent>
        </Select>
        {hasFilters && (
          <Button
            variant="outline"
            onClick={() => {
              setSearch("")
              setStatus("ALL")
              setPage(1)
            }}
          >
            Clear filters
          </Button>
        )}
      </ListToolbar>

      {query.isPending ? (
        <div className="overflow-hidden rounded-lg border border-border">
          {Array.from({ length: 5 }, (_, index) => (
            <div
              key={index}
              className="border-b border-border p-4 last:border-0"
            >
              <Skeleton className="h-5 w-full max-w-2xl" />
            </div>
          ))}
        </div>
      ) : query.isError ? (
        <ListEmptyState
          title="Could not load event reports"
          description="Check your connection and try again."
          filtered={false}
          onReset={() => void query.refetch()}
          createAction={
            <Button variant="outline" onClick={() => void query.refetch()}>
              Try again
            </Button>
          }
        />
      ) : result?.data.length ? (
        <TableFrame>
          <Table responsive>
            <TableHeader>
              <TableRow className="bg-muted/40 hover:bg-muted/40">
                <TableHead>Event</TableHead>
                {permissions.can("events.manage_all") && (
                  <TableHead>Submitted by</TableHead>
                )}
                <TableHead>Event schedule</TableHead>
                <TableHead>Submitted</TableHead>
                <TableHead>Event status</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {result.data.map((report) => (
                <TableRow key={report.report_id}>
                  <TableCell mobile="title">
                    <div className="font-medium">{report.event_title}</div>
                    <div className="text-sm text-muted-foreground">
                      {report.event_type_name}
                    </div>
                  </TableCell>
                  {permissions.can("events.manage_all") && (
                    <TableCell mobileLabel="Submitted by">
                      {report.submitted_by_name}
                    </TableCell>
                  )}
                  <TableCell
                    mobile="wide"
                    mobileLabel="Event schedule"
                    className="min-w-44"
                  >
                    <div>
                      Starts{" "}
                      {formatEventDate(
                        report.event_start_at,
                        report.timezone_name,
                        {
                          year: "numeric",
                          month: "short",
                          day: "numeric",
                          hour: "numeric",
                          minute: "2-digit",
                        }
                      )}
                    </div>
                    <div className="text-sm text-muted-foreground">
                      Ends{" "}
                      {formatEventDate(
                        report.event_end_at,
                        report.timezone_name,
                        {
                          year: "numeric",
                          month: "short",
                          day: "numeric",
                          hour: "numeric",
                          minute: "2-digit",
                        }
                      )}
                    </div>
                  </TableCell>
                  <TableCell mobileLabel="Submitted">
                    {formatEventDate(report.submitted_at, report.timezone_name)}
                  </TableCell>
                  <TableCell mobile="status">
                    <StatusBadge>
                      {statusLabel(report.event_status)}
                    </StatusBadge>
                  </TableCell>
                  <TableCell mobile="action" className="text-right">
                    <DropdownMenu>
                      <DropdownMenuTrigger
                        render={
                          <Button
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Actions for ${report.event_title}`}
                          />
                        }
                      >
                        <EllipsisVertical className="size-4" />
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem
                          render={
                            <Link
                              href={`/dashboard/events/${encodeURIComponent(report.event_id)}?tab=report`}
                            />
                          }
                        >
                          <Eye className="size-4" />
                          View report
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <DataTablePagination
            page={result.meta.page}
            pageSize={result.meta.page_size}
            totalItems={result.meta.total_items}
            onPageChange={setPage}
          />
        </TableFrame>
      ) : (
        <ListEmptyState
          title={
            hasFilters
              ? "No reports match these filters"
              : "No submitted reports yet"
          }
          description={
            hasFilters
              ? "Try changing the search or event status filter."
              : "Submitted event reports within your permission scope will appear here."
          }
          filtered={hasFilters}
          onReset={() => {
            setSearch("")
            setStatus("ALL")
            setPage(1)
          }}
        />
      )}
    </div>
  )
}
