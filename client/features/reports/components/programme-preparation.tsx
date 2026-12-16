"use client"

import Link from "next/link"
import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { LibraryBig, Sparkles } from "lucide-react"
import { usePathname } from "next/navigation"
import { useOptionalAssistantSession } from "@/features/assistant/components/assistant-session"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { ListToolbar } from "@/components/list-toolbar"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { programmeAnalytics } from "../programme-api"
import type { ReportFilters, ReportsOverview } from "../types"
import { ProgrammeEvidence } from "./programme-evidence"
import { activityContext } from "./ask-vimo-report"
import { ReportFiltersBar, defaultReportFilters } from "./report-filters"

const reportTypes = {
  yvia: {
    title: "Y-VIA progress report",
    manual: [
      "Overview, achievements, challenges and opportunities",
      "Budget, funding received, expenditure and balance",
      "Upcoming plans and annexes such as photos, stories and media links",
    ],
  },
  upshift: {
    title: "UPSHIFT progress report",
    manual: [
      "Problem statement, solutions, innovations, impact, partnerships and sustainability plan",
      "Cumulative youth reached and completing training, task team members, solutions and educators reached or trained",
      "Budget and utilization, challenges and lessons, expected outcomes and annexes",
    ],
  },
  checkIn: {
    title: "UPSHIFT monthly check-in",
    manual: [
      "Confirm which attendees count as youth for the report. Add team counts, training modules and skills learned.",
      "Projects and their stage, facilitators and partnerships",
      "Technical or financial support, challenges, support requests and project spotlight",
    ],
  },
  awp: {
    title: "Annual Work Plan",
    manual: [
      "Goals, strategic actions and benchmarks for success",
      "Responsible people, monthly schedule, funding source and planned budget",
      "Expected outputs, progress status, comments and endorsement",
    ],
  },
}
type ReportType = keyof typeof reportTypes

