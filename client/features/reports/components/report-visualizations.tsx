"use client"

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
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
  participation: { label: "Participating volunteers", color: "#0d9488" },
  events: { label: "Events", color: "#ea580c" },
  skills: { label: "Verified skills", color: "#2563eb" },
  achievements: { label: "Verified achievements", color: "#0d9488" },
  male: { label: "Male participants", color: "#2563eb" },
  female: { label: "Female participants", color: "#db2777" },
  value: { label: "Count", color: "#ea580c" },
}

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
      <div className="grid gap-4 xl:grid-cols-2">
        <HorizontalBars
          title="School participation"
          data={data.top_organizations}
        />
        <TimeBars
          title="Registrations versus verified participation"
          data={data.trends}
          keys={["registrations", "participation"]}
        />
        <HorizontalBars
          title="Verified participation by gender"
          data={data.participation_by_gender ?? []}
        />
        <GenderParticipationTrend
          data={data.gender_participation_trends ?? []}
        />
      </div>
    )
  if (kind === "overview" && role === "CLUSTER_COORDINATOR")
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        <TimeBars
          title="Event performance over time"
          data={data.trends}
          keys={["events", "participation"]}
        />
        <HorizontalBars
          title="Events by category"
          data={data.events_by_category}
        />
        <PercentageBars
          title="Verified attendance rate by Organization / Institution"
          data={data.school_attendance_rates}
        />
        <HorizontalBars
          title="Verified participation by gender"
          data={data.participation_by_gender ?? []}
        />
        <GenderParticipationTrend
          data={data.gender_participation_trends ?? []}
        />
      </div>
    )
  if (kind === "overview")
    return (
      <div className="space-y-4">
        <GenderSummary data={data.volunteers_by_gender ?? []} />
        <div className="grid gap-4 xl:grid-cols-2">
          <HorizontalBars
            title="Volunteer distribution by gender"
            data={data.volunteers_by_gender ?? []}
          />
          <HorizontalBars
            title="Dzongkhag-wise participation"
            data={data.top_dzongkhags}
          />
          <TimeBars
            title="Events and participation over time"
            data={data.trends}
            keys={["events", "participation"]}
          />
          <HorizontalBars
            title="Events by category"
            data={data.events_by_category}
          />
          <GenderParticipationTrend
            data={data.gender_participation_trends ?? []}
          />
        </div>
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
  if (kind === "schools")
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        <PercentageBars
          title="Verified attendance rate by Organization / Institution"
          data={data.school_attendance_rates}
        />
        <HorizontalBars
          title="Participating volunteers by Organization / Institution"
          data={data.top_organizations}
        />
        <TimeBars
          title="School event and participation trends"
          data={data.trends}
          keys={["events", "participation"]}
        />
      </div>
    )
  if (kind === "skills")
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        <HorizontalBars
          title="Verified skills and achievements"
          data={data.verified_achievements}
        />
        <AchievementTrend data={data.verified_achievement_trends} />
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
        <HorizontalBars
          title="School participation"
          data={data.top_organizations}
        />
        <TimeBars
          title="Submission activity"
          data={data.submission_trends}
          keys={["events"]}
        />
        <TimeBars
          title="Registrations versus verified participation"
          data={data.trends}
          keys={["registrations", "participation"]}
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
        <HorizontalBars
          title="Dzongkhag-wise participation"
          data={data.top_dzongkhags}
        />
      </div>
    )
  if (kind === "submissions")
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        <HorizontalBars
          title="Reports by Organization / Institution"
          data={data.reports_by_organization}
        />
        <TimeBars
          title="Submission trend"
          data={data.submission_trends}
          keys={["events"]}
        />
      </div>
    )
  if (kind === "consolidated" && role === "DZONGKHAG_COORDINATOR")
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        <HorizontalBars
          title="School participation"
          data={data.top_organizations}
        />
        <TimeBars
          title="Event and participation trend"
          data={data.trends}
          keys={["events", "participation"]}
        />
      </div>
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

function GenderSummary({
  data,
}: {
  data: ReportsOverview["volunteers_by_gender"] | undefined
}) {
  const distribution = Array.isArray(data) ? data : []
  const count = (label: string) =>
    distribution.find((item) => item.label === label)?.value ?? 0
  const total = distribution.reduce((sum, item) => sum + item.value, 0)
  const percentage = (value: number) =>
    total > 0 ? `${((value * 100) / total).toFixed(1)}%` : "0.0%"
  return (
    <section aria-labelledby="gender-summary-title" className="space-y-3">
      <div>
        <h2 id="gender-summary-title" className="font-medium">
          Volunteer gender distribution
        </h2>
        <p className="text-sm text-muted-foreground">
          Active enrolled volunteers in the selected scope.
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Total volunteers
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-semibold tabular-nums">
              {total.toLocaleString()}
            </p>
          </CardContent>
        </Card>
        {(["Male", "Female"] as const).map((label) => (
          <Card key={label}>
            <CardHeader>
              <CardTitle className="text-sm font-medium text-muted-foreground">
                {label} volunteers
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-semibold tabular-nums">
                {count(label).toLocaleString()}
              </p>
              <p className="text-sm text-muted-foreground">
                {percentage(count(label))} of total
              </p>
            </CardContent>
          </Card>
        ))}
      </div>
    </section>
  )
}

