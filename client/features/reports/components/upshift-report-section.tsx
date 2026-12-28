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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest,
} from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

import { getReportRows } from "../api"
import type { ReportFilters } from "../types"

const textGroups = {
  monthly: [
    ["modules", "Training modules"],
    ["facilitators", "Facilitation support"],
    ["skills_design", "Human-centered design skills"],
    ["skills_prototyping", "Prototyping and testing skills"],
    ["skills_teamwork", "Teamwork and communication skills"],
    ["technical_support", "Technical support received"],
    ["material_support", "Material support received"],
    ["support_requested", "Support requested from YDF"],
    ["spotlight_team", "Spotlight team"],
    ["spotlight_highlight", "Spotlight highlight"],
    ["spotlight_skill", "Key skill demonstrated"],
  ],
  progress: [
    ["activities", "Key activities completed"],
    ["problem", "Problem statement"],
    ["proposed_solutions", "Proposed solutions"],
    ["innovation", "Innovation"],
    ["impact", "Evidence of community impact"],
    ["sustainability", "Sustainability plan"],
    ["lessons", "Lessons learned"],
    ["expected_results", "Expected results"],
    ["evidence_links", "Media and evidence links"],
    ["stories", "Stories"],
    ["photo_links", "Photo links"],
  ],
  details: [
    ["focal_person", "Focal person"],
    ["district", "Dzongkhag / Thromde"],
    ["community_partners", "Community partners"],
    ["school_partners", "School partners"],
    ["challenges", "Challenges"],
  ],
} as const

const cumulativeGroups = [
  ["cumulative_reached", "Young people reached"],
  ["cumulative_trained", "Young people who completed training"],
  ["task_team", "Task team members"],
  ["educators_reached", "Education professionals reached"],
  ["educators_trained", "Education professionals trained"],
] as const
const monthlyNumbers = [
  ["innovation_groups", "Innovation groups", "1"],
  ["sessions_present", "Attended session places", "1"],
  ["sessions_expected", "Expected session places", "1"],
  ["training_hours", "Training delivery hours", "0.01"],
  ["funds_this_month", "Funds received this month (Nu.)", "0.01"],
] as const
const cumulativeNumbers = [
  ["cumulative_learning_hours", "Learning hours for students", "0.01"],
  ["cumulative_solutions", "Solutions developed", "1"],
  ["budget_received", "Budget received (Nu.)", "0.01"],
  ["budget_used", "Budget used (Nu.)", "0.01"],
] as const
const projectFields = [
  ["name", "Team or project name", 100],
  ["problem", "Community problem", 1200],
  ["solution", "Proposed innovation or solution", 1200],
  ["stage", "Current stage", 80],
] as const

type TextField = (typeof textGroups)[keyof typeof textGroups][number][0]
type GroupField = (typeof cumulativeGroups)[number][0] | "monthly_engaged"
type NumericField = (
  typeof monthlyNumbers | typeof cumulativeNumbers
)[number][0]
type Breakdown = Record<"female" | "male" | "other", number | null>
type Project = Record<(typeof projectFields)[number][0], string>
type Report = Record<TextField, string> &
  Record<GroupField, Breakdown> &
  Record<NumericField, string | number | null> & {
    version: number
    organization: string
    can_edit: boolean
    projects: Project[]
    linked_events: string[]
  }

export function UpshiftReportSection({
  filters,
  initialMonth,
  onMonthChange,
}: {
  filters: ReportFilters
  initialMonth?: string
  onMonthChange?: (month: string) => void
}) {
  const owner = useCurrentUser().data?.id
  const [month, setMonth] = useState(initialMonth ?? "")
  const selectedMonth = month || filters.date_from.slice(0, 7)
  const { organization_id } = filters
  return (
    <Card>
      <CardHeader className="flex flex-wrap items-center justify-between gap-2">
        <CardTitle>UPSHIFT reporting</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid max-w-xs gap-2">
          <Label htmlFor="upshift-month">Reporting month</Label>
          <Input
            id="upshift-month"
            type="month"
            value={selectedMonth}
            onChange={(event) => {
              const next = event.target.value
              confirmLeave(() => {
                setMonth(next)
                onMonthChange?.(next)
              })
            }}
          />
        </div>
        {owner && organization_id && /^\d{4}-\d{2}$/.test(selectedMonth) ? (
          <UpshiftEditor
            key={`${owner}:${organization_id}:${selectedMonth}`}
            owner={owner}
            organizationId={organization_id}
            month={selectedMonth}
          />
        ) : (
          <p className="text-sm text-muted-foreground">
            Choose an Organization / Institution above and select a reporting
            month.
          </p>
        )}
      </CardContent>
    </Card>
  )
}

