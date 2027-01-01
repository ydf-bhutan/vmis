"use client"

import { BannerPattern } from "@/components/banner-pattern"
import { SearchField } from "@/components/search-field"
import { StatusBadge } from "@/components/ui/status-badge"

import Link from "next/link"
import { useState } from "react"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import type { EventReportScope } from "@/features/events/api/events-api"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useReportReturn } from "@/features/events/hooks/use-report-return"
import {
  EllipsisVertical,
  Eye,
  FileText,
  Undo2,
  Pencil,
  CalendarCheck,
  FilePlus,
  FilePen,
  FileCheck,
} from "lucide-react"
import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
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
import { useRouter } from "next/navigation"
import { richTextToPlainText } from "@/lib/description"
import {
  useEventReports,
  useEventReportSummary,
} from "@/features/events/hooks/use-events"
import { formatEventDate } from "@/features/events/lib/event-time"

const reportStatusLabels = new Map([
  ["ALL", "All reports"],
  ["NOT_SUBMITTED", "Not submitted"],
  ["DRAFT", "Draft"],
  ["SUBMITTED", "Submitted"],
  ["RETURNED", "Returned for corrections"],
])

const cards = [
  {
    status: "ALL",
    key: "total",
    label: "Completed events",
    icon: CalendarCheck,
  },
  {
    status: "NOT_SUBMITTED",
    key: "not_submitted",
    label: "Not submitted",
    icon: FilePlus,
  },
  { status: "DRAFT", key: "draft", label: "Draft", icon: FilePen },
  {
    status: "SUBMITTED",
    key: "submitted",
    label: "Submitted",
    icon: FileCheck,
  },
  { status: "RETURNED", key: "returned", label: "Returned", icon: Undo2 },
] as const

const statusStyles = new Map([
  ["NOT_SUBMITTED", "border-border bg-card text-foreground"],
  ["DRAFT", "border-border bg-card text-foreground"],
  ["RETURNED", "border-border bg-card text-foreground"],
  ["SUBMITTED", "border-border bg-card text-foreground"],
])

const actionLabels = new Map([
  ["NOT_SUBMITTED", "Write report"],
  ["DRAFT", "Continue editing"],
  ["RETURNED", "Make corrections"],
])

export function EventReportsPage() {
  return (
    <PermissionGate permissions="events.read">
      <EventReportsContent />
    </PermissionGate>
  )
}

