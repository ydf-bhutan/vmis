"use client"

import { BannerPattern } from "@/components/banner-pattern"
import { SearchField } from "@/components/search-field"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { Suspense, useEffect, useMemo, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { Download, FileText } from "lucide-react"
import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { confirmLeave } from "@/lib/leave-guard"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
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
import {
  DataTableSkeletonFooter,
  DataTableSkeletonRows,
} from "@/components/data-table-skeleton"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  Table,
  TableFrame,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import {
  AccessDenied,
  PermissionGate,
} from "@/features/permissions/components/permission-gate"
import {
  reportingRole,
  type ReportingRole,
} from "@/features/dashboard/lib/navigation"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { isTransientApiError } from "@/lib/api/http"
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
  exportReportsOverview,
  recordPdfExport,
  getConsolidatedPreview,
  getConsolidatedReport,
  transitionConsolidatedReport,
  transitionReport,
} from "../api"
import { useReportRows, useReportsOverview } from "../hooks"
import { canOpenReportPage } from "../lib/report-page-access"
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
    metrics: ["total_volunteers", "total_events", "attendance_rate"],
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
    metrics: ["total_volunteers", "total_events", "attendance_rate"],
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
    metrics: ["total_volunteers", "total_events", "attendance_rate"],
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
  const user = useCurrentUser()
  if (!user.data) return <Skeleton className="m-5 h-56" />
  if (!canOpenReportPage(reportingRole(new Set(user.data.role_codes)), kind))
    return <AccessDenied />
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
    kind === "overview" && role === "CLUSTER_COORDINATOR"
      ? {
          ...baseDefinition,
          description:
            "Track volunteers, events, attendance, skills, and achievements for your assigned Organization / Institution.",
        }
      : kind === "my-reports" && role === "CLUSTER_COORDINATOR"
        ? {
            ...baseDefinition,
            description:
              "Create, edit, preview, download, and submit reports for your assigned Organization / Institution.",
          }
        : kind === "consolidated" && role === "DZONGKHAG_COORDINATOR"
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
  // Do not let filters restored from a prior Admin session narrow or imply a
  // coordinator's scope. The server still enforces live assignment scope.
  const reportFilters = useMemo(
    () => ({
      ...filters,
      dzongkhag_id: role === "ADMIN" ? filters.dzongkhag_id : "",
      organization_id:
        role === "ADMIN" || role === "DZONGKHAG_COORDINATOR"
          ? filters.organization_id
          : "",
      event_status: "",
      volunteer_status:
        role === "ADMIN" ? "" : (filters.volunteer_status ?? ""),
      ...(kind === "skills" ? { event_type_id: "" } : {}),
    }),
    [filters, role, kind]
  )
  const overview = useReportsOverview(reportFilters)
  const myReportFilters =
    role === "CLUSTER_COORDINATOR" && kind === "my-reports"
      ? {
          ...reportFilters,
          organization_id:
            overview.data?.options.organizations.length === 1
              ? overview.data.options.organizations[0].id
              : "",
        }
      : reportFilters
  const [overviewExporting, setOverviewExporting] = useState(false)
  const rows = useReportRows(
    dataKind,
    page,
    pageSize,
    search,
    "desc",
    reportFilters,
    kind !== "system" &&
      !(kind === "my-reports" && role === "CLUSTER_COORDINATOR")
  )
  const consolidatedRows = useReportRows(
    "consolidated",
    page,
    pageSize,
    search,
    "desc",
    reportFilters,
    kind === "submissions" && role === "ADMIN"
  )
  const metrics =
    role === "CLUSTER_COORDINATOR" && kind === "my-reports"
      ? []
      : kind === "overview" || kind === "system"
        ? (overview.data?.metrics.filter(
            (metric) =>
              !definition.metrics.length ||
              (definition.metrics as readonly string[]).includes(metric.key)
          ) ?? [])
        : []
  const downloadOverview = async (format: "pdf" | "xlsx") => {
    if (!overview.data) return
    setOverviewExporting(true)
    try {
      if (format === "xlsx") {
        const blob = await exportReportsOverview(reportFilters)
        const href = URL.createObjectURL(blob)
        const anchor = document.createElement("a")
        anchor.href = href
        anchor.download = "vmis-reports-overview.xlsx"
        anchor.click()
        URL.revokeObjectURL(href)
        return
      }
      await recordPdfExport({ kind: "overview" })
      const { jsPDF } = await import("jspdf")
      const pdf = new jsPDF({ orientation: "landscape", format: "a4" })
      const margin = 14
      const pageWidth = pdf.internal.pageSize.getWidth()
      const pageHeight = pdf.internal.pageSize.getHeight()
      pdf.setFillColor(158, 67, 35)
      pdf.roundedRect(margin, 12, pageWidth - margin * 2, 22, 2, 2, "F")
      pdf.setTextColor(255, 255, 255)
      pdf.setFont("helvetica", "bold")
      pdf.setFontSize(17)
      pdf.text("VMIS · Reports overview", margin + 5, 21)
      pdf.setFont("helvetica", "normal")
      pdf.setFontSize(9)
      const filterSummary = [
        reportFilters.gender && `Gender ${reportFilters.gender.toLowerCase()}`,
        reportFilters.volunteer_status &&
          `Status ${reportFilters.volunteer_status.toLowerCase()}`,
        reportFilters.event_type_id &&
          `Category ${overview.data.options.event_types.find((item) => item.id === reportFilters.event_type_id)?.label ?? "selected"}`,
        reportFilters.organization_type_id &&
          `Organization type ${overview.data.options.organization_types?.find((item) => item.id === reportFilters.organization_type_id)?.label ?? "selected"}`,
        reportFilters.organization_id &&
          `Organization / Institution ${overview.data.options.organizations.find((item) => item.id === reportFilters.organization_id)?.label ?? "selected"}`,
      ]
        .filter(Boolean)
        .join(" · ")
      pdf.text(
        `${reportFilters.date_from} to ${reportFilters.date_to} · ${role ?? "Assigned scope"}${filterSummary ? ` · ${filterSummary}` : ""}`,
        margin + 5,
        28
      )
      let y = 43
      pdf.setTextColor(40, 34, 30)
      pdf.setFont("helvetica", "bold")
      pdf.setFontSize(12)
      pdf.text("Summary", margin, y)
      y += 7
      pdf.setFont("helvetica", "normal")
      pdf.setFontSize(9)
      for (const metric of metrics) {
        const text = `${metric.label}: ${formatMetric(metric)}`
        pdf.text(text, margin, y)
        y += 5
        if (y > pageHeight - 14) {
          pdf.addPage()
          y = 18
        }
      }
      const drawBars = (
        title: string,
        values: { label: string; value: number }[]
      ) => {
        if (!values.length) return
        if (y > pageHeight - 42) {
          pdf.addPage()
          y = 18
        }
        y += 3
        pdf.setFont("helvetica", "bold")
        pdf.setFontSize(11)
        pdf.text(title, margin, y)
        y += 6
        const max = Math.max(1, ...values.map((item) => item.value))
        const barWidth = Math.min(110, pageWidth * 0.4)
        for (const item of values.slice(0, 8)) {
          if (y > pageHeight - 14) {
            pdf.addPage()
            y = 18
          }
          pdf.setFont("helvetica", "normal")
          pdf.setFontSize(8)
          pdf.text(item.label.slice(0, 38), margin, y)
          pdf.setFillColor(239, 232, 225)
          pdf.roundedRect(margin + 80, y - 3, barWidth, 3.5, 1, 1, "F")
          pdf.setFillColor(214, 119, 76)
          pdf.roundedRect(
            margin + 80,
            y - 3,
            Math.max(1, (barWidth * item.value) / max),
            3.5,
            1,
            1,
            "F"
          )
          pdf.text(item.value.toLocaleString(), margin + 84 + barWidth, y)
          y += 6
        }
      }
      drawBars(
        "New volunteer registrations",
        overview.data.volunteer_growth_trends.map((point) => ({
          label: point.period,
          value: point.volunteers,
        }))
      )
      const sections = [
        [
          "New volunteer registrations",
          ["Period", "Newly enrolled volunteers"],
          overview.data.volunteer_growth_trends.map((p) => [
            p.period,
            String(p.volunteers),
          ]),
        ],
        [
          "Gender distribution",
          ["Gender", "Volunteers", "Share of enrolled volunteers"],
          overview.data.volunteers_by_gender.map((p) => {
            const population = overview.data.volunteers_by_gender.reduce(
              (sum, item) => sum + item.value,
              0
            )
            return [
              p.label,
              String(p.value),
              population > 0
                ? `${((p.value / population) * 100).toFixed(1)}%`
                : "—",
            ]
          }),
        ],
        [
          "Event participation by gender",
          ["Event", "Male", "Female"],
          (overview.data.event_participation_by_gender ?? []).map((point) => [
            point.label,
            String(point.male),
            String(point.female),
          ]),
        ],
        [
          "Event categories",
          ["Category", "Events"],
          overview.data.events_by_category.map((p) => [
            p.label,
            String(p.value),
          ]),
        ],
        [
          "Top organizations / institutions",
          ["Organization / Institution", "Participants"],
          overview.data.top_organizations.map((p) => [
            p.label,
            String(p.value),
          ]),
        ],
        [
          "Top volunteers by participation",
          ["Volunteer", "Events"],
          overview.data.top_volunteers.map((p) => [p.name, String(p.events)]),
        ],
        [
          "Verified skills and achievements",
          ["Skill or achievement", "Verified records"],
          overview.data.verified_achievements.map((point) => [
            point.label,
            String(point.value),
          ]),
        ],
      ] as const
      for (const [title, headers, rows] of sections) {
        if (y > pageHeight - 32) {
          pdf.addPage()
          y = 18
        }
        y += 4
        pdf.setFont("helvetica", "bold")
        pdf.setFontSize(11)
        pdf.text(title, margin, y)
        y += 6
        pdf.setFontSize(8)
        pdf.text(headers.join("     ·     "), margin, y)
        y += 5
        pdf.setFont("helvetica", "normal")
        for (const row of rows) {
          if (y > pageHeight - 14) {
            pdf.addPage()
            y = 18
          }
          pdf.text(row.join("     ·     ").slice(0, 145), margin, y)
          y += 4.5
        }
      }
      for (let page = 1; page <= pdf.getNumberOfPages(); page++) {
        pdf.setPage(page)
        pdf.setFontSize(8)
        pdf.setTextColor(110, 102, 95)
        pdf.text(
          `VMIS · ${page} / ${pdf.getNumberOfPages()}`,
          pageWidth - margin,
          pageHeight - 7,
          { align: "right" }
        )
      }
      pdf.save("vmis-reports-overview.pdf")
    } catch {
      toast.error("The overview export could not be created.")
    } finally {
      setOverviewExporting(false)
    }
  }
  useEffect(() => {
    if (!setPageReportContext || !pathname || !role || kind === "skills") return
    const isProgrammePage =
      (kind === "my-reports" && role === "CLUSTER_COORDINATOR") ||
      (kind === "clusters" && role === "DZONGKHAG_COORDINATOR") ||
      (kind === "submissions" && role === "ADMIN")
    const dataset = isProgrammePage
      ? (reportTab as "yvia" | "upshift")
      : "activity"
    let context = activityContext(reportFilters, dataset)
    if (dataset === "upshift") {
      const month = upshiftMonth || reportFilters.date_from.slice(0, 7)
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
    reportFilters,
  ])

  useEffect(() => {
    sessionStorage.setItem("vmis-report-filters", JSON.stringify(filters))
  }, [filters])

  return (
    <div className="mx-auto w-full max-w-[1500px] space-y-6 p-5 pb-24 sm:p-7 sm:pb-24 lg:p-8 lg:pb-24">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <PageTitle icon={FileText}>{definition.title}</PageTitle>
          <p className="text-sm text-muted-foreground">
            {definition.description}
          </p>
        </div>
        {(kind === "overview" || kind === "system") && (
          <div className="flex gap-2">
            <Button
              variant="outline"
              disabled={!overview.data || overviewExporting}
              onClick={() => void downloadOverview("xlsx")}
            >
              <Download /> Download Excel
            </Button>
            <Button
              disabled={!overview.data || overviewExporting}
              onClick={() => void downloadOverview("pdf")}
            >
              <Download /> Download PDF
            </Button>
          </div>
        )}
      </header>
      {!(kind === "my-reports" && role === "CLUSTER_COORDINATOR") && (
        <ReportFiltersBar
          onRefresh={
            kind === "overview" || kind === "system"
              ? () => {
                  void overview.refetch()
                  if (kind === "overview") void rows.refetch()
                }
              : undefined
          }
          refreshing={
            overview.isFetching || (kind === "overview" && rows.isFetching)
          }
          filters={reportFilters}
          options={overview.data?.options}
          showContextFilters={kind !== "skills"}
          showDzongkhag={role === "ADMIN"}
          showOrganization={
            role === "ADMIN" || role === "DZONGKHAG_COORDINATOR"
          }
          showOrganizationType={
            role === "DZONGKHAG_COORDINATOR" || role === "ADMIN"
          }
          showVolunteerStatus={role !== "ADMIN"}
          showReportStatus={[
            "clusters",
            "consolidated",
            "dzongkhags",
            "submissions",
          ].includes(kind)}
          onChange={(next) => {
            confirmLeave(() => {
              setFilters(next)
              setPage(1)
            })
          }}
        />
      )}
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
          {kind === "overview" && (
            <ReportInsights data={overview.data} role={role} />
          )}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {metrics.map((metric) => (
              <Card key={metric.key} className="relative">
                <BannerPattern variant="part" />
                <CardHeader className="relative">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    {metric.label}
                  </CardTitle>
                </CardHeader>
                <CardContent className="relative">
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
                <CumulativeClusterOverview
                  filters={reportFilters}
                  dzongkhags={overview.data.options.dzongkhags}
                />
              </TabsContent>
            </Tabs>
          ) : role === "CLUSTER_COORDINATOR" && kind === "my-reports" ? null : (
            <ReportVisualizations
              kind={kind}
              data={overview.data}
              role={role}
            />
          )}
        </>
      )}
      {kind === "overview" && overview.data && (
        <div
          className={`grid gap-4 ${role === "CLUSTER_COORDINATOR" ? "lg:grid-cols-1" : "lg:grid-cols-2"}`}
        >
          {role !== "CLUSTER_COORDINATOR" && (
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
          )}
          {role === "ADMIN" && (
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
          )}
        </div>
      )}
      {kind === "consolidated" && role === "DZONGKHAG_COORDINATOR" && (
        <ConsolidatedReportEditor
          filters={reportFilters}
          dzongkhags={overview.data?.options.dzongkhags}
        />
      )}
      {kind === "system" && role === "ADMIN" && (
        <SystemReportsSection filters={reportFilters} />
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
      {kind === "my-reports" && role === "CLUSTER_COORDINATOR" && (
        <YviaPeriodSection
          filters={myReportFilters}
          title="My Reports"
          uploadOnly
          onSelect={(period) => {
            setFilters((current) => ({ ...current, ...period }))
            setPage(1)
          }}
        />
      )}
      {((kind === "clusters" && role === "DZONGKHAG_COORDINATOR") ||
        (kind === "submissions" && role === "ADMIN")) && (
        <Tabs
          value={reportTab}
          onValueChange={(value) => {
            if (value === "yvia" || value === "upshift")
              confirmLeave(() => setReportTab(value))
          }}
        >
          <TabsList>
            <TabsTrigger value="yvia">Y-VIA progress</TabsTrigger>
            <TabsTrigger value="upshift">UPSHIFT</TabsTrigger>
          </TabsList>
          <TabsContent value="yvia">
            <YviaPeriodSection
              filters={reportFilters}
              canCreate={false}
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
      {kind !== "overview" &&
        kind !== "system" &&
        !(kind === "my-reports" && role === "CLUSTER_COORDINATOR") &&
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

function ReportInsights({
  data,
  role,
}: {
  data: NonNullable<ReturnType<typeof useReportsOverview>["data"]>
  role: ReportingRole | null
}) {
  const metrics = new Map(
    data.metrics.map((metric) => [metric.key, metric.value])
  )
  const insights: string[] = []
  if (!data.filters.gender) {
    const volunteers = data.volunteers_by_gender.reduce(
      (sum, item) => sum + item.value,
      0
    )
    const female =
      data.volunteers_by_gender.find((item) => item.label === "Female")
        ?.value ?? 0
    if (volunteers > 0)
      insights.push(
        `Female volunteers account for ${Math.round((female / volunteers) * 100)}% of enrolled volunteers.`
      )
  }
  const topOrganization =
    role === "CLUSTER_COORDINATOR" ? undefined : data.top_organizations[0]
  if (topOrganization?.value)
    insights.push(
      `${topOrganization.label} has the highest participation among Organizations / Institutions, with ${topOrganization.value.toLocaleString()} volunteers.`
    )
  const attendance = metrics.get("attendance_rate")
  if (attendance !== undefined)
    insights.push(
      `Attendance rate is ${attendance.toLocaleString()}% for the selected period.`
    )
  const growth = data.volunteer_growth_trends
  const peakEnrollment = growth.reduce<(typeof growth)[number] | undefined>(
    (peak, point) =>
      !peak || point.volunteers > peak.volunteers ? point : peak,
    undefined
  )
  if (peakEnrollment?.volunteers)
    insights.push(
      `New enrollments peaked in ${peakEnrollment.period} with ${peakEnrollment.volunteers.toLocaleString()} volunteers.`
    )
  if (!insights.length) return null
  return (
    <Card className="border-primary/15 bg-primary/[0.025]">
      <CardContent className="flex flex-wrap gap-x-2 gap-y-1 py-3 text-sm">
        <span className="font-semibold">Key insights</span>
        <span className="text-muted-foreground">· {insights.join(" · ")}</span>
      </CardContent>
    </Card>
  )
}

function CumulativeClusterOverview({
  filters,
  dzongkhags,
}: {
  filters: ReportFilters
  dzongkhags: { id: string; label: string }[]
}) {
  const [selected, setSelected] = useState("")
  const dzongkhagId =
    filters.dzongkhag_id ||
    selected ||
    (dzongkhags.length === 1 ? dzongkhags[0].id : "")
  const report = useQuery({
    queryKey: [
      "reports",
      "cumulative-overview",
      dzongkhagId,
      filters.date_from,
      filters.date_to,
    ],
    queryFn: ({ signal }) =>
      getConsolidatedPreview(
        {
          dzongkhag_id: dzongkhagId,
          date_from: filters.date_from,
          date_to: filters.date_to,
        },
        signal
      ),
    enabled: Boolean(dzongkhagId && filters.date_from && filters.date_to),
  })
  if (!dzongkhagId)
    return (
      <Card>
        <CardHeader>
          <CardTitle>Cumulative Cluster Report</CardTitle>
          <p className="text-sm text-muted-foreground">
            Choose one of your assigned Dzongkhags.
          </p>
        </CardHeader>
        <CardContent>
          <Select
            value={selected}
            onValueChange={(value) => setSelected(value ?? "")}
          >
            <SelectTrigger className="max-w-sm">
              <SelectValue placeholder="Select a Dzongkhag" />
            </SelectTrigger>
            <SelectContent>
              {dzongkhags.map((item) => (
                <SelectItem key={item.id} value={item.id}>
                  {item.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </CardContent>
      </Card>
    )
  if (report.isPending) return <Skeleton className="h-72" />
  if (report.isError || !report.data)
    return (
      <ListEmptyState
        title="Could not load the cumulative report"
        description="Try again in a moment."
        filtered={false}
        onReset={() => void report.refetch()}
      />
    )
  const data = report.data
  const stats = [
    ["Eligible cluster reports", data.stats.source_reports],
    ["Completed events", data.stats.relevant_events],
    ["Reporting Organizations / Institutions", data.stats.reporting_schools],
    ["Verified attendance", data.stats.verified_attendance],
  ] as const
  const narratives = [
    ["Achievements", data.achievements],
    ["Challenges", data.challenges],
    ["Recommendations", data.recommendations],
  ] as const
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map(([label, value]) => (
          <Card key={label} className="relative">
            <BannerPattern variant="part" />
            <CardHeader className="relative pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                {label}
              </CardTitle>
            </CardHeader>
            <CardContent className="relative text-2xl font-semibold tabular-nums">
              {value.toLocaleString()}
            </CardContent>
          </Card>
        ))}
      </div>
      <p className="text-sm text-muted-foreground">
        Only cluster submissions eligible for consolidation are included.
        Reporting period: {filters.date_from} to {filters.date_to}.
      </p>
      <Card>
        <CardHeader>
          <CardTitle>
            {data.title || "Consolidated cluster submissions"}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {narratives.some(([, value]) => value.trim()) && (
            <div className="grid gap-4 md:grid-cols-3">
              {narratives
                .filter(([, value]) => value.trim())
                .map(([title, value]) => (
                  <section key={title} className="space-y-1">
                    <h3 className="text-sm font-semibold">{title}</h3>
                    <p className="text-sm whitespace-pre-wrap text-muted-foreground">
                      {value}
                    </p>
                  </section>
                ))}
            </div>
          )}
          {data.sources.length ? (
            <TableFrame className="bg-transparent">
              <Table responsive>
                <TableHeader>
                  <TableRow>
                    <TableHead>Event</TableHead>
                    <TableHead>Organization / Institution</TableHead>
                    <TableHead>Date</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">
                      Verified attendance
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.sources.map((source) => (
                    <TableRow key={source.report_id}>
                      <TableCell mobile="title" className="font-medium">
                        {source.event_title}
                      </TableCell>
                      <TableCell mobileLabel="Organization / Institution">
                        {source.organization || "—"}
                      </TableCell>
                      <TableCell mobileLabel="Date">
                        {source.event_date}
                      </TableCell>
                      <TableCell mobile="status">
                        <StatusBadge>{source.status}</StatusBadge>
                      </TableCell>
                      <TableCell
                        mobileLabel="Verified attendance"
                        className="text-right tabular-nums"
                      >
                        {source.verified_participants}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableFrame>
          ) : (
            <p className="text-sm text-muted-foreground">
              No eligible cluster reports are available for this period.
            </p>
          )}
        </CardContent>
      </Card>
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
  const ownerId = useCurrentUser().data?.id
  const refreshError = query.isRefetchError && isTransientApiError(query.error)
  const consolidatedDetail = useQuery({
    queryKey: ["reports", "consolidated-detail", ownerId, viewing?.report_id],
    queryFn: ({ signal }) => getConsolidatedReport(viewing!.report_id!, signal),
    enabled:
      Boolean(ownerId && viewing?.report_id) &&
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
        format === "excel" ? "xlsx" : format
      )
      if (format === "csv") download(blob, `vmis-${kind}-report.csv`)
      else if (format === "excel") download(blob, `vmis-${kind}-report.xlsx`)
      else if (format === "docx") download(blob, `vmis-${kind}-report.docx`)
      else {
        const { jsPDF } = await import("jspdf")
        const document = new jsPDF({ orientation: "landscape", format: "a4" })
        const rows = parseCsv(await blob.text())
        const headers = rows.shift() ?? []
        const pageWidth = document.internal.pageSize.getWidth()
        const pageHeight = document.internal.pageSize.getHeight()
        const margin = 12
        const contentWidth = pageWidth - margin * 2
        const addPageHeading = () => {
          document.setTextColor(36, 31, 28)
          document.setFont("helvetica", "bold")
          document.setFontSize(16)
          document.text(title, margin, 16)
          document.setFont("helvetica", "normal")
          document.setFontSize(8)
          const filtersText = [
            `Reporting period: ${filters.date_from} to ${filters.date_to} (${filters.period})`,
            filters.gender ? `Gender: ${filters.gender}` : "",
            filters.volunteer_status
              ? `Volunteer status: ${filters.volunteer_status}`
              : "",
            filters.report_status
              ? `Report status: ${filters.report_status}`
              : "",
          ]
            .filter(Boolean)
            .join("  ·  ")
          document.text(filtersText, margin, 22)
          const headingLines = document.splitTextToSize(
            headers.join("  ·  "),
            contentWidth - 6
          )
          const headingHeight = Math.max(8, headingLines.length * 3.2 + 4)
          document.setFillColor(158, 67, 35)
          document.roundedRect(
            margin,
            27,
            contentWidth,
            headingHeight,
            1.5,
            1.5,
            "F"
          )
          document.setTextColor(255, 255, 255)
          document.setFont("helvetica", "bold")
          document.text(headingLines, margin + 3, 32)
          document.setFont("helvetica", "normal")
          document.setTextColor(36, 31, 28)
          return 31 + headingHeight
        }
        let y = addPageHeading()
        rows.forEach((row, index) => {
          const content = row
            .map((value, column) => `${headers[column] ?? "Value"}: ${value}`)
            .join("  ·  ")
          const lines = document.splitTextToSize(content, contentWidth - 8)
          const rowHeight = Math.max(8, lines.length * 3.5 + 4)
          if (y + rowHeight > pageHeight - 13) {
            document.addPage("a4", "landscape")
            y = addPageHeading()
          }
          if (index % 2 === 1) {
            document.setFillColor(247, 244, 240)
            document.roundedRect(
              margin,
              y - 3,
              contentWidth,
              rowHeight,
              1,
              1,
              "F"
            )
          }
          document.setFontSize(7.5)
          document.text(lines, margin + 3, y + 1)
          y += rowHeight
        })
        for (let page = 1; page <= document.getNumberOfPages(); page++) {
          document.setPage(page)
          document.setFontSize(7)
          document.setTextColor(110, 102, 95)
          document.text(
            `VMIS · ${page} / ${document.getNumberOfPages()}`,
            pageWidth - margin,
            pageHeight - 6,
            { align: "right" }
          )
        }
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
      <ListToolbar
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        actions={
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
              <DropdownMenuItem onClick={() => void exportAs("docx")}>
                Export Word
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => void exportAs("csv")}>
                Export CSV
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        }
        primaryControl={
          <SearchField
            label="Search report records"
            value={search}
            onChange={(next) => setSearch(next)}
          />
        }
      >
        <Select
          value={String(pageSize)}
          onValueChange={(value) => setPageSize(Number(value))}
        >
          <SelectTrigger className="w-36 max-w-full" aria-label="Rows per page">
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
      </ListToolbar>
      {query.isPending ? (
        <TableFrame aria-busy="true">
          <Table responsive>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Context</TableHead>
                <TableHead>Status</TableHead>
                {[0, 1, 2].map((column) => (
                  <TableHead key={column} aria-hidden="true" className="w-24" />
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              <DataTableSkeletonRows columns={6} />
            </TableBody>
          </Table>
          <DataTableSkeletonFooter />
        </TableFrame>
      ) : query.isError && !refreshError ? (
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
        <TableFrame aria-busy={query.isFetching}>
          <Table responsive>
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
                  <TableCell mobile="title" className="font-medium">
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
                  <TableCell mobileLabel="Context">
                    {row.secondary ?? "—"}
                  </TableCell>
                  <TableCell mobile="status">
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
                        mobileLabel={key.replaceAll("_", " ")}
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
                    <TableCell mobile="wide" className="text-right">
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
        </TableFrame>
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
      {refreshError && (
        <div
          role="status"
          className="flex items-center gap-2 text-sm text-muted-foreground"
        >
          Could not refresh report records.
          <Button variant="link" onClick={() => void query.refetch()}>
            Retry
          </Button>
        </div>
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
        <DialogContent className="grid h-[min(36rem,90dvh)] grid-rows-[auto_minmax(0,1fr)] overflow-hidden sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>{viewing?.primary}</DialogTitle>
            <DialogDescription>
              {viewing?.secondary} consolidated report and its authoritative
              source records.
            </DialogDescription>
          </DialogHeader>
          <div
            className="space-y-5 overflow-y-auto overscroll-contain"
            aria-busy={consolidatedDetail.isFetching}
          >
            {consolidatedDetail.isPending ? (
              <>
                <div className="grid gap-3 sm:grid-cols-2">
                  {["Source reports", "Events"].map((label) => (
                    <div key={label} className="space-y-1 border-t py-3">
                      <p className="text-xs text-muted-foreground">{label}</p>
                      <Skeleton className="h-7 w-10" />
                    </div>
                  ))}
                </div>
                {[0, 1, 2, 3, 4].map((section) => (
                  <div key={section} className="space-y-1">
                    <Skeleton className="h-5 w-28" />
                    <Skeleton className="h-5 w-4/5" />
                  </div>
                ))}
              </>
            ) : consolidatedDetail.isError ? (
              <div
                role="alert"
                className="space-y-2 text-sm text-muted-foreground"
              >
                <p>The report details could not be loaded.</p>
                <Button
                  variant="outline"
                  onClick={() => void consolidatedDetail.refetch()}
                >
                  Try again
                </Button>
              </div>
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
                    <div key={label} className="border-t py-3">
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
                <TableFrame className="bg-transparent">
                  <Table responsive>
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
                          <TableCell mobile="title">
                            {source.event_title}
                          </TableCell>
                          <TableCell mobileLabel="Organization / Institution">
                            {source.organization || "—"}
                          </TableCell>
                          <TableCell
                            mobileLabel="Attendance"
                            className="text-right tabular-nums"
                          >
                            {source.verified_participants}
                          </TableCell>
                          <TableCell mobile="status">
                            <StatusBadge>{source.status}</StatusBadge>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableFrame>
              </div>
            ) : null}
          </div>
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
