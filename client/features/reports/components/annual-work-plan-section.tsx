"use client"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { confirmLeave } from "@/lib/leave-guard"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { StatusBadge } from "@/components/ui/status-badge"
import { Textarea } from "@/components/ui/textarea"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest,
} from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

import { getReportRows } from "../api"

type Signoff = { name: string; title: string; day: string | null }
type Action = {
  name: string
  responsible: string
  start_month: number
  due_on: string
  amount: string | null
  funding_source: string
  expected_outcome: string
  completed_on: string | null
  comment: string
  notes: string
  event_id: string | null
}
type Plan = {
  version: number
  department: string
  goal: string
  benchmark: string
  prepared: Signoff
  endorsed: Signoff
  actions: Action[]
  statuses: string[]
}

const planFields = [
  ["department", "Department"],
  ["goal", "Goal"],
  ["benchmark", "Benchmark for success"],
] as const
const actionFields = [
  ["name", "Strategic action"],
  ["responsible", "Responsible"],
  ["funding_source", "Funding source"],
  ["expected_outcome", "Desired output or outcome"],
  ["comment", "Comment"],
  ["notes", "Notes"],
] as const

function currentYear() {
  return Number(
    new Intl.DateTimeFormat("en", {
      year: "numeric",
      timeZone: "Asia/Thimphu",
    }).format(new Date())
  )
}

export function AnnualWorkPlanSection({
  initialYear,
}: {
  initialYear?: number
}) {
  const [year, setYear] = useState(() => initialYear ?? currentYear())
  const [inputYear, setInputYear] = useState(String(year))
  const owner = useCurrentUser().data?.id
  return (
    <Card>
      <CardHeader className="flex flex-wrap items-center justify-between gap-2">
        <CardTitle>Annual Work Plan</CardTitle>
      </CardHeader>
      <CardContent className="space-y-5">
        <form
          className="flex flex-wrap items-end gap-2"
          onSubmit={(event) => {
            event.preventDefault()
            confirmLeave(() => setYear(Number(inputYear)))
          }}
        >
          <div className="grid gap-2">
            <Label htmlFor="work-plan-year">Plan year</Label>
            <Input
              id="work-plan-year"
              type="number"
              required
              min="2000"
              max="2100"
              value={inputYear}
              onChange={(event) => setInputYear(event.target.value)}
            />
          </div>
          <Button type="submit" variant="outline">
            Open plan
          </Button>
        </form>
        {owner && (
          <PlanEditor key={`${owner}:${year}`} owner={owner} year={year} />
        )}
      </CardContent>
    </Card>
  )
}