function UpshiftEditor({
  owner,
  organizationId,
  month,
}: {
  owner: string
  organizationId: string
  month: string
}) {
  const client = useQueryClient()
  const key = ["reports", owner, "upshift", organizationId, month]
  const endpoint = "/api/v1/admin/reports/upshift-month"
  const dateFrom = `${month}-01`
  const params = new URLSearchParams({
    organization_id: organizationId,
    month: dateFrom,
  })
  const query = useQuery({
    queryKey: key,
    queryFn: async ({ signal }) =>
      (
        await authenticatedApiRequest<ApiResponse<Report>>(
          `${endpoint}?${params}`,
          { signal }
        )
      ).data,
  })
  const [edited, setEdited] = useState<Report | null>(null)
  const draft = edited ?? query.data
  const [search, setSearch] = useState("")
  const [yearNumber, monthNumber] = month.split("-").map(Number)
  const dateTo = `${month}-${new Date(Date.UTC(yearNumber, monthNumber, 0)).getUTCDate()}`
  const events = useQuery({
    queryKey: [...key, "events", search],
    queryFn: ({ signal }) =>
      getReportRows(
        "events",
        1,
        10,
        search,
        "desc",
        {
          period: "monthly",
          date_from: dateFrom,
          date_to: dateTo,
          organization_id: organizationId,
          dzongkhag_id: "",
          event_type_id: "",
          event_status: "COMPLETED",
        },
        signal
      ),
    enabled: !!draft?.can_edit && search.trim().length >= 2,
  })
  const save = useMutation({
    mutationFn: async (content: Omit<Report, "organization" | "can_edit">) =>
      (
        await authenticatedApiRequest<ApiResponse<Report>>(
          `${endpoint}?${params}`,
          {
            method: "PUT",
            body: JSON.stringify(content),
          }
        )
      ).data,
    onSuccess: (response) => {
      client.setQueryData(key, response)
      setEdited(null)
      toast.success("UPSHIFT report saved.")
    },
    onError: (error) => toast.error(error.message),
  })
  const sessionEvidence = useMutation({
    mutationFn: async (events: string[]) =>
      (
        await authenticatedApiRequest<
          ApiResponse<{
            sessions_present: number
            sessions_expected: number
            training_hours: string
          }>
        >(`${endpoint}/session-evidence?${params}`, {
          method: "POST",
          body: JSON.stringify({ events }),
        })
      ).data,
    onError: (error) => toast.error(error.message),
  })
  const download = useMutation({
    mutationFn: async (form: "docx" | "pptx") => {
      const blob = await authenticatedApiBlobRequest(
        `${endpoint}/export.${form}?${params}`
      )
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement("a")
      anchor.href = url
      anchor.download = `upshift-${month}.${form}`
      anchor.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    },
    onError: (error) => toast.error(error.message),
  })
  if (query.isError)
    return (
      <div className="flex flex-wrap items-center gap-2">
        <p role="alert">{query.error.message}</p>
        <Button variant="outline" onClick={() => void query.refetch()}>
          Retry
        </Button>
      </div>
    )
  if (!draft) return <p role="status">Loading UPSHIFT report…</p>
  if (!draft.can_edit && !draft.version)
    return (
      <p className="text-sm text-muted-foreground">
        No UPSHIFT report for this month.
      </p>
    )

  const edit = (fields: Partial<Report>) => setEdited({ ...draft, ...fields })
  const textFields = (fields: (typeof textGroups)[keyof typeof textGroups]) =>
    fields.map(([name, label]) => (
      <div className="grid gap-2" key={name}>
        <Label htmlFor={`upshift-${name}`}>{label}</Label>
        <Textarea
          id={`upshift-${name}`}
          maxLength={1200}
          readOnly={!draft.can_edit}
          value={draft[name]}
          onChange={(event) => edit({ [name]: event.target.value })}
        />
      </div>
    ))
  const numbers = (
    fields: typeof monthlyNumbers | typeof cumulativeNumbers
  ) => (
    <div className="grid gap-3 sm:grid-cols-2">
      {fields.map(([name, label, step]) => (
        <div className="grid gap-2" key={name}>
          <Label htmlFor={`upshift-${name}`}>{label}</Label>
          <Input
            id={`upshift-${name}`}
            type="number"
            min="0"
            step={step}
            value={draft[name] ?? ""}
            readOnly={!draft.can_edit}
            onChange={(event) =>
              edit({
                [name]:
                  event.target.value === ""
                    ? null
                    : step === "1"
                      ? Number(event.target.value)
                      : event.target.value,
              })
            }
          />
        </div>
      ))}
    </div>
  )
  const breakdown = (name: GroupField, title: string) => {
    const values = draft[name]
    const total =
      values.female === null || values.male === null
        ? null
        : values.female + values.male + (values.other ?? 0)
    return (
      <fieldset className="space-y-2 border-t pt-2" key={name}>
        <legend className="pr-2 text-sm font-medium">{title}</legend>
        <div className="grid gap-2 sm:grid-cols-3">
          {(["male", "female", "other"] as const).map((gender) => (
            <div className="grid gap-2" key={gender}>
              <Label
                className="capitalize"
                htmlFor={`upshift-${name}-${gender}`}
              >
                {gender}
              </Label>
              <Input
                id={`upshift-${name}-${gender}`}
                min="0"
                max="1000000"
                step="1"
                type="number"
                readOnly={!draft.can_edit}
                value={values[gender] ?? ""}
                onChange={(event) =>
                  edit({
                    [name]: {
                      ...values,
                      [gender]:
                        event.target.value === ""
                          ? null
                          : Number(event.target.value),
                    },
                  })
                }
              />
            </div>
          ))}
        </div>
        {total !== null && (
          <p className="text-sm">Total {total.toLocaleString()}</p>
        )}
      </fieldset>
    )
  }
  const linkEvent = (id: string) => {
    edit({ linked_events: [...draft.linked_events, id] })
    setSearch("")
  }
  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault()
        const content = {
          ...draft,
          can_edit: undefined,
          organization: undefined,
        }
        save.mutate(content)
      }}
    >
      <p className="font-medium">{draft.organization}</p>
      <Tabs defaultValue="monthly">
        <TabsList>
          <TabsTrigger value="monthly">Monthly check-in</TabsTrigger>
          <TabsTrigger value="progress">Progress to date</TabsTrigger>
          <TabsTrigger value="details">Details and evidence</TabsTrigger>
        </TabsList>
        <TabsContent value="monthly" className="space-y-4 pt-3">
          {breakdown("monthly_engaged", "Young people engaged this month")}
          {numbers(monthlyNumbers)}
          {draft.can_edit && draft.linked_events.length > 0 && (
            <div className="space-y-2">
              <Button
                size="sm"
                type="button"
                variant="outline"
                disabled={sessionEvidence.isPending}
                onClick={() => sessionEvidence.mutate(draft.linked_events)}
              >
                Read linked session attendance
              </Button>
              {sessionEvidence.data &&
                sessionEvidence.variables?.join() ===
                  draft.linked_events.join() && (
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm">
                      {sessionEvidence.data.sessions_present} of{" "}
                      {sessionEvidence.data.sessions_expected} places attended ·{" "}
                      {sessionEvidence.data.training_hours} recorded hours
                    </p>
                    <Button
                      size="sm"
                      type="button"
                      variant="outline"
                      onClick={() => {
                        edit(sessionEvidence.data!)
                        sessionEvidence.reset()
                      }}
                    >
                      Use these figures
                    </Button>
                  </div>
                )}
            </div>
          )}
          {textFields(textGroups.monthly)}
          <h3 className="font-medium">Youth projects</h3>
          {draft.projects.map((project, index) => (
            <fieldset key={index} className="space-y-3 border-t pt-3">
              <legend className="pr-2 text-sm font-medium">
                Project {index + 1}
              </legend>
              {projectFields.map(([name, label, maxLength]) => (
                <div className="grid gap-2" key={name}>
                  <Label htmlFor={`upshift-project-${index}-${name}`}>
                    {label}
                  </Label>
                  <Input
                    id={`upshift-project-${index}-${name}`}
                    maxLength={maxLength}
                    required={name === "name" || name === "stage"}
                    readOnly={!draft.can_edit}
                    value={project[name]}
                    onChange={(event) =>
                      edit({
                        projects: draft.projects.map((item, i) =>
                          i === index
                            ? { ...item, [name]: event.target.value }
                            : item
                        ),
                      })
                    }
                  />
                </div>
              ))}
              {draft.can_edit && (
                <Button
                  type="button"
                  variant="outline"
                  onClick={() =>
                    edit({
                      projects: draft.projects.filter((_, i) => i !== index),
                    })
                  }
                >
                  Remove project
                </Button>
              )}
            </fieldset>
          ))}
          {draft.can_edit && (
            <Button
              type="button"
              variant="outline"
              disabled={draft.projects.length >= 40}
              onClick={() =>
                edit({
                  projects: [
                    ...draft.projects,
                    { name: "", problem: "", solution: "", stage: "" },
                  ],
                })
              }
            >
              Add project
            </Button>
          )}
        </TabsContent>
        <TabsContent value="progress" className="space-y-4 pt-3">
          <p className="text-sm text-muted-foreground">
            Enter programme totals through this reporting month. Count each
            person once within each measure.
          </p>
          {cumulativeGroups.map(([name, title]) => breakdown(name, title))}
          {numbers(cumulativeNumbers)}
          {textFields(textGroups.progress)}
        </TabsContent>
        <TabsContent value="details" className="space-y-4 pt-3">
          {textFields(textGroups.details)}
          <h3 className="font-medium">Linked activities</h3>
          {draft.linked_events.map((id, index) => (
            <div className="flex flex-wrap items-center gap-2" key={id}>
              <Link
                className="text-sm underline underline-offset-4"
                href={`/dashboard/events/${id}`}
              >
                Open activity {index + 1}
              </Link>
              {draft.can_edit && (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    edit({
                      linked_events: draft.linked_events.filter(
                        (event) => event !== id
                      ),
                    })
                  }
                >
                  Unlink
                </Button>
              )}
            </div>
          ))}
          {draft.can_edit && draft.linked_events.length < 20 && (
            <div className="space-y-2">
              <Label htmlFor="upshift-event-search">
                Search completed activities from this month
              </Label>
              <Input
                id="upshift-event-search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
              {events.isError && <p role="alert">{events.error.message}</p>}
              {events.isFetching && <p role="status">Searching activities…</p>}
              {events.data?.data.length === 0 && (
                <p className="text-sm">No matching activities.</p>
              )}
              {events.data?.data
                .filter(({ id }) => !draft.linked_events.includes(id))
                .map((event) => (
                  <Button
                    key={event.id}
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => linkEvent(event.id)}
                  >
                    {event.primary}
                  </Button>
                ))}
            </div>
          )}
        </TabsContent>
      </Tabs>
      <div className="flex flex-wrap gap-2">
        {(
          [
            ["docx", "Download progress DOCX"],
            ["pptx", "Download monthly PPTX"],
          ] as const
        ).map(([format, label]) => (
          <Button
            key={format}
            type="button"
            variant="outline"
            disabled={download.isPending || !draft.version || !!edited}
            onClick={() => download.mutate(format)}
          >
            {label}
          </Button>
        ))}
      </div>
      {draft.can_edit && (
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
          submitLabel="Save UPSHIFT report"
        />
      )}
    </form>
  )
}
