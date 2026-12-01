"use client"

import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import {
  deleteConsolidatedReport,
  getConsolidatedPreview,
  saveConsolidatedReport,
} from "../api"
import type { ConsolidatedReportInput, ReportFilters } from "../types"

const narrativeFields = [
  [
    "activities",
    "Activities",
    "Summarize the activities delivered in this period.",
  ],
  ["achievements", "Outcomes", "Describe evidenced outcomes and improvements."],
  [
    "challenges",
    "Challenges",
    "Record constraints, gaps, and unresolved risks.",
  ],
  [
    "recommendations",
    "Recommendations",
    "Set out specific follow-up actions, owners, or support needed.",
  ],
  ["remarks", "Additional remarks", "Add useful context not covered above."],
] as const

export function ConsolidatedReportEditor({
  filters,
  dzongkhags = [],
}: {
  filters: ReportFilters
  dzongkhags?: { id: string; label: string }[]
}) {
  const queryClient = useQueryClient()
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [selectedDzongkhag, setSelectedDzongkhag] = useState("")
  const dzongkhagId =
    filters.dzongkhag_id ||
    selectedDzongkhag ||
    (dzongkhags.length === 1 ? dzongkhags[0].id : "")
  const [edits, setEdits] = useState<{
    key: string
    value: {
      title: string
      activities: string
      achievements: string
      challenges: string
      recommendations: string
      remarks: string
    }
  } | null>(null)
  const preview = useQuery({
    queryKey: [
      "reports",
      "consolidated-preview",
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
  const editKey = `${dzongkhagId}:${filters.date_from}:${filters.date_to}:${preview.data?.existing_id ?? "new"}`
  const serverDraft = {
    title: preview.data?.title ?? "",
    activities: preview.data?.activities ?? "",
    achievements: preview.data?.achievements ?? "",
    challenges: preview.data?.challenges ?? "",
    recommendations: preview.data?.recommendations ?? "",
    remarks: preview.data?.remarks ?? "",
  }
  const draft = edits?.key === editKey ? edits.value : serverDraft
  const updateDraft = (next: typeof draft) =>
    setEdits({ key: editKey, value: next })

  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: ["reports"] })
  }
  const save = useMutation({
    mutationFn: (submission: {
      workflow_action: "SAVE_DRAFT" | "SUBMIT"
      draft?: typeof draft
    }) => {
      const payload: ConsolidatedReportInput = {
        dzongkhag_id: dzongkhagId,
        date_from: filters.date_from,
        date_to: filters.date_to,
        ...(submission.draft ?? draft),
        workflow_action: submission.workflow_action,
      }
      return saveConsolidatedReport(payload, preview.data?.existing_id)
    },
    onSuccess: async (_data, input) => {
      toast.success(
        input.workflow_action === "SUBMIT"
          ? "Consolidated report submitted to the Administrator."
          : preview.data?.existing_id
            ? "Draft consolidated report saved."
            : "Draft consolidated report created."
      )
      await refresh()
    },
    onError: (error) =>
      toast.error(
        error instanceof Error ? error.message : "Could not save the report."
      ),
  })
  const remove = useMutation({
    mutationFn: () => deleteConsolidatedReport(preview.data!.existing_id!),
    onSuccess: async () => {
      setDeleteOpen(false)
      toast.success("Draft consolidated report deleted.")
      await refresh()
    },
    onError: (error) =>
      toast.error(
        error instanceof Error ? error.message : "Could not delete the report."
      ),
  })

  if (!dzongkhagId)
    return (
      <Card>
        <CardHeader>
          <CardTitle>Prepare a consolidated report</CardTitle>
          <p className="text-sm text-muted-foreground">
            Choose an assigned Dzongkhag for this reporting period.
          </p>
        </CardHeader>
        <CardContent>
          {dzongkhags.length ? (
            <Select
              value={selectedDzongkhag}
              onValueChange={(value) => setSelectedDzongkhag(value ?? "")}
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
          ) : (
            <p className="text-sm text-muted-foreground">
              No active Dzongkhag assignment is available for this account.
            </p>
          )}
        </CardContent>
      </Card>
    )
  if (preview.isPending) return <Skeleton className="h-96" />
  if (preview.isError)
    return (
      <Card>
        <CardHeader>
          <CardTitle>Could not prepare the consolidated report</CardTitle>
        </CardHeader>
        <CardContent>
          <Button variant="outline" onClick={() => void preview.refetch()}>
            Try again
          </Button>
        </CardContent>
      </Card>
    )

  const data = preview.data!
  const editable = !data.status || ["DRAFT", "RETURNED"].includes(data.status)
  const canDelete =
    Boolean(data.existing_id) &&
    ["DRAFT", "RETURNED"].includes(data.status ?? "")
  const stats = [
    ["Eligible source reports", data.stats.source_reports],
    ["Completed events", data.stats.relevant_events],
    ["Reporting schools/clusters", data.stats.reporting_schools],
  ] as const

  return (
    <Card>
      <CardHeader>
        <CardTitle>Prepare a consolidated report</CardTitle>
        <p className="text-sm text-muted-foreground">
          {data.dzongkhag_name}, {data.date_from} to {data.date_to}. Counts use
          distinct source events and verified attendance records.
        </p>
        {!data.existing_id && (
          <Button
            disabled={save.isPending}
            onClick={() =>
              save.mutate({
                workflow_action: "SAVE_DRAFT",
                draft: {
                  ...draft,
                  title: `${data.dzongkhag_name} report (${data.date_from} to ${data.date_to})`,
                },
              })
            }
          >
            Create report
          </Button>
        )}
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {stats.map(([label, value]) => (
            <div key={label} className="rounded-lg border p-3">
              <p className="text-xs text-muted-foreground">{label}</p>
              <p className="mt-1 text-xl font-semibold tabular-nums">{value}</p>
            </div>
          ))}
        </div>
        {data.review_comment && (
          <div className="rounded-lg border p-3 text-sm">
            <p className="font-medium">Administrator feedback</p>
            <p className="mt-1 text-muted-foreground">{data.review_comment}</p>
          </div>
        )}
        <div className="grid gap-2">
          <Label htmlFor="consolidated-title">Report title</Label>
          <Input
            id="consolidated-title"
            value={draft.title}
            disabled={!editable}
            maxLength={200}
            onChange={(event) =>
              updateDraft({ ...draft, title: event.target.value })
            }
          />
        </div>
        <div className="grid gap-5 lg:grid-cols-2">
          {narrativeFields.map(([key, label, placeholder]) => (
            <div key={key} className="grid gap-2">
              <Label htmlFor={`consolidated-${key}`}>{label}</Label>
              <Textarea
                id={`consolidated-${key}`}
                value={draft[key]}
                disabled={!editable}
                maxLength={20000}
                rows={5}
                placeholder={placeholder}
                onChange={(event) =>
                  updateDraft({
                    ...draft,
                    [key]: event.target.value,
                  })
                }
              />
            </div>
          ))}
        </div>
        {editable && (
          <div className="flex flex-wrap justify-end gap-2">
            {canDelete && (
              <Button variant="outline" onClick={() => setDeleteOpen(true)}>
                Delete draft
              </Button>
            )}
            <Button
              variant="outline"
              disabled={save.isPending}
              onClick={() => save.mutate({ workflow_action: "SAVE_DRAFT" })}
            >
              Save draft
            </Button>
            <Button
              disabled={save.isPending || data.stats.source_reports < 1}
              onClick={() => save.mutate({ workflow_action: "SUBMIT" })}
            >
              Submit to Administrator
            </Button>
          </div>
        )}
        <div className="space-y-3">
          <h3 className="font-medium">Source school and cluster reports</h3>
          {data.sources.length ? (
            <div className="overflow-hidden rounded-lg border">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Event</TableHead>
                    <TableHead>Organization / Institution</TableHead>
                    <TableHead>Date</TableHead>
                    <TableHead className="text-right">Attendance</TableHead>
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.sources.map((source) => (
                    <TableRow key={source.report_id}>
                      <TableCell className="font-medium">
                        {source.event_title}
                      </TableCell>
                      <TableCell>{source.organization || "—"}</TableCell>
                      <TableCell>{source.event_date}</TableCell>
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
          ) : (
            <p className="text-sm text-muted-foreground">
              No submitted school or cluster reports are available for this
              period.
            </p>
          )}
        </div>
      </CardContent>
      <AlertDialog open={deleteOpen} onOpenChange={setDeleteOpen}>
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Delete this draft report?</AlertDialogTitle>
            <AlertDialogDescription>
              This removes the consolidated draft. Its source event reports are
              not changed.
            </AlertDialogDescription>
            <div className="flex justify-end gap-2">
              <AlertDialogCancel render={<Button variant="outline" />}>
                Cancel
              </AlertDialogCancel>
              <Button
                disabled={remove.isPending}
                onClick={() => remove.mutate()}
              >
                Delete draft
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </Card>
  )
}
