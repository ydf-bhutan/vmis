"use client"

import { useState } from "react"
import Link from "next/link"
import { EllipsisVertical, FileUp } from "lucide-react"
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
import { FormActions } from "@/components/form-actions"
import { UnsavedChangesGuard } from "@/components/unsaved-changes-guard"
import { confirmLeave } from "@/lib/leave-guard"
import { RefreshButton } from "@/components/list-toolbar"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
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
import { Textarea } from "@/components/ui/textarea"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  uploadEventPdf,
  validateEventPdf,
} from "@/features/events/api/event-upload"
import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest,
} from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"

import type { ReportFilters } from "../types"

const narrativeFields = [
  ["overview", "Overview"],
  ["achievements", "Key achievements"],
  ["challenges", "Challenges and risks"],
  ["opportunities", "Opportunities"],
  ["upcoming_plans", "Upcoming plans"],
] as const

const budgetFields = [
  ["funds_raised", "Funds raised from external donors"],
  ["funds_received", "Funds received from P&SD"],
  ["expenditure", "Expenditure this period"],
] as const

const actionLabels = {
  save: "Save draft",
  submit: "Submit for review",
  forward: "Forward to Administrator",
  return: "Return report",
  approve: "Approve report",
}

const statusLabels = {
  DRAFT: "Draft",
  RETURNED: "Returned for updates",
  DZONGKHAG_REVIEW: "Review",
  ADMIN_REVIEW: "Under Administrator review",
  APPROVED: "Approved",
}

type Action = keyof typeof actionLabels
type Narrative = Record<(typeof narrativeFields)[number][0], string> &
  Record<(typeof budgetFields)[number][0], string | null> & {
    attachment_file_id: string | null
  }

type PeriodAttachment = {
  file_id: string
  filename: string
  size_bytes: number
}

type Report = {
  report_id: string | null
  version: number
  status: keyof typeof statusLabels
  organization: string
  narrative: Narrative
  attachment: PeriodAttachment | null
  review_comment: string | null
  actions: Action[]
  evidence: {
    activities: {
      event_id: string
      title: string
      day: string
      male: number
      female: number
      total: number
      shared: boolean
      outcomes: string
      annexes: string[]
    }[]
    missing_reports: number
    new_volunteers: number
    cumulative_volunteers: number
    new_coordinators: number
    cumulative_coordinators: number
  }
}

type PeriodSelection = Pick<
  ReportFilters,
  "organization_id" | "date_from" | "date_to"
>
type PeriodListItem = PeriodSelection & {
  report_id: string
  organization: string
  status: keyof typeof statusLabels
  attachment: PeriodAttachment | null
  can_delete: boolean
}

async function downloadAttachment(
  endpoint: string,
  period: PeriodSelection,
  reportId: string
) {
  const params = new URLSearchParams({
    organization_id: period.organization_id,
    date_from: period.date_from,
    date_to: period.date_to,
    report_id: reportId,
  })
  const response = await authenticatedApiRequest<
    ApiResponse<{ download_url: string }>
  >(`${endpoint}/attachment/download-url?${params}`)
  const anchor = document.createElement("a")
  anchor.href = response.data.download_url
  anchor.rel = "noreferrer"
  anchor.click()
}

