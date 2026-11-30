"use client"

import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { Suspense, useEffect, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { Download, FileText, Search } from "lucide-react"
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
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
import { ConsolidatedReportEditor } from "../components/consolidated-report-editor"
import { SystemReportsSection } from "../components/system-reports-section"
import { YviaPeriodSection } from "../components/yvia-period-section"
import { AnnualWorkPlanSection } from "../components/annual-work-plan-section"
import { UpshiftReportSection } from "../components/upshift-report-section"
import { activityContext } from "../components/ask-vimo-report"
import { useOptionalAssistantSession } from "@/features/assistant/components/assistant-session"
import { usePathname } from "next/navigation"
import {
  exportReportRows,
  getConsolidatedReport,
  transitionConsolidatedReport,
  transitionReport,
} from "../api"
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
      "completed_events",
      "reports_due",
      "attendance_rate",
    ],
  },
  volunteers: {
    title: "Volunteer Participation",
    description:
      "Review event participation without duplicating volunteer profile management.",
    metrics: ["total_events", "completed_events", "reports_due"],
  },
  schools: {
    title: "School Reports",
    description:
      "Review assigned school activities, verified attendance, achievements and participation gaps.",
    metrics: ["total_events", "completed_events", "reports_due"],
  },
  skills: {
    title: "Skills & Achievements",
    description:
      "Review verified volunteer skills, achievements and issued event certificates.",
    metrics: ["total_events", "completed_events"],
  },
  clusters: {
    title: "Cluster Reports",
    description:
      "Cluster- and school-wise events, volunteer participation, verified attendance, and reporting completion.",
    metrics: [
      "total_events",
      "completed_events",
      "participating_organizations",
      "reports_due",
    ],
  },
  dzongkhags: {
    title: "Dzongkhag Reports",
    description:
      "Dzongkhag-wise event activities, participating schools, consolidated submissions, and reporting completion.",
    metrics: [
      "total_events",
      "completed_events",
      "participating_organizations",
    ],
  },
  events: {
    title: "Event & Activity Reports",
    description:
      "Verify activities recorded in VMIS and their actual volunteer participation.",
    metrics: ["total_events", "completed_events", "reports_due"],
  },
  submissions: {
    title: "Report Submissions",
    description: "Review submitted, pending, approved, and returned reports.",
    metrics: ["total_events", "completed_events", "reports_due"],
  },
  consolidated: {
    title: "Consolidated Reports",
    description:
      "Review source reports and system records available for an overall YDF report. Narrative content is never generated without evidence.",
    metrics: ["completed_events", "participating_organizations"],
  },
  "my-reports": {
    title: "My Reports",
    description:
      "Create, manage, submit, and track reports for your assigned Schools/Clusters.",
    metrics: ["total_events", "completed_events", "reports_due"],
  },
  system: {
    title: "System Reports",
    description:
      "Generate evidence-based summaries from VMIS records, add Administrator analysis, and save or export reports.",
    metrics: [
      "total_events",
      "completed_events",
      "reports_due",
      "participating_organizations",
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
      <Suspense fallback={<Skeleton className="m-5 h-56" />}>
        <ReportsRouteContent kind={kind} />
      </Suspense>
    </PermissionGate>
  )
}

function ReportsRouteContent({ kind }: { kind: ReportPageKind | "overview" }) {
  const search = useSearchParams().toString()
  return (
    <ReportsContent
      key={`${kind}:${search}`}
      kind={kind}
      searchParams={search}
    />
  )
}

function reportLinkFilters(params: URLSearchParams): ReportFilters | undefined {
  const dateFrom = params.get("date_from")
  const dateTo = params.get("date_to")
  const isoDate = /^(?:19\d{2}|20\d{2}|2100)-\d{2}-\d{2}$/
  if (!dateFrom || !dateTo || !isoDate.test(dateFrom) || !isoDate.test(dateTo))
    return
  const days = (Date.parse(dateTo) - Date.parse(dateFrom)) / 86400000
  if (!Number.isFinite(days) || days < 0 || days > 365) return
  const filters = defaultReportFilters()
  filters.date_from = dateFrom
  filters.date_to = dateTo
  const period = params.get("period")
  if (
    period === "daily" ||
    period === "weekly" ||
    period === "monthly" ||
    period === "yearly"
  ) {
    filters.period = period
  }
  const identifier = /^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i
  for (const key of [
    "organization_id",
    "dzongkhag_id",
    "event_type_id",
  ] as const) {
    const value = params.get(key)
    if (value && identifier.test(value)) filters[key] = value
  }
  const status = params.get("event_status")
  if (
    status &&
    /^(DRAFT|PENDING_APPROVAL|OPEN|REJECTED|COMPLETED|CANCELLED|ARCHIVED)$/.test(
      status
    )
  ) {
    filters.event_status = status
  }
  return filters
}