export function ProgrammePreparation({
  account,
  initial,
  options,
  cluster,
  district,
  admin,
}: {
  account: string
  initial: ReportFilters
  options: ReportsOverview["options"]
  cluster: boolean
  district: boolean
  admin: boolean
}) {
  const types: ReportType[] = []
  if (cluster || admin) types.push("yvia", "upshift", "checkIn")
  if (district || admin) types.push("awp")
  const [kind, setKind] = useState<ReportType>(types[0] ?? "yvia")
  const session = useOptionalAssistantSession()
  const access = usePermissions()
  const pathname = usePathname()
  const assignedOrganization =
    cluster && options.organizations.length === 1
      ? options.organizations[0].id
      : ""
  const assignedDzongkhag =
    district && options.dzongkhags.length === 1 ? options.dzongkhags[0].id : ""
  const [schoolFilters, setSchoolFilters] = useState(() => ({
    ...initial,
    organization_id: initial.organization_id || assignedOrganization,
    dzongkhag_id: "",
    event_type_id: "",
    event_status: "",
  }))
  const [monthFilters, setMonthFilters] = useState(() => ({
    ...defaultReportFilters(),
    ...(initial.period === "monthly"
      ? { date_from: initial.date_from, date_to: initial.date_to }
      : {}),
    organization_id: initial.organization_id || assignedOrganization,
  }))
  const [baseline, setBaseline] = useState<ReportFilters>(() => {
    const year = Number(initial.date_from.slice(0, 4)) - 1
    return {
      ...defaultReportFilters(),
      period: "yearly",
      date_from: `${year}-01-01`,
      date_to: `${year}-12-31`,
      dzongkhag_id: initial.dzongkhag_id || assignedDzongkhag,
    }
  })
  const isUpshift = kind === "upshift" || kind === "checkIn"
  const filters =
    kind === "awp" ? baseline : isUpshift ? monthFilters : schoolFilters
  const change =
    kind === "awp"
      ? setBaseline
      : isUpshift
        ? setMonthFilters
        : setSchoolFilters
  const chosen = reportTypes[kind]
  if (!types.length) return null
  return (
    <section className="space-y-4">
      <ListToolbar
        primaryControl={
          <div className="grid w-full max-w-sm gap-2">
            <Label htmlFor="programme-report-kind">Report type</Label>
            <Select
              value={kind}
              onValueChange={(value) => {
                if (value) setKind(value)
              }}
            >
              <SelectTrigger id="programme-report-kind" className="w-full">
                <SelectValue>{chosen.title}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {types.map((type) => (
                  <SelectItem key={type} value={type}>
                    {reportTypes[type].title}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        }
        secondaryActions={
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href="/dashboard/resources" />}
          >
            <LibraryBig /> Templates in Resource Library
          </Button>
        }
        actions={
          session &&
          access.can("assistant.reporting.use") &&
          (kind === "awp" ? filters.dzongkhag_id : filters.organization_id) && (
            <Button
              variant="outline"
              onClick={() => {
                session.setReportContext({
                  pathname,
                  context: activityContext(filters),
                })
                session.setPrompt(
                  `Draft a short activity overview to help prepare the ${chosen.title} using the selected scope and dates. Cite the figures you use and list the details I still need to fill in. Treat these activity figures as context and label any gaps in programme-specific evidence.`
                )
                session.setOpenAssistant(true)
              }}
            >
              <Sparkles /> Draft with Vimo
            </Button>
          )
        }
      />
      {kind === "awp" && (
        <p className="text-sm text-muted-foreground">
          Choose a historical year and a Dzongkhag for the work plan baseline.
        </p>
      )}
      <ReportFiltersBar
        filters={filters}
        onChange={change}
        options={options}
        resetScope={{
          organization_id: kind === "awp" ? "" : assignedOrganization,
          dzongkhag_id: kind === "awp" ? assignedDzongkhag : "",
        }}
        scopeOnly
        showDzongkhag={kind === "awp"}
        showOrganization={kind !== "awp"}
        showVolunteerStatus={false}
        fixedPeriod={kind === "awp" || isUpshift}
      />
      {kind === "awp" ? (
        filters.dzongkhag_id ? (
          <AnnualBaseline
            account={account}
            filters={filters}
            label={
              options.dzongkhags.find(
                (area) => area.id === filters.dzongkhag_id
              )?.label
            }
          />
        ) : (
          <p className="text-sm text-muted-foreground">
            Select a Dzongkhag to see its historical activity.
          </p>
        )
      ) : filters.organization_id ? (
        <ProgrammeEvidence
          key={`${kind}:${filters.organization_id}:${filters.date_from}:${filters.date_to}`}
          account={account}
          filters={filters}
          sessionsOnly={isUpshift}
        />
      ) : (
        <p className="text-sm text-muted-foreground">
          Select an Organization / Institution to see its report figures.
        </p>
      )}
      <Card>
        <CardContent className="space-y-2">
          <h3 className="font-semibold">Complete in your report</h3>
          <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">
            {chosen.manual.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </section>
  )
}

function AnnualBaseline({
  account,
  filters,
  label,
}: {
  account: string
  filters: ReportFilters
  label: string | undefined
}) {
  const query = useQuery({
    queryKey: ["reports", account, "awp-baseline", filters],
    queryFn: ({ signal }) => programmeAnalytics(filters, 1, signal),
  })
  if (query.isPending) return <Skeleton className="h-28" />
  if (query.isError)
    return (
      <div role="alert" className="space-y-2 text-sm">
        <p>Could not load the historical baseline.</p>
        <Button variant="outline" onClick={() => void query.refetch()}>
          Try again
        </Button>
      </div>
    )
  return (
    <Card>
      <CardContent className="space-y-3">
        <h3 className="font-semibold">
          Historical baseline · {label} · {filters.date_from.slice(0, 4)}
        </h3>
        <dl className="grid gap-3 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-muted-foreground">Completed events</dt>
            <dd className="text-xl font-semibold tabular-nums">
              {query.data.completed_events}
            </dd>
          </div>
          <div>
            <dt className="text-muted-foreground">
              Unique volunteers who attended
            </dt>
            <dd className="text-xl font-semibold tabular-nums">
              {query.data.unique_volunteers}
            </dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Verified volunteer hours</dt>
            <dd className="text-xl font-semibold tabular-nums">
              {query.data.verified_hours}
            </dd>
          </div>
        </dl>
      </CardContent>
    </Card>
  )
}
