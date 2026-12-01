"use client"

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  Cell,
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
  registrations: { label: "Registrations", color: "#6a7fbd" },
  participation: { label: "Participating volunteers", color: "#3e8a76" },
  events: { label: "Events", color: "#c66a3d" },
  skills: { label: "Verified skills", color: "#6a7fbd" },
  achievements: { label: "Verified achievements", color: "#3e8a76" },
  male: { label: "Male participants", color: "#5486a6" },
  female: { label: "Female participants", color: "#bf6684" },
  value: { label: "Count", color: "#c66a3d" },
  volunteers: { label: "New volunteers", color: "#2a9d8f" },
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
      <div className="space-y-4">
        <div className="grid gap-4 xl:grid-cols-2">
          <GenderDistribution data={data.volunteers_by_gender ?? []} />
          <NewVolunteerTrend data={data.volunteer_growth_trends} />
          <TimeBars
            title="Events and volunteer participation trends"
            data={data.trends}
            keys={["events", "participation"]}
          />
          <HorizontalBars
            title="Volunteers by Organization / Institution"
            data={data.top_organizations}
          />
          <HorizontalBars
            title="Events by category"
            data={data.events_by_category}
          />
          <EventGenderComparison
            data={data.event_participation_by_gender ?? []}
          />
        </div>
      </div>
    )
  if (kind === "overview" && role === "CLUSTER_COORDINATOR")
    return (
      <div className="space-y-4">
        <div className="grid gap-4 xl:grid-cols-2">
          <GenderDistribution data={data.volunteers_by_gender ?? []} />
          <NewVolunteerTrend data={data.volunteer_growth_trends} />
          <TimeBars
            title="Event and volunteer participation trends"
            data={data.trends}
            keys={["events", "participation"]}
          />
          <HorizontalBars
            title="Events by category"
            data={data.events_by_category}
          />
          <EventGenderComparison
            data={data.event_participation_by_gender ?? []}
          />
          {data.top_volunteers.length > 0 && (
            <HorizontalBars
              title="Most active volunteers"
              data={data.top_volunteers.map((volunteer) => ({
                label: volunteer.name,
                value: volunteer.events,
              }))}
            />
          )}
        </div>
      </div>
    )
  if (kind === "overview")
    return (
      <div className="space-y-4">
        <div className="grid gap-4 xl:grid-cols-2">
          <GenderDistribution data={data.volunteers_by_gender ?? []} />
          <PopulationTrends data={data} />
        </div>
        <div className="grid gap-4 xl:grid-cols-2">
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
          <EventGenderComparison
            data={data.event_participation_by_gender ?? []}
          />
          <AchievementTrend data={data.verified_achievement_trends ?? []} />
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

function NewVolunteerTrend({
  data,
}: {
  data: ReportsOverview["volunteer_growth_trends"]
}) {
  const hasRegistrations = data.some((point) => point.volunteers > 0)
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>New volunteer registrations</CardTitle>
        <p className="text-sm text-muted-foreground">
          Volunteers enrolled during each part of the selected period.
        </p>
      </CardHeader>
      <CardContent>
        {hasRegistrations ? (
          <ChartContainer config={config} className="h-64 w-full">
            <BarChart data={data} accessibilityLayer>
              <CartesianGrid vertical={false} />
              <XAxis dataKey="period" tickLine={false} axisLine={false} />
              <YAxis allowDecimals={false} tickLine={false} axisLine={false} />
              <ChartTooltip content={<ChartTooltipContent />} />
              <Bar
                dataKey="volunteers"
                fill="var(--color-volunteers)"
                radius={5}
              />
            </BarChart>
          </ChartContainer>
        ) : (
          <p className="flex h-64 items-center justify-center text-center text-sm text-muted-foreground">
            No new volunteer registrations in this period.
          </p>
        )}
      </CardContent>
    </Card>
  )
}