function EventReportsContent() {
  const router = useRouter()
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState("ALL")
  const access = usePermissions()
  const canSeeOtherEvents = access.can(
    ["events.manage_all", "events.approve"],
    "any"
  )
  const [scopeChoice, setScopeChoice] = useState<EventReportScope>("mine")
  const scope: EventReportScope = canSeeOtherEvents ? scopeChoice : "all"
  const query = useEventReports(page, search, status, scope)
  const summary = useEventReportSummary(search, scope, true)
  function filterStatus(value: string) {
    setStatus(value)
    setPage(1)
  }
  const { openReturn, returnDialog } = useReportReturn(query.refetch)
  const result = query.data
  const hasFilters = Boolean(search.trim()) || status !== "ALL"

  return (
    <div className="space-y-6 p-4 md:p-6">
      {returnDialog}
      <header className="space-y-1">
        <PageTitle icon={FileText}>Event reports</PageTitle>
        <p className="text-sm text-muted-foreground">
          Track reports for completed events and follow up on missing reports or
          corrections.
        </p>
      </header>
      {canSeeOtherEvents && (
        <Tabs
          value={scope}
          onValueChange={(value) => {
            setScopeChoice(value as EventReportScope)
            setPage(1)
          }}
        >
          <TabsList aria-label="Events to show">
            <TabsTrigger value="mine">My events</TabsTrigger>
            <TabsTrigger value="all">All events</TabsTrigger>
          </TabsList>
        </Tabs>
      )}
      <section
        aria-label="Filter reports by status"
        className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5"
      >
        {cards.map(({ key, label, icon: Icon }) => (
          <Card
            key={key}
            className="relative min-h-28 gap-2 rounded-xl border border-border bg-card p-3 shadow-none ring-0"
          >
            <BannerPattern variant="part" />
            <CardHeader className="relative flex flex-row items-start gap-2 p-0">
              <Icon
                aria-hidden
                className="mt-0.5 size-4 shrink-0 text-muted-foreground"
              />
              <CardTitle className="text-sm font-normal text-muted-foreground">
                {label}
              </CardTitle>
            </CardHeader>
            <CardContent className="relative min-h-7 p-0">
              {summary.isPending ? (
                <Skeleton className="mt-1 h-6 w-10" />
              ) : (
                <p className="mt-1 min-w-10 text-xl font-semibold tabular-nums">
                  {summary.data?.[key] ?? "\u2014"}
                </p>
              )}
            </CardContent>
          </Card>
        ))}
      </section>

      <ListToolbar
        onRefresh={() => {
          void query.refetch()
          void summary.refetch()
        }}
        refreshing={query.isFetching || summary.isFetching}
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
          onValueChange={(value) => filterStatus(value ?? "ALL")}
        >
          <SelectTrigger
            className="w-full sm:w-64"
            aria-label="Filter by report status"
          >
            <SelectValue>
              {reportStatusLabels.get(status) ?? "Unknown"}
            </SelectValue>
          </SelectTrigger>
          <SelectContent>
            {Array.from(reportStatusLabels, ([value, label]) => (
              <SelectItem key={value} value={value}>
                {label}
              </SelectItem>
            ))}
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
                <TableHead>Event title</TableHead>
                <TableHead>Event type</TableHead>
                <TableHead>Event date</TableHead>
                <TableHead>Location</TableHead>
                <TableHead>Report status</TableHead>
                <TableHead>Submitted date</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {result.data.map((report) => (
                <TableRow
                  key={report.event_id}
                  className={report.can_open ? "cursor-pointer" : undefined}
                  onClick={(event) => {
                    if (!report.can_open) return
                    if (
                      event.target instanceof Element &&
                      event.target.closest(
                        "button, a, [role=menu], [role=menuitem]"
                      )
                    )
                      return
                    router.push(
                      `/dashboard/events/${encodeURIComponent(report.event_id)}?tab=report`
                    )
                  }}
                >
                  <TableCell mobile="title">
                    {report.can_open ? (
                      <Link
                        className="font-medium hover:underline"
                        href={`/dashboard/events/${encodeURIComponent(report.event_id)}?tab=report`}
                      >
                        {report.event_title}
                      </Link>
                    ) : (
                      <span className="font-medium">{report.event_title}</span>
                    )}
                    {report.submitted_by_name && (
                      <div className="text-sm text-muted-foreground">
                        {report.submitted_by_name}
                      </div>
                    )}
                  </TableCell>
                  <TableCell mobileLabel="Event type">
                    {report.event_type_name}
                  </TableCell>
                  <TableCell mobileLabel="Event date">
                    {formatEventDate(
                      report.event_start_at,
                      report.timezone_name,
                      { month: "short", day: "numeric", year: "numeric" }
                    )}
                  </TableCell>
                  <TableCell
                    mobileLabel="Location"
                    className="max-w-64 break-words whitespace-normal"
                  >
                    {richTextToPlainText(report.location ?? "") || "\u2014"}
                  </TableCell>
                  <TableCell mobile="status">
                    <StatusBadge
                      className={statusStyles.get(
                        report.report_status === "APPROVED"
                          ? "SUBMITTED"
                          : report.report_status
                      )}
                    >
                      {report.report_status === "APPROVED"
                        ? "Submitted"
                        : (reportStatusLabels.get(report.report_status) ??
                          "Unknown")}
                    </StatusBadge>
                  </TableCell>
                  <TableCell mobileLabel="Submitted date">
                    {!report.submitted_at
                      ? "—"
                      : formatEventDate(
                          report.submitted_at,
                          report.timezone_name
                        )}
                  </TableCell>
                  <TableCell mobile="action" className="text-right">
                    {report.can_open ? (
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
                            {report.can_edit &&
                            actionLabels.has(report.report_status) ? (
                              <>
                                <Pencil className="size-4" />
                                {actionLabels.get(report.report_status)}
                              </>
                            ) : (
                              <>
                                <Eye className="size-4" />
                                View report
                              </>
                            )}
                          </DropdownMenuItem>
                          {report.can_return && (
                            <DropdownMenuItem
                              onClick={(event) => {
                                event.stopPropagation()
                                if (!report.report_id || !report.submitted_at)
                                  return
                                openReturn(
                                  report.report_id,
                                  report.submitted_at,
                                  report.event_title
                                )
                              }}
                            >
                              <Undo2 className="size-4" />
                              Return for changes
                            </DropdownMenuItem>
                          )}
                        </DropdownMenuContent>
                      </DropdownMenu>
                    ) : (
                      <span className="text-muted-foreground">&mdash;</span>
                    )}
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
              : "No completed events yet"
          }
          description={
            hasFilters
              ? "Try changing the search or report status filter."
              : "Events will appear here after they finish."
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
