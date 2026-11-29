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
import type { SelectionRun } from "../types"
import { SelectionReport } from "./auto-selection"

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
      <SelectionReport id={id} run={run} />
      <Tabs defaultValue="selected">
        <TabsList aria-label="Selection results">
          <TabsTrigger value="selected">Selected</TabsTrigger>
          <TabsTrigger
            value="waitlist"
            disabled={run.eligible_count === run.selected_count}
          >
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
    queryFn: ({ signal }) => listSelectionResults(id, group, page, signal, run.id),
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
                <TableCell>
                  {group === "waitlist"
                    ? person.position - run.selected_count
                    : person.position}
                </TableCell>
                <TableCell className="wrap-anywhere whitespace-normal">
                  {person.name}
                  {person.name !== person.username && (
                    <span className="ml-2 text-muted-foreground">
                      {person.username}
                    </span>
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
