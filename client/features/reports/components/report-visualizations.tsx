"use client"

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  XAxis,
  YAxis,
} from "recharts"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart"
import type { ReportPageKind, ReportsOverview } from "../types"
import type { ReportingRole } from "@/features/dashboard/lib/navigation"

const config: ChartConfig = {
  registrations: { label: "Registrations", color: "#2563eb" },
  participation: { label: "Actual participation", color: "#0d9488" },
  events: { label: "Events", color: "#ea580c" },
  value: { label: "Count", color: "#ea580c" },
  draft: { label: "Draft", color: "#94a3b8" },
  submitted: { label: "Submitted", color: "#2563eb" },
  returned: { label: "Returned", color: "#ea580c" },
  approved: { label: "Approved", color: "#0d9488" },
}
const pieColors = ["#ea580c", "#2563eb", "#0d9488", "#64748b", "#a855f7"]

export function ReportVisualizations({
  kind,
  data,
  role,
}: {
  kind: ReportPageKind | "overview"
  data: ReportsOverview
  role: ReportingRole | null
}) {
  if (kind === "overview" && role === "DZONGKHAG_COORDINATOR")
    return (
      <StackedStatusBars
        title="Cluster report status"
        data={data.report_status_by_organization}
      />
    )
  if (kind === "overview" && role === "CLUSTER_COORDINATOR")
    return (
      <TimeBars
        title="Events and participation"
        data={data.trends}
        keys={["events", "participation"]}
      />
    )
  if (kind === "overview")
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        <TimeBars
          title="Events and participation"
          data={data.trends}
          keys={["events", "participation"]}
        />
        <Donut title="Report status" data={data.report_statuses} />
      </div>
    )
  if (kind === "events")
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        <TimeBars
          title="Event activity over time"
          data={data.trends}
          keys={["events"]}
        />
        <HorizontalBars
          title="Events by category"
          data={data.events_by_category}
        />
        <TimeBars
          title="Registrations versus participation"
          data={data.trends}
          keys={["registrations", "participation"]}
        />
      </div>
    )
  if (kind === "volunteers")
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        <Trend
          title="Participation trend"
          data={data.trends}
          lines={["participation"]}
        />
        <HorizontalBars
          title="Participation by Dzongkhag"
          data={data.top_dzongkhags}
        />
        <HorizontalBars
          title="Participation frequency"
          data={data.participation_frequency}
        />
      </div>
    )
  if (kind === "clusters" || kind === "my-reports")
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        <StackedStatusBars
          title="Report status by Organization / Institution"
          data={data.report_status_by_organization}
        />
        <TimeBars
          title="Submission activity"
          data={data.submission_trends}
          keys={["events"]}
        />
      </div>
    )
  if (kind === "dzongkhags")
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        <HorizontalBars
          title="Reports by Dzongkhag"
          data={data.reports_by_dzongkhag}
        />
        <TimeBars
          title="Submission activity"
          data={data.submission_trends}
          keys={["events"]}
        />
      </div>
    )
  if (kind === "submissions")
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        <TimeBars
          title="Submission trend"
          data={data.submission_trends}
          keys={["events"]}
        />
        <Donut title="Report status" data={data.report_statuses} />
      </div>
    )
  if (kind === "consolidated" && role === "DZONGKHAG_COORDINATOR")
    return (
      <Donut title="Consolidation completion" data={data.report_statuses} />
    )
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <HorizontalBars
        title="Dzongkhag participation comparison"
        data={data.top_dzongkhags}
      />
      <HorizontalBars
        title="Activity categories"
        data={data.events_by_category}
      />
    </div>
  )
}

