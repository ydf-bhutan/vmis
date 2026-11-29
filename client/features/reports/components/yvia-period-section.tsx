"use client"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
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
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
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
  RETURNED: "Returned",
  DZONGKHAG_REVIEW: "Dzongkhag review",
  ADMIN_REVIEW: "Administrator review",
  APPROVED: "Approved",
}

type Action = keyof typeof actionLabels
type Narrative = Record<(typeof narrativeFields)[number][0], string> &
  Record<(typeof budgetFields)[number][0], string | null>

type Report = {
  version: number
  status: keyof typeof statusLabels
  organization: string
  narrative: Narrative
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
  organization: string
  status: keyof typeof statusLabels
}

export function YviaPeriodSection({
  filters,
  onSelect,
}: {
  filters: ReportFilters
  onSelect: (period: PeriodSelection) => void
}) {
  const { organization_id, date_from, date_to } = filters
  const owner = useCurrentUser().data?.id
  const ready = Boolean(owner && organization_id && date_from && date_to)
  const key = [
    "reports",
    owner,
    "yvia-period",
    organization_id,
    date_from,
    date_to,
  ]
  const params = new URLSearchParams({ organization_id, date_from, date_to })
  const endpoint = "/api/v1/admin/reports/yvia-period"
  const [listPage, setListPage] = useState(1)
  const periods = useQuery({
    queryKey: ["reports", owner, "yvia-period-list", listPage],
    queryFn: ({ signal }) =>
      authenticatedApiRequest<PaginatedApiResponse<PeriodListItem>>(
        `${endpoint}/list?page=${listPage}&page_size=5`,
        { signal }
      ),
    enabled: Boolean(owner),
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
    enabled: ready,
  })

  return (
    <Card>
      <CardHeader className="flex flex-wrap items-center justify-between gap-2">
        <CardTitle>Y-VIA progress report</CardTitle>
      </CardHeader>
      <CardContent className="space-y-5">
        {organization_id && (
          <form
            key={`${date_from}:${date_to}`}
            className="flex flex-wrap items-end gap-3"
            onSubmit={(event) => {
              event.preventDefault()
              const fields = new FormData(event.currentTarget)
              onSelect({
                organization_id,
                date_from: String(fields.get("date_from")),
                date_to: String(fields.get("date_to")),
              })
            }}
          >
            <div className="grid gap-2">
              <Label htmlFor="yvia-period-start">Period start</Label>
              <Input
                type="date"
                id="yvia-period-start"
                name="date_from"
                defaultValue={date_from}
                required
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="yvia-period-end">Period end</Label>
              <Input
                type="date"
                id="yvia-period-end"
                name="date_to"
                defaultValue={date_to}
                required
              />
            </div>
            <Button type="submit" variant="outline">
              Open period
            </Button>
          </form>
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
        {!!periods.data?.data.length && (
          <div className="space-y-2">
            <h3 className="text-sm font-medium">Saved period reports</h3>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Organization / Institution</TableHead>
                  <TableHead>Period</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>
                    <span className="sr-only">Actions</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {periods.data.data.map((item) => (
                  <TableRow
                    key={`${item.organization_id}:${item.date_from}:${item.date_to}`}
                  >
                    <TableCell>{item.organization}</TableCell>
                    <TableCell>
                      {item.date_from} to {item.date_to}
                    </TableCell>
                    <TableCell>
                      <StatusBadge>{statusLabels[item.status]}</StatusBadge>
                    </TableCell>
                    <TableCell className="text-right">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          onSelect({
                            organization_id: item.organization_id,
                            date_from: item.date_from,
                            date_to: item.date_to,
                          })
                        }
                      >
                        Open report
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            {(periods.data.meta.has_previous || periods.data.meta.has_next) && (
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
        )}
        {!ready ? (
          <p className="text-sm text-muted-foreground">
            Choose an Organization / Institution and reporting period above.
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
        ) : (
          <PeriodEditor
            key={JSON.stringify(key)}
            report={report.data}
            queryKey={key}
            endpoint={endpoint}
            params={params}
            dateFrom={date_from}
            dateTo={date_to}
          />
        )}
      </CardContent>
    </Card>
  )
}

function PeriodEditor({
  report,
  queryKey,
  endpoint,
  params,
  dateFrom,
  dateTo,
}: {
  report: Report
  queryKey: unknown[]
  endpoint: string
  params: URLSearchParams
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
      client.setQueryData(queryKey, next)
      void client.invalidateQueries({
        queryKey: ["reports", queryKey[1], "yvia-period-list"],
      })
      toast.success("Report updated.")
    },
    onError: (error) => toast.error(error.message),
  })
  const download = useMutation({
    mutationFn: async (form: "docx" | "pdf") => {
      const blob = await authenticatedApiBlobRequest(
        `${endpoint}/export.${form}?${params}`
      )
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement("a")
      anchor.href = url
      anchor.download = `yvia-${dateFrom}-${dateTo}.${form}`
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
          { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() } }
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
        <Table>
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
                <TableCell>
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
                <TableCell>{activity.day}</TableCell>
                <TableCell>
                  {activity.total} total · {activity.male} male ·{" "}
                  {activity.female} female
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Programme registrations</TableHead>
            <TableHead>New this period</TableHead>
            <TableHead>Cumulative</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          <TableRow>
            <TableCell>Volunteers</TableCell>
            <TableCell>{evidence.new_volunteers}</TableCell>
            <TableCell>{evidence.cumulative_volunteers}</TableCell>
          </TableRow>
          <TableRow>
            <TableCell>Coordinators</TableCell>
            <TableCell>{evidence.new_coordinators}</TableCell>
            <TableCell>{evidence.cumulative_coordinators}</TableCell>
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
        {report.version > 0 &&
          (["docx", "pdf"] as const).map((format) => (
            <Button
              key={format}
              size="sm"
              variant="outline"
              disabled={download.isPending || !!edited}
              onClick={() => download.mutate(format)}
            >
              Download {format.toUpperCase()}
            </Button>
          ))}
        {report.actions.map((action) => (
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
    </div>
  )
}
