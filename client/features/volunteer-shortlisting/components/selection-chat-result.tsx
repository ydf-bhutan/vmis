"use client"

import { useState } from "react"
import { Button } from "@/components/ui/button"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useManagementQuery } from "@/features/management/hooks/use-management-mutation"
import { listSelectionResults } from "../api/shortlists-api"
import {
  waitlistedCount,
  type RankingSignal,
  type SelectionRun,
} from "../types"
import { rankingDescription, SelectionReport } from "./auto-selection"

export function SelectionChatResult({
  id,
  run,
}: {
  id: string
  run: SelectionRun
}) {
  return (
    <div className="grid min-w-0 gap-3">
      <h3 className="font-medium">Selection saved</h3>
      {!!run.ranking?.length && (
        <p className="text-sm">
          Ranked by {rankingDescription(run.ranking, run.preference_labels)}.
        </p>
      )}
      {run.algorithm === "rank-delegated-tenure-v1" && (
        <p className="text-sm">
          Tied places went to the earliest enrolled volunteers. Record order
          resolved matching enrollment dates.
        </p>
      )}
      {run.algorithm === "rank-user-choice-v1" && (
        <p className="text-sm">You chose who filled the tied places.</p>
      )}
      {run.algorithm === "rank-mixed-ties-v1" && (
        <p className="text-sm">
          You chose some tied places and used enrollment order for the others.
        </p>
      )}
      <SelectionReport id={id} run={run} />
      <Tabs defaultValue="selected">
        <TabsList aria-label="Selection results">
          <TabsTrigger value="selected">Selected</TabsTrigger>
          <TabsTrigger value="waitlist" disabled={waitlistedCount(run) === 0}>
            Waitlist
          </TabsTrigger>
        </TabsList>
        <TabsContent value="selected">
          <ResultPage id={id} run={run} group="selected" />
        </TabsContent>
        <TabsContent value="waitlist">
          <ResultPage id={id} run={run} group="waitlist" />
        </TabsContent>
      </Tabs>
    </div>
  )
}

function ResultPage({
  id,
  run,
  group,
}: {
  id: string
  run: SelectionRun
  group: "selected" | "waitlist"
}) {
  const [page, setPage] = useState(1)
  const results = useManagementQuery({
    queryKey: [
      "management",
      "volunteer-shortlists",
      "selection-results",
      id,
      run.id,
      group,
      page,
    ],
    queryFn: ({ signal }) =>
      listSelectionResults(id, group, page, signal, run.id),
  })

  if (results.isPending) return <p role="status">Loading volunteers...</p>
  if (results.isError) {
    return (
      <div className="grid justify-items-start gap-2">
        <p role="alert">{results.error.message}</p>
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => void results.refetch()}
        >
          Try again
        </Button>
      </div>
    )
  }

  const { data, meta } = results.data
  return (
    <div className="grid min-w-0 gap-2">
      {data.length ? (
        <Table
          responsive
          aria-label={
            group === "selected"
              ? "Selected volunteers"
              : "Waitlisted volunteers"
          }
        >
          <TableHeader>
            <TableRow>
              <TableHead className="w-20">Position</TableHead>
              <TableHead>Volunteer</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.map((person) => (
              <TableRow key={person.position}>
                <TableCell mobileLabel="Position">
                  {group === "waitlist"
                    ? person.position - run.selected_count
                    : person.position}
                </TableCell>
                <TableCell
                  mobile="title"
                  className="wrap-anywhere whitespace-normal"
                >
                  {person.name}
                  {person.name !== person.username && (
                    <span className="ml-2 text-muted-foreground">
                      {person.username}
                    </span>
                  )}
                  {!!run.ranking?.length && (
                    <div className="mt-1 text-xs text-muted-foreground">
                      {run.ranking
                        .map((signal) =>
                          evidenceText(signal, person.evidence?.[signal])
                        )
                        .join(" · ")}
                    </div>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      ) : (
        <p>No volunteers are visible on this page.</p>
      )}
      {(meta.has_previous || meta.has_next) && (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={!meta.has_previous}
            onClick={() => setPage(page - 1)}
          >
            Previous
          </Button>
          <span className="text-muted-foreground">
            Page {page} of {meta.total_pages}
          </span>
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={!meta.has_next}
            onClick={() => setPage(page + 1)}
          >
            Next
          </Button>
        </div>
      )}
    </div>
  )
}

function evidenceText(signal: RankingSignal, value: string | null | undefined) {
  if (signal === "verified_hours")
    return value === null || value === undefined
      ? "No verified hours on record"
      : `${value} verified hours`
  if (signal === "attended_events")
    return `${value ?? 0} attended events on record`
  if (signal === "preferred_location")
    return value == null
      ? "Location unavailable"
      : value === "true"
        ? "Preferred location"
        : "Outside preferred location"
  return value === "true"
    ? "Met preferred event count"
    : "Below preferred event count"
}
