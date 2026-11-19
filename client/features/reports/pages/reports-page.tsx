"use client"

import Link from "next/link"
import { useEffect, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { Download, FileText, Search } from "lucide-react"
import { ListEmptyState } from "@/components/empty-state"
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
import { Input } from "@/components/ui/input"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { reportingRole } from "@/features/dashboard/lib/navigation"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  defaultReportFilters,
  ReportFiltersBar,
} from "../components/report-filters"
import { ReportVisualizations } from "../components/report-visualizations"
import { exportReportRows, transitionReport } from "../api"
import { useReportRows, useReportsOverview } from "../hooks"
import type {
  ReportFilters,
  ReportKind,
  ReportPageKind,
  ReportMetric,
  ReportRow,
} from "../types"

const definitions = {
  overview: {
    title: "Reports Overview",
    description:
      "See event activity, volunteer participation, and available coordinator reports across VMIS.",
    metrics: [
      "total_events",
      "unique_participants",
      "submitted_reports",
      "pending_reports",
    ],
  },
  volunteers: {
    title: "Volunteer Participation",
    description:
      "Review event participation without duplicating volunteer profile management.",
    metrics: [
      "unique_participants",
      "attendance",
      "registrations",
      "attendance_rate",
    ],
  },
  clusters: {
    title: "Cluster Reports",
    description:
      "Review activity evidence submitted by School/Cluster Coordinators.",
    metrics: ["submitted_reports", "pending_reports", "returned_reports"],
  },
  dzongkhags: {
    title: "Dzongkhag Reports",
    description:
      "Review activity evidence submitted by Dzongkhag Coordinators.",
    metrics: ["submitted_reports", "pending_reports", "approved_reports"],
  },
  events: {
    title: "Event & Activity Reports",
    description:
      "Verify activities recorded in VMIS and their actual volunteer participation.",
    metrics: [
      "total_events",
      "completed_events",
      "registrations",
      "attendance",
    ],
  },
  submissions: {
    title: "Report Submissions",
    description: "Review submitted, pending, approved, and returned reports.",
    metrics: [
      "submitted_reports",
      "pending_reports",
      "approved_reports",
      "returned_reports",
    ],
  },
  consolidated: {
    title: "Consolidated Reports",
    description:
      "Review source reports and system records available for an overall YDF report. Narrative content is never generated without evidence.",
    metrics: [
      "completed_events",
      "unique_participants",
      "submitted_reports",
      "pending_reports",
    ],
  },
  "my-reports": {
    title: "My Reports",
    description:
      "Create, manage, submit, and track reports for your assigned Schools/Clusters.",
    metrics: [
      "submitted_reports",
      "pending_reports",
      "returned_reports",
      "draft_reports",
    ],
  },
} as const

function formatMetric(metric: ReportMetric) {
  if (metric.unit === "percent") return `${metric.value.toLocaleString()}%`
  if (metric.unit === "hours") return `${metric.value.toLocaleString()} h`
  return metric.value.toLocaleString()
}

export function ReportsPage({
  kind = "overview",
}: {
  kind?: ReportPageKind | "overview"
}) {
  return (
    <PermissionGate permissions="reports.read">
      <ReportsContent kind={kind} />
    </PermissionGate>
  )
}