export function YviaPeriodSection({
  filters,
  onSelect,
  title = "Y-VIA progress report",
  uploadOnly = false,
  canCreate = true,
}: {
  filters: ReportFilters
  onSelect: (period: PeriodSelection) => void
  title?: string
  uploadOnly?: boolean
  canCreate?: boolean
}) {
  const { organization_id, date_from, date_to } = filters
  const queryClient = useQueryClient()
  const owner = useCurrentUser().data?.id
  const [listPage, setListPage] = useState(1)
  const [editorOpen, setEditorOpen] = useState(false)
  const [selectedReportId, setSelectedReportId] = useState<string | null>(null)
  const [periodStart, setPeriodStart] = useState(date_from)
  const [periodEnd, setPeriodEnd] = useState(date_to)
  const [deleting, setDeleting] = useState<PeriodListItem | null>(null)
  const ready = Boolean(owner && organization_id && date_from && date_to)
  const key = [
    "reports",
    owner,
    "yvia-period",
    selectedReportId,
    organization_id,
    date_from,
    date_to,
  ]
  const params = new URLSearchParams({ organization_id, date_from, date_to })
  if (selectedReportId) params.set("report_id", selectedReportId)
  const endpoint = "/api/v1/admin/reports/yvia-period"
  const periods = useQuery({
    queryKey: ["reports", owner, "yvia-period-list", listPage],
    queryFn: ({ signal }) =>
      authenticatedApiRequest<PaginatedApiResponse<PeriodListItem>>(
        `${endpoint}/list?page=${listPage}&page_size=5`,
        { signal }
      ),
    enabled: Boolean(owner),
  })
  const deleteReport = useMutation({
    mutationFn: async (item: PeriodListItem) => {
      const deleteParams = new URLSearchParams({
        organization_id: item.organization_id,
        date_from: item.date_from,
        date_to: item.date_to,
        report_id: item.report_id,
      })
      await authenticatedApiRequest(`${endpoint}?${deleteParams}`, {
        method: "DELETE",
      })
    },
    onSuccess: async () => {
      setDeleting(null)
      setEditorOpen(false)
      setSelectedReportId(null)
      toast.success("Draft report deleted.")
      await queryClient.invalidateQueries({
        queryKey: ["reports", owner, "yvia-period-list"],
      })
    },
    onError: (error) => toast.error(error.message),
  })
  const report = useQuery({
    queryKey: key,
    queryFn: async ({ signal }) =>
      (
        await authenticatedApiRequest<ApiResponse<Report>>(
          `${endpoint}?${params}`,
          { signal }
        )
      ).data,
    enabled: editorOpen && ready,
  })

  return (
    <Card>
      <CardHeader className="flex flex-wrap items-center justify-between gap-2">
        <CardTitle>{title}</CardTitle>
        <RefreshButton
          onRefresh={() => void periods.refetch()}
          refreshing={periods.isFetching}
          refreshLabel="Refresh saved reports"
        />
        {canCreate && (
          <Button
            variant={editorOpen ? "outline" : "default"}
            onClick={() => {
              if (editorOpen) {
                confirmLeave(() => setEditorOpen(false))
              } else {
                setSelectedReportId(null)
                setPeriodStart(date_from)
                setPeriodEnd(date_to)
                setEditorOpen(true)
              }
            }}
          >
            {editorOpen ? "Close form" : "Create report"}
          </Button>
        )}
      </CardHeader>
      <CardContent className="space-y-5">
        {editorOpen && organization_id && (
          <div className="flex flex-wrap items-end gap-3">
            <div className="grid gap-2">
              <Label htmlFor="yvia-period-start">Period start</Label>
              <Input
                type="date"
                id="yvia-period-start"
                name="date_from"
                value={periodStart}
                onChange={(event) => setPeriodStart(event.currentTarget.value)}
                required
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="yvia-period-end">Period end</Label>
              <Input
                type="date"
                id="yvia-period-end"
                name="date_to"
                value={periodEnd}
                onChange={(event) => setPeriodEnd(event.currentTarget.value)}
                required
              />
            </div>
            <Button
              type="button"
              variant="outline"
              disabled={!periodStart || !periodEnd || periodStart > periodEnd}
              onClick={() =>
                confirmLeave(() => {
                  setSelectedReportId(null)
                  onSelect({
                    organization_id,
                    date_from: periodStart,
                    date_to: periodEnd,
                  })
                })
              }
            >
              Continue
            </Button>
          </div>
        )}
        {periods.isError && (
          <div className="flex flex-wrap items-center gap-3">
            <p role="alert" className="text-sm">
              {periods.error.message}
            </p>
            <Button
              size="sm"
              variant="outline"
              onClick={() => void periods.refetch()}
            >
              Retry saved reports
            </Button>
          </div>
        )}
        <div className="space-y-2">
          <TableFrame className="bg-transparent">
            <Table responsive>
              <TableHeader>
                <TableRow>
                  <TableHead>Organization / Institution</TableHead>
                  <TableHead>Reporting period</TableHead>
                  <TableHead>Uploaded document</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {periods.isPending ? (
                  <TableRow>
                    <TableCell
                      colSpan={5}
                      className="h-20 text-center text-muted-foreground"
                    >
                      Loading saved reports…
                    </TableCell>
                  </TableRow>
                ) : periods.isError ? (
                  <TableRow>
                    <TableCell
                      colSpan={5}
                      className="h-20 text-center text-muted-foreground"
                    >
                      Saved reports could not be loaded. Retry above.
                    </TableCell>
                  </TableRow>
                ) : periods.data?.data.length ? (
                  periods.data.data.map((item) => (
                    <TableRow key={item.report_id}>
                      <TableCell mobile="title">{item.organization}</TableCell>
                      <TableCell mobileLabel="Reporting period">
                        {item.date_from} to {item.date_to}
                      </TableCell>
                      <TableCell mobile="wide" mobileLabel="Uploaded document">
                        {item.attachment?.filename ?? "Not uploaded"}
                      </TableCell>
                      <TableCell mobile="status">
                        <StatusBadge>{statusLabels[item.status]}</StatusBadge>
                      </TableCell>
                      <TableCell mobile="action" className="text-right">
                        <DropdownMenu>
                          <DropdownMenuTrigger
                            render={
                              <Button
                                variant="ghost"
                                size="icon-sm"
                                aria-label={`Actions for ${item.organization} report`}
                              />
                            }
                          >
                            <EllipsisVertical aria-hidden="true" />
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end">
                            <DropdownMenuItem
                              onClick={() =>
                                confirmLeave(() => {
                                  setSelectedReportId(item.report_id)
                                  onSelect({
                                    organization_id: item.organization_id,
                                    date_from: item.date_from,
                                    date_to: item.date_to,
                                  })
                                  setEditorOpen(true)
                                })
                              }
                            >
                              Manage report
                            </DropdownMenuItem>
                            {item.attachment && (
                              <DropdownMenuItem
                                onClick={() =>
                                  void downloadAttachment(
                                    endpoint,
                                    item,
                                    item.report_id
                                  ).catch((error: Error) =>
                                    toast.error(error.message)
                                  )
                                }
                              >
                                Download submitted PDF
                              </DropdownMenuItem>
                            )}
                            {item.can_delete && (
                              <DropdownMenuItem
                                className="text-destructive focus:text-destructive"
                                onClick={() => setDeleting(item)}
                              >
                                Delete report
                              </DropdownMenuItem>
                            )}
                          </DropdownMenuContent>
                        </DropdownMenu>
                      </TableCell>
                    </TableRow>
                  ))
                ) : (
                  <TableRow>
                    <TableCell
                      colSpan={5}
                      className="h-20 text-center text-muted-foreground"
                    >
                      No saved reports yet. Select Create report to start one.
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </TableFrame>
          {(periods.data?.meta.has_previous || periods.data?.meta.has_next) && (
            <div className="flex justify-end gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={!periods.data.meta.has_previous}
                onClick={() => setListPage((page) => page - 1)}
              >
                Previous
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={!periods.data.meta.has_next}
                onClick={() => setListPage((page) => page + 1)}
              >
                Next
              </Button>
            </div>
          )}
        </div>
        {editorOpen &&
          (!ready ? (
            <p className="text-sm text-muted-foreground">
              {!organization_id
                ? "No active Organization / Institution is assigned to this coordinator account."
                : "Choose a reporting period above."}
            </p>
          ) : report.isPending ? (
            <p role="status" className="text-sm text-muted-foreground">
              Loading report…
            </p>
          ) : report.isError ? (
            <div className="flex flex-wrap items-center gap-3">
              <p role="alert" className="text-sm">
                {report.error.message}
              </p>
              <Button
                size="sm"
                variant="outline"
                onClick={() => void report.refetch()}
              >
                Retry
              </Button>
            </div>
          ) : uploadOnly ? (
            <PeriodDocumentEditor
              key={JSON.stringify(key)}
              report={report.data}
              queryKey={key}
              endpoint={endpoint}
              params={params}
              onReportCreated={setSelectedReportId}
              dateFrom={date_from}
              dateTo={date_to}
            />
          ) : (
            <PeriodEditor
              key={JSON.stringify(key)}
              report={report.data}
              queryKey={key}
              endpoint={endpoint}
              params={params}
              onReportCreated={setSelectedReportId}
              dateFrom={date_from}
              dateTo={date_to}
            />
          ))}
      </CardContent>
      <AlertDialog
        open={Boolean(deleting)}
        onOpenChange={(open) => !open && setDeleting(null)}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Delete this report?</AlertDialogTitle>
            <AlertDialogDescription>
              This permanently removes the draft report and its uploaded PDF.
              Reports under review cannot be deleted.
            </AlertDialogDescription>
            <div className="flex justify-end gap-2">
              <AlertDialogCancel render={<Button variant="outline" />}>
                Cancel
              </AlertDialogCancel>
              <Button
                variant="destructive"
                disabled={deleteReport.isPending}
                onClick={() => deleting && deleteReport.mutate(deleting)}
              >
                Delete report
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </Card>
  )
}

function PeriodDocumentEditor({
  report,
  queryKey,
  endpoint,
  params,
  onReportCreated,
  dateFrom,
  dateTo,
}: {
  report: Report
  queryKey: unknown[]
  endpoint: string
  params: URLSearchParams
  onReportCreated: (reportId: string) => void
  dateFrom: string
  dateTo: string
}) {
  const client = useQueryClient()
  const access = usePermissions()
  const [file, setFile] = useState<File | null>(null)
  const reportId = report.report_id
  const canEdit = report.actions.includes("save")
  const save = useMutation({
    mutationFn: async (action: "save" | "submit") => {
      if (action === "submit" && !file && !report.attachment)
        throw new Error("Upload your completed report PDF before submitting.")
      let uploadedFileId = report.narrative.attachment_file_id
      let newlyUploadedId: string | null = null
      if (file) {
        uploadedFileId = await uploadEventPdf(file)
        newlyUploadedId = uploadedFileId
      }
      try {
        return (
          await authenticatedApiRequest<ApiResponse<Report>>(
            `${endpoint}?${params}`,
            {
              method: "PUT",
              body: JSON.stringify({
                action,
                version: report.version,
                narrative: {
                  ...report.narrative,
                  attachment_file_id: uploadedFileId,
                },
              }),
            }
          )
        ).data
      } catch (error) {
        if (newlyUploadedId)
          await authenticatedApiRequest(
            `/api/v1/files/${encodeURIComponent(newlyUploadedId)}`,
            { method: "DELETE" }
          ).catch(() => undefined)
        throw error
      }
    },
    onSuccess: (next) => {
      setFile(null)
      if (next.report_id) onReportCreated(next.report_id)
      client.setQueryData(queryKey, next)
      void client.invalidateQueries({
        queryKey: ["reports", queryKey[1], "yvia-period-list"],
      })
      toast.success("Report updated.")
    },
    onError: (error) => toast.error(error.message),
  })

  return (
    <div className="space-y-5 border-t pt-5">
      <UnsavedChangesGuard when={Boolean(file)} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-medium">{report.organization}</h3>
          <p className="text-sm text-muted-foreground">
            Reporting period: {dateFrom} to {dateTo}
          </p>
        </div>
        <StatusBadge>{statusLabels[report.status]}</StatusBadge>
      </div>
      {report.review_comment && (
        <p className="text-sm">Review comment: {report.review_comment}</p>
      )}
      <div className="rounded-lg border p-4">
        <div className="flex items-start gap-3">
          <FileUp className="mt-0.5 size-5 text-muted-foreground" />
          <div className="min-w-0 flex-1 space-y-3">
            <div>
              <Label htmlFor="cluster-report-document">
                Completed report (PDF)
              </Label>
              <p className="text-sm text-muted-foreground">
                Upload the report document prepared by your Organization /
                Institution. PDF only, up to 10 MB.
              </p>
            </div>
            {report.attachment && reportId && !file && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-md bg-muted/40 p-3 text-sm">
                <span className="truncate">{report.attachment.filename}</span>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    void downloadAttachment(
                      endpoint,
                      {
                        organization_id: params.get("organization_id") ?? "",
                        date_from: dateFrom,
                        date_to: dateTo,
                      },
                      reportId
                    ).catch((error: Error) => toast.error(error.message))
                  }
                >
                  Download current report
                </Button>
              </div>
            )}
            <Input
              id="cluster-report-document"
              type="file"
              accept="application/pdf,.pdf"
              disabled={
                !canEdit || !access.can("files.upload") || save.isPending
              }
              onChange={(event) => {
                const next = event.currentTarget.files?.[0] ?? null
                const error = next ? validateEventPdf(next) : null
                if (error) {
                  toast.error(error)
                  event.currentTarget.value = ""
                  return
                }
                setFile(next)
              }}
            />
            {!access.can("files.upload") && (
              <p className="text-sm text-muted-foreground">
                Your account does not have permission to upload files.
              </p>
            )}
            {file && (
              <p className="text-sm text-muted-foreground">
                Selected: {file.name} ({(file.size / 1024 / 1024).toFixed(1)}{" "}
                MB)
              </p>
            )}
          </div>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        {report.actions.map((action) => (
          <Button
            key={action}
            size="sm"
            variant={action === "save" ? "outline" : "default"}
            disabled={
              save.isPending ||
              (action === "submit" &&
                ((!file && !report.attachment) || !access.can("files.upload")))
            }
            onClick={() => save.mutate(action as "save" | "submit")}
          >
            {save.isPending && save.variables === action
              ? action === "submit"
                ? "Uploading and submitting…"
                : "Uploading and saving…"
              : actionLabels[action]}
          </Button>
        ))}
      </div>
    </div>
  )
}