function PlanEditor({ owner, year }: { owner: string; year: number }) {
  const queryKey = ["reports", owner, "annual-work-plan", year]
  const endpoint = `/api/v1/admin/reports/annual-work-plan/${year}`
  const client = useQueryClient()
  const plan = useQuery({
    queryKey,
    queryFn: async ({ signal }) =>
      (await authenticatedApiRequest<ApiResponse<Plan>>(endpoint, { signal }))
        .data,
  })
  const [edited, setEdited] = useState<Plan | null>(null)
  const [eventSearch, setEventSearch] = useState("")
  const [eventIndex, setEventIndex] = useState<number | null>(null)
  const draft = edited ?? plan.data
  const events = useQuery({
    queryKey: ["reports", owner, "work-plan-events", year, eventSearch],
    queryFn: ({ signal }) =>
      getReportRows(
        "events",
        1,
        10,
        eventSearch,
        "desc",
        {
          period: "yearly",
          date_from: `${year}-01-01`,
          date_to: `${year}-12-31`,
          organization_id: "",
          dzongkhag_id: "",
          event_type_id: "",
          event_status: "COMPLETED",
        },
        signal
      ),
    enabled: eventIndex !== null && eventSearch.trim().length >= 2,
  })
  const save = useMutation({
    mutationFn: async (content: Omit<Plan, "statuses">) =>
      (
        await authenticatedApiRequest<ApiResponse<Plan>>(endpoint, {
          method: "PUT",
          body: JSON.stringify(content),
        })
      ).data,
    onSuccess: (saved) => {
      client.setQueryData(queryKey, saved)
      setEdited(null)
      toast.success("Annual Work Plan saved.")
    },
    onError: (error) => toast.error(error.message),
  })
  const download = useMutation({
    mutationFn: async () => {
      const blob = await authenticatedApiBlobRequest(`${endpoint}/export.xlsx`)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement("a")
      anchor.href = url
      anchor.download = `awp-yvia-${year}.xlsx`
      anchor.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    },
    onError: (error) => toast.error(error.message),
  })

  if (plan.isError) {
    return (
      <div className="flex flex-wrap items-center gap-2">
        <p role="alert">{plan.error.message}</p>
        <Button variant="outline" onClick={() => void plan.refetch()}>
          Retry
        </Button>
      </div>
    )
  }
  if (!draft) return <p role="status">Loading Annual Work Plan…</p>

  const updateAction = (index: number, change: Partial<Action>) =>
    setEdited({
      ...draft,
      actions: draft.actions.map((action, position) =>
        position === index ? { ...action, ...change } : action
      ),
    })
  return (
    <form
      className="space-y-5"
      onSubmit={(event) => {
        event.preventDefault()
        const content = { ...draft, statuses: undefined }
        save.mutate(content)
      }}
    >
      <h3 className="font-medium">{year} plan</h3>
      {planFields.map(([name, label]) => (
        <div className="grid gap-2" key={name}>
          <Label htmlFor={`awp-${name}`}>{label}</Label>
          <Textarea
            id={`awp-${name}`}
            maxLength={500}
            value={draft[name]}
            onChange={(event) =>
              setEdited({ ...draft, [name]: event.target.value })
            }
          />
        </div>
      ))}
      {draft.actions.map((action, index) => (
        <fieldset key={index} className="space-y-4 border-t pt-4">
          <legend className="pr-2 text-sm font-medium">
            Action {index + 1}
          </legend>
          {draft.statuses[index] && !edited && (
            <StatusBadge>{draft.statuses[index]}</StatusBadge>
          )}
          <div className="grid gap-4 md:grid-cols-2">
            {actionFields.map(([name, label]) => (
              <div className="grid gap-2" key={name}>
                <Label htmlFor={`awp-${index}-${name}`}>{label}</Label>
                <Input
                  id={`awp-${index}-${name}`}
                  required={name === "name" || name === "responsible"}
                  maxLength={500}
                  value={action[name]}
                  onChange={(event) =>
                    updateAction(index, { [name]: event.target.value })
                  }
                />
              </div>
            ))}
            <div className="grid gap-2">
              <Label htmlFor={`awp-start-${index}`}>Start month (1–12)</Label>
              <Input
                id={`awp-start-${index}`}
                type="number"
                min="1"
                max="12"
                required
                value={action.start_month || ""}
                onChange={(event) =>
                  updateAction(index, {
                    start_month: Number(event.target.value),
                  })
                }
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor={`awp-due-${index}`}>Due date</Label>
              <Input
                id={`awp-due-${index}`}
                type="date"
                required
                min={`${year}-01-01`}
                max={`${year}-12-31`}
                value={action.due_on}
                onChange={(event) =>
                  updateAction(index, { due_on: event.target.value })
                }
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor={`awp-amount-${index}`}>
                Planned amount (Nu.)
              </Label>
              <Input
                id={`awp-amount-${index}`}
                type="number"
                min="0"
                step="0.01"
                value={action.amount ?? ""}
                onChange={(event) =>
                  updateAction(index, { amount: event.target.value || null })
                }
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor={`awp-completed-${index}`}>Completion date</Label>
              <Input
                id={`awp-completed-${index}`}
                type="date"
                min={`${year}-01-01`}
                max={`${year}-12-31`}
                value={action.completed_on ?? ""}
                onChange={(event) =>
                  updateAction(index, {
                    completed_on: event.target.value || null,
                  })
                }
              />
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {action.event_id ? (
              <>
                <Link
                  className="text-sm underline underline-offset-4"
                  href={`/dashboard/events/${action.event_id}`}
                >
                  Open linked event
                </Link>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => updateAction(index, { event_id: null })}
                >
                  Unlink
                </Button>
              </>
            ) : (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => {
                  setEventIndex(eventIndex === index ? null : index)
                  setEventSearch("")
                }}
              >
                Link completed event
              </Button>
            )}
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => {
                setEventIndex(null)
                setEdited({
                  ...draft,
                  actions: draft.actions.filter(
                    (_, position) => position !== index
                  ),
                })
              }}
            >
              Remove action
            </Button>
          </div>
          {eventIndex === index && (
            <div className="space-y-2">
              <Label htmlFor="awp-event-search">Search completed events</Label>
              <Input
                id="awp-event-search"
                value={eventSearch}
                onChange={(event) => setEventSearch(event.target.value)}
              />
              {events.isError && <p role="alert">{events.error.message}</p>}
              {events.isFetching && <p role="status">Searching events…</p>}
              {events.data?.data.length === 0 && (
                <p className="text-sm">No matching events.</p>
              )}
              {events.data?.data.map((event) => (
                <Button
                  key={event.id}
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    updateAction(index, { event_id: event.id })
                    setEventIndex(null)
                  }}
                >
                  {event.primary}
                </Button>
              ))}
            </div>
          )}
        </fieldset>
      ))}
      <Button
        type="button"
        variant="outline"
        disabled={draft.actions.length >= 40}
        onClick={() =>
          setEdited({
            ...draft,
            actions: [
              ...draft.actions,
              {
                name: "",
                responsible: "",
                start_month: 1,
                due_on: "",
                amount: null,
                funding_source: "",
                expected_outcome: "",
                completed_on: null,
                comment: "",
                notes: "",
                event_id: null,
              },
            ],
          })
        }
      >
        Add action
      </Button>
      <div className="grid gap-4 md:grid-cols-2">
        {(["prepared", "endorsed"] as const).map((kind) => (
          <fieldset key={kind} className="space-y-3 border-t pt-3">
            <legend className="pr-2 text-sm font-medium">
              {kind === "prepared" ? "Prepared by" : "Endorsed by"}
            </legend>
            {(["name", "title", "day"] as const).map((field) => (
              <div className="grid gap-2" key={field}>
                <Label htmlFor={`awp-${kind}-${field}`}>
                  {field === "name"
                    ? "Name"
                    : field === "title"
                      ? "Title"
                      : "Date"}
                </Label>
                <Input
                  id={`awp-${kind}-${field}`}
                  type={field === "day" ? "date" : "text"}
                  maxLength={500}
                  value={draft[kind][field] ?? ""}
                  onChange={(event) =>
                    setEdited({
                      ...draft,
                      [kind]: {
                        ...draft[kind],
                        [field]:
                          field === "day"
                            ? event.target.value || null
                            : event.target.value,
                      },
                    })
                  }
                />
              </div>
            ))}
          </fieldset>
        ))}
      </div>
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          variant="outline"
          disabled={download.isPending || !plan.data?.version || !!edited}
          onClick={() => download.mutate()}
        >
          Download XLSX
        </Button>
      </div>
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
        submitLabel="Save plan"
      />
    </form>
  )
}