function PopulationTrends({ data }: { data: ReportsOverview }) {
  return (
    <>
      <NewVolunteerTrend data={data.volunteer_growth_trends} />
      {data.top_volunteers.length > 0 && (
        <HorizontalBars
          title="Most active volunteers"
          data={data.top_volunteers.map((volunteer) => ({
            label: volunteer.name,
            value: volunteer.events,
          }))}
        />
      )}
    </>
  )
}

function GenderDistribution({
  data,
}: {
  data: ReportsOverview["volunteers_by_gender"] | undefined
}) {
  const distribution = (Array.isArray(data) ? data : []).filter(
    (item) => item.value > 0
  )
  const total = distribution.reduce((sum, item) => sum + item.value, 0)
  const colors: Record<string, string> = {
    Male: "#5486a6",
    Female: "#bf6684",
  }
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>Volunteer gender distribution</CardTitle>
        <p className="text-sm text-muted-foreground">
          Enrolled volunteers in the selected reporting scope.
        </p>
      </CardHeader>
      <CardContent>
        {total ? (
          <div className="mx-auto grid max-w-xl items-center gap-4 sm:grid-cols-[minmax(0,12rem)_minmax(0,1fr)]">
            <ChartContainer
              config={config}
              className="mx-auto h-48 w-full max-w-48"
            >
              <PieChart>
                <ChartTooltip content={<ChartTooltipContent />} />
                <Pie
                  data={distribution}
                  dataKey="value"
                  nameKey="label"
                  innerRadius={48}
                  outerRadius={72}
                  paddingAngle={3}
                  strokeWidth={0}
                >
                  {distribution.map((item) => (
                    <Cell
                      key={item.label}
                      fill={colors[item.label] ?? "#2a9d8f"}
                    />
                  ))}
                </Pie>
                <text
                  x="50%"
                  y="50%"
                  textAnchor="middle"
                  dominantBaseline="middle"
                  className="fill-foreground text-xl font-semibold"
                >
                  {total.toLocaleString()}
                </text>
              </PieChart>
            </ChartContainer>
            <div className="space-y-3">
              {distribution.map((item) => (
                <div
                  key={item.label}
                  className="flex items-center justify-between gap-3 text-sm"
                >
                  <span className="flex items-center gap-2">
                    <span
                      className="size-2.5 rounded-full"
                      style={{
                        backgroundColor: colors[item.label] ?? "#2a9d8f",
                      }}
                    />
                    {item.label}
                  </span>
                  <span className="font-medium tabular-nums">
                    {item.value.toLocaleString()} (
                    {((item.value * 100) / total).toFixed(1)}%)
                  </span>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <p className="flex h-56 items-center justify-center text-center text-sm text-muted-foreground">
            No volunteer gender data is available for this period.
          </p>
        )}
      </CardContent>
    </Card>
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

function EventGenderComparison({
  data,
}: {
  data: NonNullable<ReportsOverview["event_participation_by_gender"]>
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Event participation by gender</CardTitle>
      </CardHeader>
      <CardContent>
        {data.length ? (
          <ChartContainer config={config} className="h-72 w-full">
            <BarChart
              data={data}
              layout="vertical"
              margin={{ left: 12, right: 12 }}
            >
              <CartesianGrid horizontal={false} />
              <XAxis type="number" allowDecimals={false} />
              <YAxis
                type="category"
                dataKey="label"
                width={120}
                tickLine={false}
                axisLine={false}
              />
              <ChartTooltip content={<ChartTooltipContent />} />
              <Legend />
              <Bar dataKey="male" fill="var(--color-male)" radius={3} />
              <Bar dataKey="female" fill="var(--color-female)" radius={3} />
            </BarChart>
          </ChartContainer>
        ) : (
          <p className="text-sm text-muted-foreground">
            No verified event attendance is available for this period.
          </p>
        )}
      </CardContent>
    </Card>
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
                formatter={(value) => [`${value}%`, "Attendance rate"]}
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