function ReportsContent({ kind }: { kind: ReportPageKind | "overview" }) {
  const role = reportingRole(new Set(useCurrentUser().data?.role_codes ?? []))
  const baseDefinition = definitions[kind]
  const definition =
    kind === "events" && role !== "ADMIN"
      ? { ...baseDefinition, title: "Event Reports" }
      : baseDefinition
  const dataKind: ReportKind =
    kind === "overview" ? "events" : kind === "my-reports" ? "mine" : kind
  const [filters, setFilters] = useState<ReportFilters>(() => {
    if (typeof window === "undefined") return defaultReportFilters()
    try {
      const saved = sessionStorage.getItem("vmis-report-filters")
      return saved
        ? { ...defaultReportFilters(), ...JSON.parse(saved) }
        : defaultReportFilters()
    } catch {
      return defaultReportFilters()
    }
  })
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(20)
  const [search, setSearch] = useState("")
  const overview = useReportsOverview(filters)
  const rows = useReportRows(dataKind, page, pageSize, search, "desc", filters)
  const metrics =
    overview.data?.metrics.filter(
      (metric) =>
        !definition.metrics.length ||
        (definition.metrics as readonly string[]).includes(metric.key)
    ) ?? []
  useEffect(() => {
    sessionStorage.setItem("vmis-report-filters", JSON.stringify(filters))
  }, [filters])

  return (
    <div className="mx-auto w-full max-w-[1500px] space-y-6 p-5 sm:p-7 lg:p-8">
      <header className="space-y-1">
        <PageTitle icon={FileText}>{definition.title}</PageTitle>
        <p className="text-sm text-muted-foreground">
          {definition.description}
        </p>
      </header>
      <ReportFiltersBar
        filters={filters}
        options={overview.data?.options}
        onChange={(next) => {
          setFilters(next)
          setPage(1)
        }}
      />
      {overview.isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 8 }, (_, i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
      ) : overview.isError ? (
        <ListEmptyState
          title="Could not load reports"
          description="Check your connection and try again."
          filtered={false}
          onReset={() => void overview.refetch()}
          createAction={
            <Button variant="outline" onClick={() => void overview.refetch()}>
              Try again
            </Button>
          }
        />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {metrics.map((metric) => (
              <Card key={metric.key}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    {metric.label}
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-semibold tabular-nums">
                    {formatMetric(metric)}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {filters.date_from} to {filters.date_to}
                  </p>
                </CardContent>
              </Card>
            ))}
          </div>
          <ReportVisualizations kind={kind} data={overview.data} role={role} />
          <InsightSummary data={overview.data} />
        </>
      )}
      {kind === "overview" && overview.data && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Activities requiring attention</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {overview.data.attention.map((item) => (
                <Link
                  key={item.key}
                  href={item.href}
                  className="flex items-center justify-between rounded-md border p-3 text-sm hover:bg-muted"
                >
                  <span>{item.label}</span>
                  <span className="font-semibold tabular-nums">
                    {item.count}
                  </span>
                </Link>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Recent completed events</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {overview.data.recent_completed_events.length ? (
                overview.data.recent_completed_events.map((item) => (
                  <Link
                    key={item.id}
                    href={`/dashboard/events/${item.id}`}
                    className="block rounded-md border p-3 hover:bg-muted"
                  >
                    <span className="font-medium">{item.title}</span>
                    <span className="mt-1 block text-xs text-muted-foreground">
                      {item.attendance} attended from {item.registrations}{" "}
                      registrations
                    </span>
                  </Link>
                ))
              ) : (
                <p className="text-sm text-muted-foreground">
                  No completed events in this period.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      )}
      {kind !== "overview" && (
        <ReportTableArea
          kind={dataKind}
          search={search}
          setSearch={(value: string) => {
            setSearch(value)
            setPage(1)
          }}
          pageSize={pageSize}
          setPageSize={(value: number) => {
            setPageSize(value)
            setPage(1)
          }}
          query={rows}
          filters={filters}
          title={definition.title}
          setPage={setPage}
        />
      )}
    </div>
  )
}

function InsightSummary({
  data,
}: {
  data: import("../types").ReportsOverview
}) {
  const metrics = Object.fromEntries(
    data.metrics.map((metric) => [metric.key, metric.value])
  )
  const topCategory = data.events_by_category[0]
  const activeIntervals = data.trends.filter(
    (point) => point.participation > 0 || point.events > 0
  )
  const firstInterval = activeIntervals[0]
  const latestInterval = activeIntervals.at(-1)
  const participationChange =
    firstInterval && latestInterval && firstInterval !== latestInterval
      ? latestInterval.participation - firstInterval.participation
      : null
  const insights = [
    metrics.attendance && metrics.registrations
      ? `${metrics.attendance.toLocaleString()} of ${metrics.registrations.toLocaleString()} registrations were recorded as present.`
      : null,
    topCategory
      ? `${topCategory.label} recorded the most events in this period (${topCategory.value.toLocaleString()}).`
      : null,
    participationChange !== null
      ? `Participation ${participationChange >= 0 ? "increased" : "decreased"} by ${Math.abs(participationChange).toLocaleString()} from ${firstInterval?.period} to ${latestInterval?.period}.`
      : null,
    metrics.submitted_reports
      ? `${metrics.submitted_reports.toLocaleString()} event reports were submitted for the selected period.`
      : null,
  ]
    .filter((value): value is string => Boolean(value))
    .slice(0, 3)
  if (!insights.length) return null
  return (
    <Card>
      <CardHeader>
        <CardTitle>At-a-glance insights</CardTitle>
      </CardHeader>
      <CardContent>
        <ul className="space-y-2 text-sm text-muted-foreground">
          {insights.map((insight) => (
            <li key={insight}>• {insight}</li>
          ))}
        </ul>
      </CardContent>
    </Card>
  )
}

function ReportTableArea({
  kind,
  search,
  setSearch,
  pageSize,
  setPageSize,
  query,
  filters,
  title,
  setPage,
}: {
  kind: ReportKind
  search: string
  setSearch: (value: string) => void
  pageSize: number
  setPageSize: (value: number) => void
  query: ReturnType<typeof useReportRows>
  filters: ReportFilters
  title: string
  setPage: (page: number) => void
}) {
  const [exporting, setExporting] = useState(false)
  const queryClient = useQueryClient()
  const [returning, setReturning] = useState<ReportRow | null>(null)
  const [returnReason, setReturnReason] = useState("")
  const workflow = useMutation({
    mutationFn: (input: {
      row: ReportRow
      action: "FORWARD" | "RETURN" | "APPROVE" | "RESUBMIT"
      comment?: string
    }) => transitionReport(input.row.report_id!, input.action, input.comment),
    onSuccess: async (_result, input) => {
      toast.success(
        input.action === "FORWARD"
          ? "Report forwarded to the Administrator."
          : input.action === "APPROVE"
            ? "Report approved."
            : input.action === "RETURN"
              ? "Report returned for changes."
              : "Report resubmitted."
      )
      setReturning(null)
      setReturnReason("")
      await queryClient.invalidateQueries({ queryKey: ["reports"] })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error ? error.message : "Could not update the report."
      ),
  })
  const download = (blob: Blob, filename: string) => {
    const href = URL.createObjectURL(blob)
    const anchor = document.createElement("a")
    anchor.href = href
    anchor.download = filename
    anchor.click()
    URL.revokeObjectURL(href)
  }
  const exportAs = async (format: "csv" | "excel" | "pdf") => {
    setExporting(true)
    try {
      const blob = await exportReportRows(kind, search, filters)
      if (format === "csv") download(blob, `vmis-${kind}-report.csv`)
      else if (format === "excel")
        download(
          new Blob([await blob.text()], { type: "application/vnd.ms-excel" }),
          `vmis-${kind}-report.xls`
        )
      else {
        const { jsPDF } = await import("jspdf")
        const document = new jsPDF({ orientation: "landscape" })
        document.setFontSize(16)
        document.text(title, 14, 16)
        document.setFontSize(9)
        document.text(`${filters.date_from} to ${filters.date_to}`, 14, 23)
        const lines = document.splitTextToSize(await blob.text(), 265)
        document.text(lines.slice(0, 45), 14, 31)
        document.save(`vmis-${kind}-report.pdf`)
      }
    } catch {
      toast.error("The report export could not be created.")
    } finally {
      setExporting(false)
    }
  }
  const detailHref = (row: ReportRow) =>
    kind === "volunteers"
      ? `/dashboard/volunteers/${row.id}`
      : `/dashboard/events/${row.id}${kind === "events" ? "" : "?tab=report"}`
  const content = (
    <>
      <div className="flex flex-col gap-3 rounded-lg border bg-card p-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            aria-label={`Search ${kind} reports`}
            className="pl-9"
            placeholder={`Search ${kind}...`}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>
        <Select
          value={String(pageSize)}
          onValueChange={(value) => setPageSize(Number(value))}
        >
          <SelectTrigger className="w-full sm:w-36" aria-label="Rows per page">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {[10, 20, 50, 100].map((size) => (
              <SelectItem key={size} value={String(size)}>
                {size} rows
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <DropdownMenu>
          <DropdownMenuTrigger
            render={<Button variant="outline" disabled={exporting} />}
          >
            <Download />
            {exporting ? "Exporting..." : "Export"}
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onClick={() => void exportAs("pdf")}>
              Export PDF
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => void exportAs("excel")}>
              Export Excel
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => void exportAs("csv")}>
              Export CSV
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
      {query.isPending ? (
        <Skeleton className="h-72" />
      ) : query.isError ? (
        <ListEmptyState
          title="Could not load report records"
          description="Try again."
          filtered={false}
          onReset={() => void query.refetch()}
          createAction={
            <Button variant="outline" onClick={() => void query.refetch()}>
              Try again
            </Button>
          }
        />
      ) : query.data?.data.length ? (
        <div className="overflow-hidden rounded-lg border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Context</TableHead>
                <TableHead>Status</TableHead>
                {Object.keys(query.data.data[0].values).map((key: string) => (
                  <TableHead
                    key={key}
                    className={
                      [
                        "activities",
                        "achievements",
                        "outcomes",
                        "challenges",
                        "report_status",
                      ].includes(key)
                        ? "min-w-52"
                        : "text-right"
                    }
                  >
                    {key.replaceAll("_", " ")}
                  </TableHead>
                ))}
                {query.data.data.some((row) => row.actions.length > 0) && (
                  <TableHead className="text-right">Actions</TableHead>
                )}
              </TableRow>
            </TableHeader>
            <TableBody>
              {query.data.data.map((row: ReportRow) => (
                <TableRow
                  key={`${row.report_id ?? row.id}-${row.secondary ?? ""}`}
                >
                  <TableCell className="font-medium">
                    <Link className="hover:underline" href={detailHref(row)}>
                      {row.primary}
                    </Link>
                  </TableCell>
                  <TableCell>{row.secondary ?? "—"}</TableCell>
                  <TableCell>
                    {row.status ? (
                      <StatusBadge>
                        {row.status.replaceAll("_", " ")}
                      </StatusBadge>
                    ) : (
                      "—"
                    )}
                  </TableCell>
                  {Object.entries(row.values).map(
                    ([key, value]: [string, number | string | null]) => (
                      <TableCell
                        key={key}
                        className={
                          [
                            "activities",
                            "achievements",
                            "outcomes",
                            "challenges",
                            "report_status",
                          ].includes(key)
                            ? "max-w-72 whitespace-normal"
                            : "text-right tabular-nums"
                        }
                      >
                        {value ?? "—"}
                      </TableCell>
                    )
                  )}
                  {query.data.data.some((item) => item.actions.length > 0) && (
                    <TableCell className="text-right">
                      <div className="flex justify-end gap-2">
                        {row.actions.map((action) => (
                          <Button
                            key={action}
                            size="sm"
                            variant={
                              action === "RETURN" ? "outline" : "default"
                            }
                            disabled={workflow.isPending}
                            onClick={() => {
                              if (action === "RETURN") setReturning(row)
                              else workflow.mutate({ row, action })
                            }}
                          >
                            {action === "FORWARD"
                              ? "Forward"
                              : action === "RESUBMIT"
                                ? "Resubmit"
                                : action[0] + action.slice(1).toLowerCase()}
                          </Button>
                        ))}
                      </div>
                    </TableCell>
                  )}
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <DataTablePagination
            page={query.data.meta.page}
            pageSize={query.data.meta.page_size}
            totalItems={query.data.meta.total_items}
            onPageChange={setPage}
          />
        </div>
      ) : (
        <ListEmptyState
          title="No report records"
          description={
            search
              ? "No records match this search."
              : "Records will appear when matching activity exists."
          }
          filtered={Boolean(search)}
          onReset={() => setSearch("")}
        />
      )}
    </>
  )
  return (
    <section className="space-y-4">
      {content}
      <Dialog
        open={Boolean(returning)}
        onOpenChange={(open) => !open && setReturning(null)}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Return report</DialogTitle>
            <DialogDescription>
              Explain what must be corrected before this report is resubmitted.
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-2">
            <Label htmlFor="report-return-reason">Reason</Label>
            <Textarea
              id="report-return-reason"
              value={returnReason}
              onChange={(event) => setReturnReason(event.target.value)}
              maxLength={2000}
            />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setReturning(null)}>
              Cancel
            </Button>
            <Button
              disabled={returnReason.trim().length < 3 || workflow.isPending}
              onClick={() =>
                returning &&
                workflow.mutate({
                  row: returning,
                  action: "RETURN",
                  comment: returnReason.trim(),
                })
              }
            >
              Return report
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  )
}