function GenderParticipationTrend({
  data,
}: {
  data: ReportsOverview["gender_participation_trends"] | undefined
}) {
  const trends = Array.isArray(data) ? data : []
  if (!trends.some((item) => item.male > 0 || item.female > 0))
    return <EmptyChart title="Gender-wise participation trend" />
  return (
    <Shell title="Gender-wise participation trend">
      <ChartContainer config={config} className="h-64 w-full">
        <LineChart data={trends}>
          <CartesianGrid vertical={false} />
          <XAxis dataKey="period" />
          <YAxis allowDecimals={false} />
          <ChartTooltip content={<ChartTooltipContent />} />
          <Legend />
          <Line
            type="monotone"
            dataKey="male"
            stroke="var(--color-male)"
            strokeWidth={2}
          />
          <Line
            type="monotone"
            dataKey="female"
            stroke="var(--color-female)"
            strokeWidth={2}
          />
        </LineChart>
      </ChartContainer>
    </Shell>
  )
}

function PercentageBars({
  title,
  data,
}: {
  title: string
  data: { label: string; value: number }[]
}) {
  if (!data.some((item) => item.value > 0)) return <EmptyChart title={title} />
  return (
    <Shell title={title}>
      <ChartContainer
        config={config}
        className="w-full"
        style={{ height: Math.max(180, data.length * 36) }}
      >
        <BarChart data={data} layout="vertical" margin={{ left: 16 }}>
          <CartesianGrid horizontal={false} />
          <XAxis
            type="number"
            domain={[0, 100]}
            tickFormatter={(value: number) => `${value}%`}
          />
          <YAxis type="category" dataKey="label" width={110} tickLine={false} />
          <ChartTooltip
            content={
              <ChartTooltipContent
                formatter={(value) => [`${value}%`, "Verified attendance"]}
              />
            }
          />
          <Bar dataKey="value" fill="var(--color-value)" radius={3} />
        </BarChart>
      </ChartContainer>
    </Shell>
  )
}

function AchievementTrend({
  data,
}: {
  data: ReportsOverview["verified_achievement_trends"]
}) {
  if (!data.some((item) => item.skills > 0 || item.achievements > 0))
    return <EmptyChart title="Verified skills and achievements over time" />
  return (
    <Shell title="Verified skills and achievements over time">
      <ChartContainer config={config} className="h-64 w-full">
        <LineChart data={data}>
          <CartesianGrid vertical={false} />
          <XAxis dataKey="period" />
          <YAxis allowDecimals={false} />
          <ChartTooltip content={<ChartTooltipContent />} />
          <Legend formatter={(value) => config[value]?.label ?? value} />
          <Line
            dataKey="skills"
            stroke="var(--color-skills)"
            strokeWidth={2}
            dot
          />
          <Line
            dataKey="achievements"
            stroke="var(--color-achievements)"
            strokeWidth={2}
            dot
          />
        </LineChart>
      </ChartContainer>
    </Shell>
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
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  )
}

function EmptyChart({ title }: { title: string }) {
  return (
    <Shell title={title}>
      <div className="flex min-h-44 items-center justify-center rounded-lg bg-muted/30 p-4 text-center text-sm text-muted-foreground">
        No values above zero for this period.
      </div>
    </Shell>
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
  if (!data.some((row) => lines.some((key) => row[key] > 0)))
    return <EmptyChart title={title} />
  return (
    <Shell title={title}>
      <ChartContainer config={config} className="h-64 w-full">
        <LineChart data={data}>
          <CartesianGrid vertical={false} />
          <XAxis dataKey="period" />
          <YAxis allowDecimals={false} />
          <ChartTooltip content={<ChartTooltipContent />} />
          <Legend formatter={(value) => config[value]?.label ?? value} />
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
  if (!data.some((row) => keys.some((key) => row[key] > 0)))
    return <EmptyChart title={title} />
  return (
    <Shell title={title}>
      <ChartContainer config={config} className="h-64 w-full">
        <BarChart data={data}>
          <CartesianGrid vertical={false} />
          <XAxis dataKey="period" />
          <YAxis allowDecimals={false} />
          <ChartTooltip content={<ChartTooltipContent />} />
          <Legend formatter={(value) => config[value]?.label ?? value} />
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
  if (!data.some((item) => item.value > 0)) return <EmptyChart title={title} />
  return (
    <Shell title={title}>
      <ChartContainer
        config={config}
        className="w-full"
        style={{ height: Math.max(180, data.length * 36) }}
      >
        <BarChart data={data} layout="vertical" margin={{ left: 16 }}>
          <CartesianGrid horizontal={false} />
          <XAxis type="number" allowDecimals={false} />
          <YAxis type="category" dataKey="label" width={110} tickLine={false} />
          <ChartTooltip content={<ChartTooltipContent />} />
          <Bar dataKey="value" fill="var(--color-value)" radius={3} />
        </BarChart>
      </ChartContainer>
    </Shell>
  )
}