function StackedStatusBars({
  title,
  data,
}: {
  title: string
  data: ReportsOverview["report_status_by_organization"]
}) {
  return (
    <Shell title={title}>
      {data.length ? (
        <ChartContainer config={config} className="h-72 w-full">
          <BarChart data={data} layout="vertical" margin={{ left: 16 }}>
            <CartesianGrid horizontal={false} />
            <XAxis type="number" allowDecimals={false} />
            <YAxis
              type="category"
              dataKey="label"
              width={120}
              tickLine={false}
            />
            <ChartTooltip content={<ChartTooltipContent />} />
            <Legend />
            {(["draft", "submitted", "returned", "approved"] as const).map(
              (key) => (
                <Bar
                  key={key}
                  dataKey={key}
                  stackId="status"
                  fill={`var(--color-${key})`}
                />
              )
            )}
          </BarChart>
        </ChartContainer>
      ) : (
        <EmptyChart />
      )}
    </Shell>
  )
}

function EmptyChart() {
  return (
    <div className="flex h-64 items-center justify-center text-sm text-muted-foreground">
      No records match this reporting period.
    </div>
  )
}
function Shell({
  title,
  children,
}: {
  title: string
  children: React.ReactNode
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  )
}
function Trend({
  title,
  data,
  lines,
}: {
  title: string
  data: ReportsOverview["trends"]
  lines: ("registrations" | "participation" | "events")[]
}) {
  return (
    <Shell title={title}>
      {data.some((row) => lines.some((key) => row[key] > 0)) ? (
        <ChartContainer config={config} className="h-64 w-full">
          <LineChart data={data}>
            <CartesianGrid vertical={false} />
            <XAxis dataKey="period" />
            <YAxis allowDecimals={false} />
            <ChartTooltip content={<ChartTooltipContent />} />
            <Legend />
            {lines.map((key) => (
              <Line
                key={key}
                dataKey={key}
                stroke={`var(--color-${key})`}
                strokeWidth={2}
                dot={false}
              />
            ))}
          </LineChart>
        </ChartContainer>
      ) : (
        <EmptyChart />
      )}
    </Shell>
  )
}
function TimeBars({
  title,
  data,
  keys,
}: {
  title: string
  data: ReportsOverview["trends"]
  keys: ("registrations" | "participation" | "events")[]
}) {
  return (
    <Shell title={title}>
      {data.some((row) => keys.some((key) => row[key] > 0)) ? (
        <ChartContainer config={config} className="h-64 w-full">
          <BarChart data={data}>
            <CartesianGrid vertical={false} />
            <XAxis dataKey="period" />
            <YAxis allowDecimals={false} />
            <ChartTooltip content={<ChartTooltipContent />} />
            <Legend />
            {keys.map((key) => (
              <Bar
                key={key}
                dataKey={key}
                fill={`var(--color-${key})`}
                radius={3}
              />
            ))}
          </BarChart>
        </ChartContainer>
      ) : (
        <EmptyChart />
      )}
    </Shell>
  )
}
function HorizontalBars({
  title,
  data,
}: {
  title: string
  data: { label: string; value: number }[]
}) {
  return (
    <Shell title={title}>
      {data.length ? (
        <ChartContainer config={config} className="h-64 w-full">
          <BarChart data={data} layout="vertical" margin={{ left: 16 }}>
            <CartesianGrid horizontal={false} />
            <XAxis type="number" allowDecimals={false} />
            <YAxis
              type="category"
              dataKey="label"
              width={110}
              tickLine={false}
            />
            <ChartTooltip content={<ChartTooltipContent />} />
            <Bar dataKey="value" fill="var(--color-value)" radius={3} />
          </BarChart>
        </ChartContainer>
      ) : (
        <EmptyChart />
      )}
    </Shell>
  )
}
function Donut({
  title,
  data,
}: {
  title: string
  data: { label: string; value: number }[]
}) {
  return (
    <Shell title={title}>
      {data.length ? (
        <ChartContainer config={config} className="h-64 w-full">
          <PieChart>
            <ChartTooltip content={<ChartTooltipContent nameKey="label" />} />
            <Legend />
            <Pie
              data={data}
              dataKey="value"
              nameKey="label"
              innerRadius={55}
              outerRadius={85}
            >
              {data.map((row, index) => (
                <Cell
                  key={row.label}
                  fill={pieColors[index % pieColors.length]}
                />
              ))}
            </Pie>
          </PieChart>
        </ChartContainer>
      ) : (
        <EmptyChart />
      )}
    </Shell>
  )
}