function ReportsContent({
  kind,
  searchParams,
}: {
  kind: ReportPageKind | "overview"
  searchParams: string
}) {
  const params = new URLSearchParams(searchParams)
  const planYear = Number(params.get("year"))
  const reportMonth = params.get("month") ?? ""
  const pathname = usePathname()
  const setPageReportContext =
    useOptionalAssistantSession()?.setPageReportContext
  const [reportTab, setReportTab] = useState(
    params.get("report") === "upshift" ? "upshift" : "yvia"
  )
  const [upshiftMonth, setUpshiftMonth] = useState(reportMonth)
  const role = reportingRole(new Set(useCurrentUser().data?.role_codes ?? []))
  const baseDefinition = definitions[kind]
  const definition =
    kind === "consolidated" && role === "DZONGKHAG_COORDINATOR"
      ? {
          ...baseDefinition,
          title: "My Reports",
          description:
            "Write, save, submit, and track your Dzongkhag report using eligible Cluster submissions.",
        }
      : baseDefinition
  const dataKind: ReportKind =
    kind === "overview" || kind === "system"
      ? "events"
      : kind === "my-reports"
        ? "mine"
        : kind
  const [filters, setFilters] = useState<ReportFilters>(() => {
    const linkedFilters = reportLinkFilters(params)
    if (linkedFilters) return linkedFilters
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
  const reportFilters =
    kind === "skills"
      ? {
          ...filters,
          organization_id: "",
          dzongkhag_id: "",
          event_type_id: "",
          event_status: "",
        }
      : filters
  const overview = useReportsOverview(reportFilters)
  const rows = useReportRows(
    dataKind,
    page,
    pageSize,
    search,
    "desc",
    reportFilters,
    kind !== "system"
  )
  const consolidatedRows = useReportRows(
    "consolidated",
    page,
    pageSize,
    search,
    "desc",
    filters,
    kind === "submissions" && role === "ADMIN"
  )
  const metrics =
    kind === "overview" || kind === "system"
      ? (overview.data?.metrics.filter(
          (metric) =>
            !definition.metrics.length ||
            (definition.metrics as readonly string[]).includes(metric.key)
        ) ?? [])
      : []
  useEffect(() => {
    if (!setPageReportContext || !pathname || !role || kind === "skills") return
    const isProgrammePage =
      (kind === "my-reports" && role === "CLUSTER_COORDINATOR") ||
      (kind === "clusters" && role === "DZONGKHAG_COORDINATOR") ||
      (kind === "submissions" && role === "ADMIN")
    const dataset = isProgrammePage
      ? (reportTab as "yvia" | "upshift")
      : "activity"
    let context = activityContext(filters, dataset)
    if (dataset === "upshift") {
      const month = upshiftMonth || filters.date_from.slice(0, 7)
      if (/^\d{4}-(0[1-9]|1[0-2])$/.test(month)) {
        const [year, number] = month.split("-").map(Number)
        context = {
          ...context,
          date_from: `${month}-01`,
          date_to: `${month}-${new Date(Date.UTC(year, number, 0)).getUTCDate()}`,
        }
      }
    }
    setPageReportContext({ pathname, context })
    return () => setPageReportContext(null)
  }, [
    setPageReportContext,
    pathname,
    role,
    kind,
    reportTab,
    upshiftMonth,
    filters,
  ])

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
        showContextFilters={kind !== "skills"}
        onChange={(next) => {
          setFilters(next)
          setPage(1)
        }}
      />
      {overview.isPending ? (
        kind === "overview" || kind === "system" ? (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {Array.from({ length: 4 }, (_, i) => (
              <Skeleton key={i} className="h-28" />
            ))}
          </div>
        ) : (
          <Skeleton className="h-56 w-full" />
        )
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
                <CardHeader>
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    {metric.label}
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-semibold tabular-nums">
                    {formatMetric(metric)}
                  </p>
                </CardContent>
              </Card>
            ))}
          </div>
          {kind === "overview" && role === "DZONGKHAG_COORDINATOR" ? (
            <Tabs defaultValue="system" className="space-y-4">
              <TabsList>
                <TabsTrigger value="system">System Report</TabsTrigger>
                <TabsTrigger value="cumulative">
                  Cumulative Cluster Report
                </TabsTrigger>
              </TabsList>
              <TabsContent value="system">
                <ReportVisualizations
                  kind="overview"
                  data={overview.data}
                  role={role}
                />
              </TabsContent>
              <TabsContent value="cumulative">
                <ReportVisualizations
                  kind="clusters"
                  data={overview.data}
                  role={role}
                />
              </TabsContent>
            </Tabs>
          ) : (
            <ReportVisualizations
              kind={kind}
              data={overview.data}
              role={role}
            />
          )}
        </>
      )}
      {kind === "overview" && overview.data && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Activities requiring attention</CardTitle>
            </CardHeader>
            <CardContent className="divide-y">
              {overview.data.attention.map((item) => (
                <Link
                  key={item.key}
                  href={item.href}
                  className="flex items-center justify-between gap-3 py-3 text-sm first:pt-0 last:pb-0 hover:text-primary"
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
            <CardContent className="divide-y">
              {overview.data.recent_completed_events.length ? (
                overview.data.recent_completed_events.map((item) => (
                  <Link
                    key={item.id}
                    href={`/dashboard/events/${item.id}`}
                    className="block py-3 first:pt-0 last:pb-0 hover:text-primary"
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
      {kind === "consolidated" && role === "DZONGKHAG_COORDINATOR" && (
        <ConsolidatedReportEditor filters={filters} />
      )}
      {kind === "system" && role === "ADMIN" && (
        <SystemReportsSection filters={filters} />
      )}
      {kind === "system" && role === "ADMIN" && (
        <AnnualWorkPlanSection
          initialYear={
            Number.isInteger(planYear) && planYear >= 2000 && planYear <= 2100
              ? planYear
              : undefined
          }
        />
      )}
      {((kind === "my-reports" && role === "CLUSTER_COORDINATOR") ||
        (kind === "clusters" && role === "DZONGKHAG_COORDINATOR") ||
        (kind === "submissions" && role === "ADMIN")) && (
        <Tabs
          value={reportTab}
          onValueChange={(value) => {
            if (value === "yvia" || value === "upshift") setReportTab(value)
          }}
        >
          <TabsList>
            <TabsTrigger value="yvia">Y-VIA progress</TabsTrigger>
            <TabsTrigger value="upshift">UPSHIFT</TabsTrigger>
          </TabsList>
          <TabsContent value="yvia">
            <YviaPeriodSection
              filters={reportFilters}
              onSelect={(period) => {
                setFilters((current) => ({ ...current, ...period }))
                setPage(1)
              }}
            />
          </TabsContent>
          <TabsContent value="upshift">
            <UpshiftReportSection
              filters={reportFilters}
              onMonthChange={setUpshiftMonth}
              initialMonth={
                /^\d{4}-(0[1-9]|1[0-2])$/.test(reportMonth)
                  ? reportMonth
                  : undefined
              }
            />
          </TabsContent>
        </Tabs>
      )}
      {role === "CLUSTER_COORDINATOR" &&
        (kind === "overview" || kind === "my-reports") && (
          <Card>
            <CardHeader>
              <CardTitle>Add an event report</CardTitle>
              <p className="text-sm text-muted-foreground">
                Choose a completed event to write, save, or submit its report.
              </p>
            </CardHeader>
            <CardContent>
              <Button render={<Link href="/dashboard/events" />}>
                Create Report
              </Button>
            </CardContent>
          </Card>
        )}
      {kind !== "overview" &&
        kind !== "system" &&
        (kind === "submissions" && role === "ADMIN" ? (
          <Tabs defaultValue="cluster" className="space-y-4">
            <TabsList>
              <TabsTrigger value="cluster">Cluster submissions</TabsTrigger>
              <TabsTrigger value="dzongkhag">Dzongkhag submissions</TabsTrigger>
            </TabsList>
            <TabsContent value="cluster">
              <ReportTableArea
                kind="submissions"
                search={search}
                setSearch={setSearch}
                pageSize={pageSize}
                setPageSize={setPageSize}
                query={rows}
                filters={reportFilters}
                title="Cluster reports"
                setPage={setPage}
              />
            </TabsContent>
            <TabsContent value="dzongkhag">
              <ReportTableArea
                kind="consolidated"
                search={search}
                setSearch={setSearch}
                pageSize={pageSize}
                setPageSize={setPageSize}
                query={consolidatedRows}
                filters={reportFilters}
                title="Dzongkhag reports"
                setPage={setPage}
              />
            </TabsContent>
          </Tabs>
        ) : (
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
            filters={reportFilters}
            title={definition.title}
            setPage={setPage}
          />
        ))}
    </div>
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
  const [viewing, setViewing] = useState<ReportRow | null>(null)
  const [returnReason, setReturnReason] = useState("")
  const consolidatedDetail = useQuery({
    queryKey: ["reports", "consolidated-detail", viewing?.report_id],
    queryFn: ({ signal }) => getConsolidatedReport(viewing!.report_id!, signal),
    enabled:
      Boolean(viewing?.report_id) &&
      (kind === "consolidated" || kind === "dzongkhags"),
  })
  const workflow = useMutation({
    mutationFn: (input: {
      row: ReportRow
      action: "FORWARD" | "RETURN" | "APPROVE" | "RESUBMIT"
      comment?: string
    }) =>
      kind === "consolidated" || kind === "dzongkhags"
        ? transitionConsolidatedReport(
            input.row.report_id!,
            input.action as "APPROVE" | "RETURN",
            input.comment
          )
        : transitionReport(input.row.report_id!, input.action, input.comment),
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
  const exportAs = async (format: "csv" | "excel" | "docx" | "pdf") => {
    setExporting(true)
    try {
      const blob = await exportReportRows(
        kind,
        search,
        filters,
        format === "excel" ? "xlsx" : format === "pdf" ? "csv" : format
      )
      if (format === "csv") download(blob, `vmis-${kind}-report.csv`)
      else if (format === "excel") download(blob, `vmis-${kind}-report.xlsx`)
      else if (format === "docx") download(blob, `vmis-${kind}-report.docx`)
      else {
        const { jsPDF } = await import("jspdf")
        const document = new jsPDF({ orientation: "landscape" })
        document.setFontSize(16)
        document.text(title, 14, 16)
        document.setFontSize(9)
        document.text(`${filters.date_from} to ${filters.date_to}`, 14, 23)
        document.setFont("courier", "normal")
        document.setFontSize(7)
        const rows = parseCsv(await blob.text())
        let y = 31
        rows.forEach((row, index) => {
          const lines = document.splitTextToSize(row.join(" | "), 265)
          if (y + lines.length * 4 > 195) {
            document.addPage("a4", "landscape")
            y = 14
          }
          if (index === 0) document.setFont("courier", "bold")
          document.text(lines, 14, y)
          if (index === 0) document.setFont("courier", "normal")
          y += lines.length * 4 + 2
        })
        document.save(`vmis-${kind}-report.pdf`)
      }
    } catch {
      toast.error("The report export could not be created.")
    } finally {
      setExporting(false)
    }
  }
  const detailHref = (row: ReportRow) =>
    kind === "consolidated" || kind === "dzongkhags" || kind === "schools"
      ? null
      : kind === "volunteers"
        ? `/dashboard/volunteers/${row.id}`
        : kind === "skills"
          ? row.values.event_id
            ? `/dashboard/events/${row.values.event_id}`
            : row.values.user_id
              ? `/dashboard/volunteers/${row.values.user_id}`
              : null
          : `/dashboard/events/${row.id}${kind === "events" ? "" : "?tab=report"}`
  const content = (
    <>
      <ListToolbar>
        <div className="relative w-full sm:max-w-xs">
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
            <SelectValue>{pageSize} rows</SelectValue>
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
            render={
              <Button
                className="ml-auto"
                variant="outline"
                disabled={exporting}
              />
            }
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
            <DropdownMenuItem onClick={() => void exportAs("docx")}>
              Export Word
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => void exportAs("csv")}>
              Export CSV
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </ListToolbar>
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
                    {detailHref(row) ? (
                      <Link
                        className="hover:text-primary-text"
                        href={detailHref(row)!}
                      >
                        {row.primary}
                      </Link>
                    ) : (
                      <Button
                        variant="link"
                        className="h-auto p-0 font-medium"
                        onClick={() => setViewing(row)}
                      >
                        {row.primary}
                      </Button>
                    )}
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
                      <div className="flex justify-end">
                        {row.actions.length === 1 &&
                        row.actions[0] !== "RETURN" ? (
                          <Button
                            size="sm"
                            disabled={workflow.isPending}
                            onClick={() =>
                              workflow.mutate({ row, action: row.actions[0] })
                            }
                          >
                            {actionLabel(row.actions[0])}
                          </Button>
                        ) : row.actions.length > 0 ? (
                          <DropdownMenu>
                            <DropdownMenuTrigger
                              render={
                                <Button
                                  variant="outline"
                                  size="sm"
                                  disabled={workflow.isPending}
                                />
                              }
                            >
                              Actions
                            </DropdownMenuTrigger>
                            <DropdownMenuContent align="end">
                              {row.actions.map((action) => (
                                <DropdownMenuItem
                                  key={action}
                                  onClick={() => {
                                    if (action === "RETURN") setReturning(row)
                                    else workflow.mutate({ row, action })
                                  }}
                                >
                                  {actionLabel(action)}
                                </DropdownMenuItem>
                              ))}
                            </DropdownMenuContent>
                          </DropdownMenu>
                        ) : null}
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
      <Dialog
        open={Boolean(viewing)}
        onOpenChange={(open) => !open && setViewing(null)}
      >
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>{viewing?.primary}</DialogTitle>
            <DialogDescription>
              {viewing?.secondary} consolidated report and its authoritative
              source records.
            </DialogDescription>
          </DialogHeader>
          {consolidatedDetail.isPending ? (
            <Skeleton className="h-72" />
          ) : consolidatedDetail.isError ? (
            <p className="text-sm text-muted-foreground">
              The report details could not be loaded.
            </p>
          ) : consolidatedDetail.data ? (
            <div className="space-y-5">
              <div className="grid gap-3 sm:grid-cols-2">
                {[
                  [
                    "Source reports",
                    consolidatedDetail.data.stats.source_reports,
                  ],
                  ["Events", consolidatedDetail.data.stats.relevant_events],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-lg border p-3">
                    <p className="text-xs text-muted-foreground">{label}</p>
                    <p className="mt-1 text-lg font-semibold tabular-nums">
                      {value}
                    </p>
                  </div>
                ))}
              </div>
              {[
                ["Activities", consolidatedDetail.data.activities],
                ["Outcomes", consolidatedDetail.data.achievements],
                ["Challenges", consolidatedDetail.data.challenges],
                ["Recommendations", consolidatedDetail.data.recommendations],
                ["Additional remarks", consolidatedDetail.data.remarks],
              ].map(([label, value]) => (
                <section key={label} className="space-y-1">
                  <h3 className="text-sm font-medium">{label}</h3>
                  <p className="text-sm whitespace-pre-wrap text-muted-foreground">
                    {value || "—"}
                  </p>
                </section>
              ))}
              <div className="overflow-hidden rounded-lg border">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Source event</TableHead>
                      <TableHead>Organization / Institution</TableHead>
                      <TableHead className="text-right">Attendance</TableHead>
                      <TableHead>Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {consolidatedDetail.data.sources.map((source) => (
                      <TableRow key={source.report_id}>
                        <TableCell>{source.event_title}</TableCell>
                        <TableCell>{source.organization || "—"}</TableCell>
                        <TableCell className="text-right tabular-nums">
                          {source.verified_participants}
                        </TableCell>
                        <TableCell>
                          <StatusBadge>{source.status}</StatusBadge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </section>
  )
}

function actionLabel(action: string) {
  return action[0] + action.slice(1).toLowerCase()
}

function parseCsv(value: string) {
  const rows: string[][] = []
  let row: string[] = []
  let field = ""
  let quoted = false
  for (let index = 0; index < value.length; index += 1) {
    const character = value[index]
    if (character === '"' && quoted && value[index + 1] === '"') {
      field += '"'
      index += 1
    } else if (character === '"') quoted = !quoted
    else if (character === "," && !quoted) {
      row.push(field)
      field = ""
    } else if ((character === "\n" || character === "\r") && !quoted) {
      if (character === "\r" && value[index + 1] === "\n") index += 1
      row.push(field)
      if (row.some(Boolean)) rows.push(row)
      row = []
      field = ""
    } else field += character
  }
  if (field || row.length) {
    row.push(field)
    rows.push(row)
  }
  return rows
}
