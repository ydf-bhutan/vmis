"use client"

import { useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { programmeData } from "../programme-api"
import { programmeDate } from "./programme-analytics-panel"
import type { ReportFilters } from "../types"

type Candidate = { event_id: string; title: string; day: string }
type Activity = Candidate & {
  location: string
  male: number
  female: number
  total: number
  partners: string
  outcomes: string
  initiative: string[]
  report_available: boolean
  shared: boolean
}
type Evidence = {
  organization: string
  activities: Activity[]
  session_candidates: Candidate[]
  new_volunteers: number
  cumulative_volunteers: number
  new_coordinators: number
  cumulative_coordinators: number
  missing_reports: number
}
type Sessions = {
  youth_engaged: number
  male: number
  female: number
  session_count: number
  sessions_present: number
  sessions_expected: number
  training_hours: number | string
}

export function ProgrammeEvidence({
  account,
  filters,
  sessionsOnly,
}: {
  account: string
  filters: ReportFilters
  sessionsOnly: boolean
}) {
  const { organization_id, date_from, date_to } = filters
  const evidence = useQuery({
    queryKey: [
      "reports",
      account,
      "programme-evidence",
      organization_id,
      date_from,
      date_to,
    ],
    queryFn: ({ signal }) =>
      programmeData<Evidence>(
        `/evidence?${new URLSearchParams({ organization_id, date_from, date_to })}`,
        { signal }
      ),
  })
  if (evidence.isPending) return <Skeleton className="h-32" />
  if (evidence.isError)
    return (
      <div role="alert" className="flex flex-wrap items-center gap-2 text-sm">
        <p>{evidence.error.message || "Could not load report evidence."}</p>
        <Button
          variant="outline"
          size="sm"
          onClick={() => void evidence.refetch()}
        >
          Try again
        </Button>
      </div>
    )
  return (
    <Card>
      <CardContent className="space-y-4">
        <div>
          <h3 className="font-semibold">{evidence.data.organization}</h3>
          <p className="text-sm text-muted-foreground">
            {programmeDate(date_from)} – {programmeDate(date_to)}
          </p>
        </div>
        {sessionsOnly ? (
          <SessionSelection
            candidates={evidence.data.session_candidates}
            organization={organization_id}
            month={date_from}
          />
        ) : (
          <YviaEvidence data={evidence.data} />
        )}
      </CardContent>
    </Card>
  )
}

function YviaEvidence({ data }: { data: Evidence }) {
  return (
    <>
      <section className="space-y-2">
        <h4 className="text-sm font-semibold">
          Activities and new initiatives
        </h4>
        {data.missing_reports > 0 && (
          <p className="text-sm text-muted-foreground">
            {data.missing_reports} completed activities have no submitted
            activity report.
          </p>
        )}
        {data.activities.length ? (
          <Table responsive>
            <TableHeader>
              <TableRow>
                <TableHead>Activity</TableHead>
                <TableHead>Verified participants</TableHead>
                <TableHead>Partners and outcomes</TableHead>
                <TableHead>Initiative</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.activities.map((activity) => (
                <TableRow key={activity.event_id}>
                  <TableCell
                    mobile="title"
                    className="min-w-44 whitespace-normal"
                  >
                    <p className="font-medium">{activity.title}</p>
                    <p className="text-xs text-muted-foreground">
                      {programmeDate(activity.day)}
                      {activity.location && ` · ${activity.location}`}
                    </p>
                    {activity.shared && (
                      <p className="text-xs text-muted-foreground">
                        Shared event
                      </p>
                    )}
                  </TableCell>
                  <TableCell mobileLabel="Verified participants">
                    {activity.total} total · {activity.male} male ·{" "}
                    {activity.female} female
                  </TableCell>
                  <TableCell
                    mobile="wide"
                    mobileLabel="Partners and outcomes"
                    className="min-w-48 whitespace-normal"
                  >
                    {activity.partners && <p>Partners — {activity.partners}</p>}
                    {activity.outcomes && <p>Outcomes — {activity.outcomes}</p>}
                    {!activity.partners &&
                      !activity.outcomes &&
                      (activity.report_available
                        ? "—"
                        : "No activity report submitted")}
                  </TableCell>
                  <TableCell
                    mobile="wide"
                    mobileLabel="Initiative"
                    className="min-w-48 whitespace-normal"
                  >
                    {activity.initiative.some(Boolean) ? (
                      <dl className="space-y-1">
                        {[
                          "Name",
                          "Objective",
                          "Outcome",
                          "Value added",
                          "Status",
                          "YDF alignment",
                        ].map(
                          (label, index) =>
                            activity.initiative[index] && (
                              <div key={label}>
                                <dt className="text-xs text-muted-foreground">
                                  {label}
                                </dt>
                                <dd>{activity.initiative[index]}</dd>
                              </div>
                            )
                        )}
                      </dl>
                    ) : (
                      "—"
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : (
          <p className="text-sm text-muted-foreground">
            No activity reports are available for this period.
          </p>
        )}
      </section>
      <section className="space-y-2 border-t pt-4">
        <h4 className="text-sm font-semibold">
          Volunteer and coordinator registrations
        </h4>
        <Table responsive>
          <TableHeader>
            <TableRow>
              <TableHead>Category</TableHead>
              <TableHead>New this period</TableHead>
              <TableHead>Cumulative to period end</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            <TableRow>
              <TableCell mobile="title">Volunteers</TableCell>
              <TableCell mobileLabel="New this period">
                {data.new_volunteers}
              </TableCell>
              <TableCell mobileLabel="Cumulative to period end">
                {data.cumulative_volunteers}
              </TableCell>
            </TableRow>
            <TableRow>
              <TableCell mobile="title">Coordinators</TableCell>
              <TableCell mobileLabel="New this period">
                {data.new_coordinators}
              </TableCell>
              <TableCell mobileLabel="Cumulative to period end">
                {data.cumulative_coordinators}
              </TableCell>
            </TableRow>
          </TableBody>
        </Table>
      </section>
    </>
  )
}

function SessionSelection({
  candidates,
  organization,
  month,
}: {
  candidates: Candidate[]
  organization: string
  month: string
}) {
  const [selected, setSelected] = useState<string[]>([])
  const sessions = useMutation({
    mutationFn: () =>
      programmeData<Sessions>(
        `/session-evidence?${new URLSearchParams({ organization_id: organization, month })}`,
        { method: "POST", body: JSON.stringify({ events: selected }) }
      ),
  })
  if (!candidates.length)
    return (
      <p className="text-sm text-muted-foreground">
        No completed activities have finalized session attendance for this
        month.
      </p>
    )
  return (
    <section className="space-y-3">
      <h4 className="text-sm font-semibold">Training and attendance</h4>
      <p className="text-sm text-muted-foreground">
        Select up to 20 UPSHIFT activities with finalized session attendance.
      </p>
      <ul className="divide-y rounded-lg border">
        {candidates.map((activity) => (
          <li key={activity.event_id}>
            <Label className="flex cursor-pointer gap-3 px-3 py-2">
              <Checkbox
                checked={selected.includes(activity.event_id)}
                disabled={
                  sessions.isPending ||
                  (selected.length >= 20 &&
                    !selected.includes(activity.event_id))
                }
                onCheckedChange={(checked) => {
                  sessions.reset()
                  setSelected((values) =>
                    checked
                      ? [...values, activity.event_id]
                      : values.filter((id) => id !== activity.event_id)
                  )
                }}
              />
              <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
                {activity.title}
                <span className="text-xs text-muted-foreground">
                  {programmeDate(activity.day)}
                </span>
              </span>
            </Label>
          </li>
        ))}
      </ul>
      <Button
        variant="outline"
        loading={sessions.isPending}
        disabled={!selected.length}
        onClick={() => sessions.mutate()}
      >
        Calculate session totals
      </Button>
      {sessions.isError && (
        <p role="alert" className="text-sm text-destructive">
          {sessions.error.message}
        </p>
      )}
      {sessions.data && (
        <div
          role="status"
          className="space-y-1 rounded-lg border bg-muted/30 p-3 text-sm"
        >
          <p>
            <strong>{sessions.data.youth_engaged}</strong> unique attendees ·{" "}
            {sessions.data.male} male · {sessions.data.female} female
          </p>
          <p>
            <strong>{sessions.data.training_hours}</strong> training hours
            across {sessions.data.session_count} sessions
          </p>
          <p>
            <strong>
              {sessions.data.sessions_present} of{" "}
              {sessions.data.sessions_expected}
            </strong>{" "}
            expected session attendances verified
          </p>
          {sessions.data.sessions_expected > 0 && (
            <p>
              <strong>
                {(
                  (100 * sessions.data.sessions_present) /
                  sessions.data.sessions_expected
                ).toFixed(1)}
                %
              </strong>{" "}
              recorded session attendance
            </p>
          )}
          <p className="text-xs text-muted-foreground">
            One person can attend multiple sessions.
          </p>
        </div>
      )}
    </section>
  )
}