function PeriodEditor({
  report,
  queryKey,
  endpoint,
  params,
  onReportCreated,
  dateFrom,
  dateTo,
}: {
  report: Report
  queryKey: unknown[]
  endpoint: string
  params: URLSearchParams
  onReportCreated: (reportId: string) => void
  dateFrom: string
  dateTo: string
}) {
  const client = useQueryClient()
  const [edited, setEdited] = useState<{
    version: number
    narrative: Narrative
  } | null>(null)
  const [reason, setReason] = useState("")
  const [suggestion, setSuggestion] = useState("")
  const reportId = report.report_id
  const draft = edited?.narrative ?? report.narrative
  const canEdit = report.actions.includes("save")
  const save = useMutation({
    mutationFn: async (action: Action) =>
      (
        await authenticatedApiRequest<ApiResponse<Report>>(
          `${endpoint}?${params}`,
          {
            method: "PUT",
            body: JSON.stringify({
              action,
              version: edited?.version ?? report.version,
              ...(canEdit ? { narrative: draft } : {}),
              ...(action === "return" ? { comment: reason } : {}),
            }),
          }
        )
      ).data,
    onSuccess: (next) => {
      setEdited(null)
      setReason("")
      if (next.report_id) onReportCreated(next.report_id)
      client.setQueryData(queryKey, next)
      void client.invalidateQueries({
        queryKey: ["reports", queryKey[1], "yvia-period-list"],
      })
      toast.success("Report updated.")
    },
    onError: (error) => toast.error(error.message),
  })
  const download = useMutation({
    mutationFn: async () => {
      const blob = await authenticatedApiBlobRequest(
        `${endpoint}/export.docx?${params}`
      )
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement("a")
      anchor.href = url
      anchor.download = `yvia-${dateFrom}-${dateTo}-${report.report_id}.docx`
      anchor.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    },
    onError: (error) => toast.error(error.message),
  })
  const generate = useMutation({
    mutationFn: async () =>
      (
        await authenticatedApiRequest<ApiResponse<{ overview: string }>>(
          `${endpoint}/draft-overview?${params}`,
          {
            method: "POST",
            headers: { "Idempotency-Key": crypto.randomUUID() },
          }
        )
      ).data.overview,
    onSuccess: setSuggestion,
    onError: (error) => toast.error(error.message),
  })
  const update = (key: keyof Narrative, value: string | null) =>
    setEdited({
      version: edited?.version ?? report.version,
      narrative: { ...draft, [key]: value },
    })
  const { evidence } = report

  if (!report.version && !canEdit) {
    return (
      <p className="text-sm text-muted-foreground">
        No submitted report for this period.
      </p>
    )
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium">{report.organization}</p>
        <StatusBadge>{statusLabels[report.status]}</StatusBadge>
      </div>
      {report.review_comment && (
        <p className="text-sm">Review comment: {report.review_comment}</p>
      )}
      {report.attachment && reportId && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border bg-muted/40 p-3 text-sm">
          <span className="min-w-0 truncate">
            Submitted document: {report.attachment.filename}
          </span>
          <Button
            size="sm"
            variant="outline"
            onClick={() =>
              void downloadAttachment(
                endpoint,
                {
                  organization_id: params.get("organization_id") ?? "",
                  date_from: dateFrom,
                  date_to: dateTo,
                },
                reportId
              ).catch((error: Error) => toast.error(error.message))
            }
          >
            Download submitted PDF
          </Button>
        </div>
      )}
      {evidence.missing_reports > 0 && (
        <p role="status" className="text-sm text-muted-foreground">
          {evidence.missing_reports} completed{" "}
          {evidence.missing_reports === 1
            ? "activity needs"
            : "activities need"}{" "}
          a submitted event report.
        </p>
      )}
      {evidence.activities.length > 0 && (
        <Table responsive>
          <TableHeader>
            <TableRow>
              <TableHead>Activity</TableHead>
              <TableHead>Date</TableHead>
              <TableHead>Verified attendance</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {evidence.activities.map((activity) => (
              <TableRow key={activity.event_id}>
                <TableCell mobile="title">
                  <Link
                    className="underline underline-offset-4"
                    href={`/dashboard/events/${activity.event_id}`}
                  >
                    {activity.title}
                  </Link>
                  {activity.shared && (
                    <p className="text-xs text-muted-foreground">
                      Shared event
                    </p>
                  )}
                  {(!activity.outcomes || !activity.annexes.length) && (
                    <p className="text-xs text-muted-foreground">
                      Missing{" "}
                      {!activity.outcomes && !activity.annexes.length
                        ? "outcomes and annexes"
                        : !activity.outcomes
                          ? "outcomes"
                          : "annexes"}
                    </p>
                  )}
                </TableCell>
                <TableCell mobileLabel="Date">{activity.day}</TableCell>
                <TableCell mobileLabel="Verified attendance">
                  {activity.total} total · {activity.male} male ·{" "}
                  {activity.female} female
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      <Table responsive>
        <TableHeader>
          <TableRow>
            <TableHead>Programme registrations</TableHead>
            <TableHead>New this period</TableHead>
            <TableHead>Cumulative</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          <TableRow>
            <TableCell mobile="title">Volunteers</TableCell>
            <TableCell mobileLabel="New this period">
              {evidence.new_volunteers}
            </TableCell>
            <TableCell mobileLabel="Cumulative">
              {evidence.cumulative_volunteers}
            </TableCell>
          </TableRow>
          <TableRow>
            <TableCell mobile="title">Coordinators</TableCell>
            <TableCell mobileLabel="New this period">
              {evidence.new_coordinators}
            </TableCell>
            <TableCell mobileLabel="Cumulative">
              {evidence.cumulative_coordinators}
            </TableCell>
          </TableRow>
        </TableBody>
      </Table>
      {canEdit && evidence.activities.length > 0 && (
        <div className="space-y-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => generate.mutate()}
            disabled={generate.isPending || save.isPending}
          >
            {generate.isPending
              ? "Drafting overview…"
              : "Draft overview with Vimo"}
          </Button>
          {suggestion && (
            <div className="space-y-2 rounded-md border p-3">
              <p className="text-sm font-medium">Suggested overview</p>
              <p className="text-sm whitespace-pre-wrap">{suggestion}</p>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => {
                  update("overview", suggestion)
                  setSuggestion("")
                }}
              >
                {draft.overview ? "Replace overview" : "Use overview"}
              </Button>
            </div>
          )}
        </div>
      )}
      <div className="grid gap-4">
        {narrativeFields.map(([name, label]) => (
          <div className="grid gap-2" key={name}>
            <Label htmlFor={`yvia-${name}`}>{label}</Label>
            <Textarea
              id={`yvia-${name}`}
              value={draft[name]}
              maxLength={8000}
              readOnly={!canEdit}
              onChange={(event) => update(name, event.target.value)}
            />
          </div>
        ))}
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        {budgetFields.map(([name, label]) => (
          <div className="grid gap-2" key={name}>
            <Label htmlFor={`yvia-${name}`}>{label} (Nu.)</Label>
            <Input
              id={`yvia-${name}`}
              type="number"
              min="0"
              max="99999999999"
              step="0.01"
              value={draft[name] ?? ""}
              readOnly={!canEdit}
              onChange={(event) => update(name, event.target.value || null)}
            />
          </div>
        ))}
      </div>
      {report.actions.includes("return") && (
        <div className="grid gap-2">
          <Label htmlFor="yvia-return-reason">Reason for returning</Label>
          <Textarea
            id="yvia-return-reason"
            value={reason}
            maxLength={2000}
            onChange={(event) => setReason(event.target.value)}
          />
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        {report.version > 0 && (
          <Button
            size="sm"
            variant="outline"
            disabled={download.isPending || !!edited}
            title="Word document in the Y-VIA report template"
            onClick={() => download.mutate()}
          >
            Download report
          </Button>
        )}
        {/* The dock saves edits; an untouched report can still be started. */}
        {report.actions
          .filter((action) => action !== "save" || (!edited && !report.version))
          .map((action) => (
            <Button
              key={action}
              size="sm"
              variant={
                action === "return" || action === "save" ? "outline" : "default"
              }
              disabled={
                save.isPending ||
                (action === "return" && !reason.trim()) ||
                (action === "submit" &&
                  (!draft.overview.trim() || !evidence.activities.length))
              }
              onClick={() => save.mutate(action)}
            >
              {actionLabels[action]}
            </Button>
          ))}
      </div>
      {canEdit && (
        <FormActions
          contentBelow
          changes={{
            dirty: Boolean(edited),
            discard() {
              setEdited(null)
              return () => setEdited(edited)
            },
          }}
          pending={save.isPending}
          submitLabel={actionLabels.save}
          onSave={() => save.mutate("save")}
        />
      )}
    </div>
  )
}
