"use client"

import { useState, type ComponentProps } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  XAxis,
  YAxis,
} from "recharts"
import {
  ChevronLeft,
  ChevronRight,
  Download,
  MessageSquareText,
  Search,
  Star,
  Trash2,
} from "lucide-react"
import { toast } from "sonner"
import { EmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import {
  ChartContainer,
  ChartTooltip,
  type ChartConfig,
} from "@/components/ui/chart"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Choice } from "@/features/locations/components/management-controls"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { deleteFeedbackSubmission, exportFeedback } from "../api"
import {
  feedbackKeys,
  useFeedbackAnalytics,
  useFeedbackSubmission,
  useFeedbackSubmissions,
  useQualitativeFeedback,
} from "../hooks"
import type {
  FeedbackFilters,
  FeedbackAnalytics,
  FeedbackView,
  QualitativeFeedbackFilters,
} from "../types"
import { FeedbackSettingsPage } from "./feedback-settings-page"

const initialFilters: FeedbackFilters = {
  page: 1,
  search: "",
  role_code: "",
  submitted_from: "",
  submitted_to: "",
  sort_by: "submitted_at",
  sort_order: "desc",
}
const colors = ["#2563eb", "#0d9488", "#ca8a04", "#ea580c", "#dc2626"]
const chartConfig: ChartConfig = {
  responses: { label: "Responses", color: "#2563eb" },
}
const roleOptions = [
  { value: "all", label: "All roles" },
  { value: "AUTHENTICATED_USER", label: "User" },
  { value: "VOLUNTEER", label: "Volunteer" },
  { value: "CLUSTER_COORDINATOR", label: "Cluster Coordinator" },
  { value: "DZONGKHAG_COORDINATOR", label: "Dzongkhag Coordinator" },
]

function ChoiceResults({
  question,
}: {
  question: FeedbackAnalytics["choices"][number]
}) {
  const rows = Object.entries(question.distribution).map(
    ([name, responses]) => ({ name, responses })
  )
  return (
    <div className="space-y-4">
      {question.responses === 0 && (
        <p className="py-6 text-sm text-muted-foreground">
          No responses for this question in the selected period.
        </p>
      )}
      <ul
        className="space-y-4 text-sm"
        aria-label={`${question.prompt} response distribution`}
      >
        {rows.map((row) => {
          const percentage = question.responses
            ? Math.round((row.responses * 100) / question.responses)
            : 0
          return (
            <li key={row.name} className="space-y-1.5">
              <div className="flex items-start justify-between gap-4">
                <span className="min-w-0 [overflow-wrap:anywhere]">
                  {row.name}
                </span>
                <span className="shrink-0 text-muted-foreground tabular-nums">
                  {row.responses} ({percentage}%)
                </span>
              </div>
              <div
                className="h-2.5 overflow-hidden rounded-full bg-muted"
                aria-hidden="true"
              >
                <div
                  className="h-full rounded-full bg-primary-button"
                  style={{ width: `${percentage}%` }}
                />
              </div>
            </li>
          )
        })}
      </ul>
      {question.question_type === "CHECKBOX" && (
        <p className="text-xs text-muted-foreground">
          Respondents may select more than one option.
        </p>
      )}
    </div>
  )
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value))
}

function SearchField({
  id,
  label,
  value,
  onChange,
}: {
  id: string
  label: string
  value: string
  onChange: (value: string) => void
}) {
  return (
    <div className="grid w-full max-w-xs gap-2">
      <Label htmlFor={id} className="sr-only">
        {label}
      </Label>
      <div className="relative">
        <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          id={id}
          className="bg-white pl-9"
          placeholder={label}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      </div>
    </div>
  )
}

function ExportMenu({
  view,
  filters,
}: {
  view: FeedbackView
  filters: FeedbackFilters
}) {
  const [format, setFormat] = useState<"csv" | "xlsx" | null>(null)
  async function download(next: "csv" | "xlsx") {
    setFormat(next)
    try {
      const blob = await exportFeedback(next, filters, view)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement("a")
      anchor.href = url
      anchor.download = `vmis-feedback-${view}.${next}`
      anchor.click()
      URL.revokeObjectURL(url)
      toast.success("Feedback export downloaded.")
    } catch (error) {
      toast.error(
        error instanceof Error ? error.message : "Feedback export failed."
      )
    } finally {
      setFormat(null)
    }
  }
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant="outline"
            className="bg-white"
            disabled={Boolean(format)}
          />
        }
      >
        <Download /> {format ? "Exporting..." : "Export"}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem onClick={() => void download("csv")}>
          Export as CSV
        </DropdownMenuItem>
        <DropdownMenuItem onClick={() => void download("xlsx")}>
          Export as XLSX
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

function WrittenSummary({
  question,
  filters,
}: {
  question: { question_key: string; prompt: string; responses: number }
  filters: FeedbackFilters
}) {
  const [page, setPage] = useState(1)
  const responses = useQualitativeFeedback({
    page,
    search: "",
    question_key: question.question_key,
    role_code: filters.role_code,
    submitted_from: filters.submitted_from,
    submitted_to: filters.submitted_to,
    sort_order: "desc",
  })
  return (
    <section className="min-w-0 rounded-lg border bg-card p-5 sm:p-6">
      <h3 className="font-medium">{question.prompt}</h3>
      <p className="mt-1 text-xs text-muted-foreground">
        {question.responses}{" "}
        {question.responses === 1 ? "response" : "responses"}
      </p>
      {responses.isPending ? (
        <Skeleton className="mt-5 h-20" />
      ) : responses.isError ? (
        <div className="mt-5 space-y-2" role="alert">
          <p className="text-sm text-destructive">Could not load responses.</p>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void responses.refetch()}
          >
            Retry
          </Button>
        </div>
      ) : responses.data.data.length ? (
        <>
          <div className="mt-4 divide-y">
            {responses.data.data.map((response) => (
              <p
                key={`${response.submission_id}-${response.question_key}`}
                className="py-3 text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap"
              >
                {response.response}
              </p>
            ))}
          </div>
          <DataTablePagination
            page={responses.data.meta.page}
            pageSize={responses.data.meta.page_size}
            totalItems={responses.data.meta.total_items}
            onPageChange={setPage}
          />
        </>
      ) : (
        <p className="mt-5 text-sm text-muted-foreground">No responses yet.</p>
      )}
    </section>
  )
}

function SummaryTab({
  filters,
  setFilters,
}: {
  filters: FeedbackFilters
  setFilters: React.Dispatch<React.SetStateAction<FeedbackFilters>>
}) {
  const permissions = usePermissions()
  const [charts, setCharts] = useState<Record<string, "pie" | "bar">>({})
  const query = useFeedbackAnalytics({
    search: filters.search,
    submitted_from: filters.submitted_from,
    submitted_to: filters.submitted_to,
    analytics_sort: "position",
    role_code: filters.role_code,
  })
  if (query.isPending)
    return (
      <div className="grid gap-5 md:grid-cols-2">
        <Skeleton className="h-48" />
        <Skeleton className="h-48" />
      </div>
    )
  if (query.isError)
    return (
      <EmptyState
        icon={MessageSquareText}
        title="Analytics could not be loaded"
        description={query.error.message}
        action={
          <Button variant="outline" onClick={() => void query.refetch()}>
            Retry
          </Button>
        }
      />
    )
  return (
    <div className="space-y-6">
      <div className="grid gap-3 sm:grid-cols-3">
        {[
          ["Submissions", query.data.total_submissions],
          ["Respondents", query.data.respondents],
          ["Active questions", query.data.active_questions],
        ].map(([label, value]) => (
          <Card key={label}>
            <CardContent>
              <p className="text-sm text-muted-foreground">{label}</p>
              <p className="mt-1 text-2xl font-semibold tabular-nums">
                {value}
              </p>
            </CardContent>
          </Card>
        ))}
      </div>
      <div className="grid items-end gap-3 sm:grid-cols-[minmax(0,20rem)_11rem_1fr] [&>div>label]:sr-only">
        <SearchField
          id="summary-search"
          label="Search questions"
          value={filters.search}
          onChange={(search) =>
            setFilters((current) => ({ ...current, search }))
          }
        />
        <Choice
          label="Role"
          value={filters.role_code || "all"}
          onChange={(value) =>
            setFilters((current) => ({
              ...current,
              role_code: value === "all" ? "" : value,
            }))
          }
          options={roleOptions}
        />
        {permissions.can("feedback.export") && (
          <div className="justify-self-end">
            <ExportMenu view="summary" filters={filters} />
          </div>
        )}
      </div>
      {query.data.ratings.length ? (
        <div className="grid gap-5">
          {query.data.ratings.map((question) => {
            const type = charts[question.question_key] ?? "bar"
            const rows = [1, 2, 3, 4, 5].map((rating, index) => ({
              rating: `${rating}`,
              responses: question.distribution[String(rating)] ?? 0,
              percentage: question.responses
                ? Math.round(
                    ((question.distribution[String(rating)] ?? 0) * 1000) /
                      question.responses
                  ) / 10
                : 0,
              fill: colors[index],
            }))
            const tooltip: ComponentProps<typeof ChartTooltip>["content"] = (
              props
            ) => {
              const row = props.payload?.[0]?.payload as
                (typeof rows)[number] | undefined
              return props.active && row ? (
                <div className="rounded-lg border bg-background p-2 text-xs shadow">
                  <p className="font-medium">{row.rating}</p>
                  <p>
                    {row.responses} responses · {row.percentage}%
                  </p>
                </div>
              ) : null
            }
            return (
              <section
                key={question.question_key}
                className="rounded-lg border bg-card p-5"
              >
                <Tabs
                  value={type}
                  onValueChange={(value) => {
                    if (value === "bar" || value === "pie") {
                      setCharts((current) => ({
                        ...current,
                        [question.question_key]: value,
                      }))
                    }
                  }}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h3 className="font-medium">{question.prompt}</h3>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {question.responses} valid responses
                      </p>
                    </div>
                    <TabsList aria-label={`Chart type for ${question.prompt}`}>
                      <TabsTrigger value="bar">Bar</TabsTrigger>
                      <TabsTrigger value="pie">Pie</TabsTrigger>
                    </TabsList>
                  </div>
                  <TabsContent value={type}>
                    {question.responses ? (
                      <ChartContainer
                        config={chartConfig}
                        className="mt-4 h-[260px] w-full"
                        aria-label={`${question.prompt} response chart`}
                      >
                        {type === "bar" ? (
                          <BarChart
                            data={rows}
                            accessibilityLayer
                            margin={{ right: 12 }}
                          >
                            <CartesianGrid vertical={false} />
                            <XAxis
                              dataKey="rating"
                              tickLine={false}
                              axisLine={false}
                            />
                            <YAxis
                              allowDecimals={false}
                              tickLine={false}
                              axisLine={false}
                            />
                            <ChartTooltip cursor={false} content={tooltip} />
                            <Bar dataKey="responses" radius={[5, 5, 0, 0]}>
                              {rows.map((row) => (
                                <Cell key={row.rating} fill={row.fill} />
                              ))}
                            </Bar>
                          </BarChart>
                        ) : (
                          <PieChart accessibilityLayer>
                            <ChartTooltip content={tooltip} />
                            <Pie
                              data={rows.filter((row) => row.responses)}
                              dataKey="responses"
                              nameKey="rating"
                              innerRadius={45}
                              outerRadius={85}
                              paddingAngle={2}
                            >
                              {rows
                                .filter((row) => row.responses)
                                .map((row) => (
                                  <Cell key={row.rating} fill={row.fill} />
                                ))}
                            </Pie>
                          </PieChart>
                        )}
                      </ChartContainer>
                    ) : (
                      <p className="mt-8 py-12 text-center text-sm text-muted-foreground">
                        No responses for this question in the selected period.
                      </p>
                    )}
                    <div className="mt-3 flex flex-wrap gap-x-4 gap-y-2 text-xs text-muted-foreground">
                      {rows.map((row) => (
                        <span
                          key={row.rating}
                          className="flex items-center gap-1.5"
                        >
                          <span
                            className="size-2.5 rounded-sm"
                            style={{ backgroundColor: row.fill }}
                          />
                          {row.rating}
                        </span>
                      ))}
                    </div>
                  </TabsContent>
                </Tabs>
              </section>
            )
          })}
        </div>
      ) : !query.data.written.length && !(query.data.choices ?? []).length ? (
        <EmptyState
          icon={MessageSquareText}
          title="No questions"
          description="No rating questions match the active filters."
        />
      ) : null}
      {(query.data.choices ?? []).map((question) => (
        <section
          key={question.question_key}
          className="rounded-lg border bg-card p-5"
        >
          <h3 className="font-medium">{question.prompt}</h3>
          <p className="mt-1 text-xs text-muted-foreground">
            {question.responses} responses
          </p>
          <ChoiceResults question={question} />
        </section>
      ))}
      {query.data.written.length > 0 && (
        <div className="grid gap-5">
          {query.data.written.map((question) => (
            <WrittenSummary
              key={`${question.question_key}-${filters.role_code}-${filters.submitted_from}-${filters.submitted_to}`}
              question={question}
              filters={filters}
            />
          ))}
        </div>
      )}
    </div>
  )
}

function QuestionTab({
  filters,
  setFilters,
}: {
  filters: FeedbackFilters
  setFilters: React.Dispatch<React.SetStateAction<FeedbackFilters>>
}) {
  const permissions = usePermissions()
  const analytics = useFeedbackAnalytics({
    submitted_from: filters.submitted_from,
    submitted_to: filters.submitted_to,
    role_code: filters.role_code,
  })
  const [selected, setSelected] = useState("")
  const [page, setPage] = useState(1)
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc")
  const questions = [
    ...(analytics.data?.ratings.map((item) => ({
      ...item,
      kind: "rating" as const,
    })) ?? []),
    ...(analytics.data?.written.map((item) => ({
      ...item,
      kind: "text" as const,
    })) ?? []),
    ...(analytics.data?.choices?.map((item) => ({
      ...item,
      kind: "choice" as const,
    })) ?? []),
  ].sort((a, b) => a.position - b.position)
  const effectiveSelected = questions.some(
    (item) => item.question_key === selected
  )
    ? selected
    : questions[0]?.question_key || ""
  const selectedQuestion = questions.find(
    (item) => item.question_key === effectiveSelected
  )
  const qualitativeFilters: QualitativeFeedbackFilters = {
    page,
    search: filters.search,
    question_key: effectiveSelected,
    role_code: filters.role_code,
    submitted_from: filters.submitted_from,
    submitted_to: filters.submitted_to,
    sort_order: sortOrder,
  }
  const responses = useQualitativeFeedback(
    qualitativeFilters,
    selectedQuestion?.kind === "text"
  )
  if (analytics.isPending) return <Skeleton className="h-80" />
  if (analytics.isError)
    return (
      <EmptyState
        icon={MessageSquareText}
        title="Questions could not be loaded"
        description={analytics.error.message}
      />
    )
  if (!questions.length)
    return (
      <EmptyState
        icon={MessageSquareText}
        title="No feedback questions"
        description="Add a question to the feedback form."
      />
    )
  const change = (update: Partial<FeedbackFilters>) => {
    setPage(1)
    setFilters((current) => ({ ...current, ...update }))
  }
  const selectQuestion = (key: string) => {
    setSelected(key)
    setPage(1)
    setFilters((current) => ({ ...current, search: "" }))
  }
  const responseCount =
    selectedQuestion?.kind === "text" && filters.search && responses.data
      ? responses.data.meta.total_items
      : (selectedQuestion?.responses ?? 0)
  return (
    <div className="space-y-6">
      <div className="grid items-end gap-3 sm:grid-cols-[minmax(0,20rem)_11rem] lg:grid-cols-[minmax(0,20rem)_11rem_11rem_1fr] [&>div>label]:sr-only">
        {selectedQuestion?.kind === "text" && (
          <SearchField
            id="response-search"
            label="Search responses"
            value={filters.search}
            onChange={(search) => change({ search })}
          />
        )}
        <Choice
          label="Role"
          value={filters.role_code || "all"}
          onChange={(value) =>
            change({ role_code: value === "all" ? "" : value })
          }
          options={roleOptions}
        />
        {selectedQuestion?.kind === "text" && (
          <Choice
            label="Sort responses"
            value={sortOrder}
            onChange={(value) => {
              setPage(1)
              setSortOrder(value as typeof sortOrder)
            }}
            options={[
              { value: "desc", label: "Latest first" },
              { value: "asc", label: "Oldest first" },
            ]}
          />
        )}
        {permissions.can("feedback.export") && (
          <div className="justify-self-end">
            <ExportMenu view="question" filters={filters} />
          </div>
        )}
      </div>
      <Card>
        <CardContent className="flex min-w-0 flex-col gap-4 px-5 sm:px-6 md:flex-row md:items-end">
          <div className="min-w-0 flex-1">
            <Choice
              label="Question"
              value={effectiveSelected}
              onChange={selectQuestion}
              options={questions.map((item, index) => ({
                value: item.question_key,
                label: `${index + 1}. ${item.prompt}`,
              }))}
            />
          </div>
          <div className="flex items-center justify-between gap-4 md:justify-end">
            <span
              className="text-sm whitespace-nowrap text-muted-foreground"
              aria-live="polite"
            >
              {questions.indexOf(selectedQuestion!) + 1} of {questions.length}
            </span>
            <div className="flex gap-1">
              <Button
                variant="ghost"
                size="icon"
                aria-label="Previous question"
                disabled={questions.indexOf(selectedQuestion!) <= 0}
                onClick={() => {
                  selectQuestion(
                    questions[questions.indexOf(selectedQuestion!) - 1]
                      .question_key
                  )
                }}
              >
                <ChevronLeft />
              </Button>
              <Button
                variant="ghost"
                size="icon"
                aria-label="Next question"
                disabled={
                  questions.indexOf(selectedQuestion!) >= questions.length - 1
                }
                onClick={() => {
                  selectQuestion(
                    questions[questions.indexOf(selectedQuestion!) + 1]
                      .question_key
                  )
                }}
              >
                <ChevronRight />
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardContent className="space-y-5 px-5 sm:px-6">
          <header>
            <h2 className="text-base leading-6 font-semibold [overflow-wrap:anywhere]">
              {selectedQuestion?.prompt}
            </h2>
            <p className="mt-2 text-sm text-muted-foreground">
              {responseCount} {responseCount === 1 ? "response" : "responses"}
            </p>
          </header>
          {selectedQuestion?.kind === "choice" ? (
            <ChoiceResults question={selectedQuestion} />
          ) : selectedQuestion?.kind === "rating" ? (
            <div>
              <div className="flex items-end justify-between gap-4">
                <div>
                  <p className="text-sm text-muted-foreground">
                    Average rating
                  </p>
                  <p className="mt-1 text-3xl font-semibold tabular-nums">
                    {selectedQuestion.average ?? "—"}
                    <span className="ml-1 text-base font-normal text-muted-foreground">
                      / 5
                    </span>
                  </p>
                </div>
              </div>
              <div className="mt-6 space-y-3">
                {[5, 4, 3, 2, 1].map((rating) => {
                  const count =
                    selectedQuestion.distribution[String(rating)] ?? 0
                  const percentage = selectedQuestion.responses
                    ? Math.round((count * 100) / selectedQuestion.responses)
                    : 0
                  return (
                    <div
                      key={rating}
                      className="grid grid-cols-[3.5rem_minmax(0,1fr)_5.5rem] items-center gap-3 text-sm"
                    >
                      <span>{rating} / 5</span>
                      <div className="h-2.5 overflow-hidden rounded-full bg-muted">
                        <div
                          className="h-full rounded-full bg-primary-button"
                          style={{ width: `${percentage}%` }}
                        />
                      </div>
                      <span className="text-right text-muted-foreground tabular-nums">
                        {count} ({percentage}%)
                      </span>
                    </div>
                  )
                })}
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>
      {selectedQuestion?.kind === "text" &&
        (responses.isPending ? (
          <div className="space-y-3">
            <Skeleton className="h-24" />
            <Skeleton className="h-24" />
          </div>
        ) : responses.isError ? (
          <Card>
            <CardContent className="space-y-3 px-5 sm:px-6">
              <p role="alert" className="text-sm text-destructive">
                {responses.error.message}
              </p>
              <Button
                variant="outline"
                size="sm"
                onClick={() => void responses.refetch()}
              >
                Retry
              </Button>
            </CardContent>
          </Card>
        ) : responses.data.data.length ? (
          <>
            <div className="space-y-4">
              {responses.data.data.map((response) => (
                <Card
                  key={`${response.submission_id}-${response.question_key}`}
                >
                  <CardContent className="px-5 sm:px-6">
                    <article>
                      <p className="text-[15px] leading-7 [overflow-wrap:anywhere] whitespace-pre-wrap text-foreground">
                        {response.response}
                      </p>
                      <p className="mt-3 text-xs text-muted-foreground">
                        {response.user_name} · {response.role_label} ·{" "}
                        {formatDate(response.submitted_at)}
                      </p>
                    </article>
                  </CardContent>
                </Card>
              ))}
            </div>
            <Card className="py-0 [&>div]:border-t-0">
              <DataTablePagination
                page={responses.data.meta.page}
                pageSize={responses.data.meta.page_size}
                totalItems={responses.data.meta.total_items}
                onPageChange={setPage}
              />
            </Card>
          </>
        ) : (
          <p className="py-8 text-center text-sm text-muted-foreground">
            No responses match the active filters.
          </p>
        ))}
    </div>
  )
}

function IndividualTab({
  filters,
  setFilters,
}: {
  filters: FeedbackFilters
  setFilters: React.Dispatch<React.SetStateAction<FeedbackFilters>>
}) {
  const permissions = usePermissions()
  const cache = useQueryClient()
  const list = useFeedbackSubmissions(filters)
  const [selected, setSelected] = useState<string | null>(null)
  const [confirming, setConfirming] = useState(false)
  const effectiveSelected = list.data?.data.some((item) => item.id === selected)
    ? selected
    : (list.data?.data[0]?.id ?? null)
  const detail = useFeedbackSubmission(effectiveSelected)
  const remove = useMutation({
    mutationFn: () => deleteFeedbackSubmission(effectiveSelected!),
    onSuccess: async () => {
      toast.success("Feedback response deleted.")
      setConfirming(false)
      setSelected(null)
      await cache.invalidateQueries({ queryKey: feedbackKeys })
    },
    onError: (error) => toast.error(error.message),
  })
  const index =
    list.data?.data.findIndex((item) => item.id === effectiveSelected) ?? -1
  const responseNumber = list.data
    ? (list.data.meta.page - 1) * list.data.meta.page_size + index + 1
    : 0
  const update = <K extends keyof FeedbackFilters>(
    key: K,
    value: FeedbackFilters[K]
  ) =>
    setFilters((current) => ({
      ...current,
      [key]: value,
      page: key === "page" ? Number(value) : 1,
    }))
  return (
    <div className="space-y-6">
      <div className="grid items-end gap-3 sm:grid-cols-[minmax(0,20rem)_11rem] lg:grid-cols-[minmax(0,20rem)_11rem_11rem_1fr] [&>div>label]:sr-only">
        <SearchField
          id="individual-search"
          label="Search respondents"
          value={filters.search}
          onChange={(value) => update("search", value)}
        />
        <Choice
          label="Role"
          value={filters.role_code || "all"}
          onChange={(value) =>
            update("role_code", value === "all" ? "" : value)
          }
          options={roleOptions}
        />
        <Choice
          label="Sort"
          value={filters.sort_order}
          onChange={(value) => update("sort_order", value as "asc" | "desc")}
          options={[
            { value: "desc", label: "Latest first" },
            { value: "asc", label: "Oldest first" },
          ]}
        />
        {permissions.can("feedback.export") && (
          <div className="justify-self-end">
            <ExportMenu view="individual" filters={filters} />
          </div>
        )}
      </div>
      {list.isPending ? (
        <Skeleton className="h-96" />
      ) : list.isError ? (
        <EmptyState
          icon={MessageSquareText}
          title="Submissions could not be loaded"
          description={list.error.message}
        />
      ) : !list.data.data.length ? (
        <EmptyState
          icon={MessageSquareText}
          title="No matching submissions"
          description="Try a different search or role filter."
        />
      ) : (
        <section className="min-w-0 space-y-4">
          <Card>
            <CardContent className="space-y-6 px-5 sm:px-6">
              <div>
                <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
                  <Choice
                    label={`Response ${responseNumber} of ${list.data.meta.total_items}`}
                    value={effectiveSelected ?? ""}
                    onChange={setSelected}
                    options={list.data.data.map((item) => ({
                      value: item.id,
                      label: `${item.user_name} · ${formatDate(item.submitted_at)}`,
                    }))}
                  />
                  <div className="flex flex-wrap gap-2">
                    <Button
                      variant="outline"
                      size="icon"
                      aria-label="Previous submission"
                      disabled={index <= 0}
                      onClick={() => setSelected(list.data.data[index - 1].id)}
                    >
                      <ChevronLeft />
                    </Button>
                    <Button
                      variant="outline"
                      size="icon"
                      aria-label="Next submission"
                      disabled={index < 0 || index >= list.data.data.length - 1}
                      onClick={() => setSelected(list.data.data[index + 1].id)}
                    >
                      <ChevronRight />
                    </Button>
                    {permissions.can("feedback.delete") && (
                      <Button
                        variant="outline"
                        size="sm"
                        className="text-destructive hover:bg-destructive/10 hover:text-destructive"
                        disabled={!effectiveSelected}
                        onClick={() => setConfirming(true)}
                      >
                        <Trash2 /> Delete response
                      </Button>
                    )}
                  </div>
                </div>
              </div>
              {detail.isPending ? (
                <div className="space-y-4">
                  <Skeleton className="h-16" />
                  <Skeleton className="h-24" />
                </div>
              ) : detail.isError ? (
                <p role="alert" className="text-sm text-destructive">
                  {detail.error.message}
                </p>
              ) : detail.data ? (
                <div className="flex min-w-0 flex-col gap-1 border-t pt-5 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <h2 className="font-semibold">{detail.data.user_name}</h2>
                    <p className="mt-1 text-sm text-muted-foreground">
                      {detail.data.user_email} · {detail.data.role_label}
                    </p>
                  </div>
                  <p className="text-sm text-muted-foreground sm:text-right">
                    Submitted {formatDate(detail.data.submitted_at)}
                  </p>
                </div>
              ) : null}
            </CardContent>
          </Card>
          {detail.data && !detail.isError && (
            <div className="space-y-4">
              {detail.data.answers.map((answer, answerIndex) => (
                <Card key={answer.question_id}>
                  <CardContent className="px-5 sm:px-6">
                    <article>
                      <p className="text-xs text-muted-foreground">
                        Question {answerIndex + 1}
                      </p>
                      <h3 className="mt-2 leading-6 font-medium [overflow-wrap:anywhere]">
                        {answer.question_prompt}
                      </h3>
                      {answer.rating_value !== null &&
                      answer.question_type === "LINEAR_SCALE" ? (
                        <p className="mt-3 text-sm">
                          {answer.rating_value} / {answer.scale_max}
                        </p>
                      ) : answer.rating_value !== null ? (
                        <div className="mt-3 flex items-center gap-2">
                          <div
                            className="flex gap-1"
                            aria-label={`${answer.rating_value} out of 5`}
                          >
                            {[1, 2, 3, 4, 5].map((value) => (
                              <Star
                                key={value}
                                aria-hidden="true"
                                className={`size-5 ${value <= answer.rating_value! ? "fill-primary-button text-primary-button" : "text-muted-foreground/40"}`}
                              />
                            ))}
                          </div>
                          <span className="text-sm text-muted-foreground">
                            {answer.rating_value} out of 5
                          </span>
                        </div>
                      ) : answer.selected_options?.length ? (
                        <ul className="mt-3 space-y-1 text-sm leading-6">
                          {answer.selected_options.map((option) => (
                            <li
                              key={option}
                              className="[overflow-wrap:anywhere]"
                            >
                              {option}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="mt-3 text-[15px] leading-7 [overflow-wrap:anywhere] whitespace-pre-wrap text-foreground">
                          {answer.text_value || "Not answered"}
                        </p>
                      )}
                    </article>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
          <Card className="py-0 [&>div]:border-t-0">
            <DataTablePagination
              page={list.data.meta.page}
              pageSize={list.data.meta.page_size}
              totalItems={list.data.meta.total_items}
              onPageChange={(page) => update("page", page)}
            />
          </Card>
        </section>
      )}
      <AlertDialog open={confirming} onOpenChange={setConfirming}>
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Delete this feedback response?</AlertDialogTitle>
            <AlertDialogDescription>
              This permanently removes the submission and its answers.
              Analytics, response counts, and exports will update immediately.
            </AlertDialogDescription>
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={remove.isPending}
                onClick={() => setConfirming(false)}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={remove.isPending}
                onClick={() => remove.mutate()}
              >
                {remove.isPending ? "Deleting..." : "Delete response"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </div>
  )
}

export function AdminFeedbackPage() {
  const permissions = usePermissions()
  const [tab, setTab] = useState<FeedbackView | "manage">("summary")
  const [openedQuestions, setOpenedQuestions] = useState(false)
  const [filters, setFilters] = useState(initialFilters)
  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <PageTitle icon={MessageSquareText}>Feedback responses</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {permissions.can("feedback.settings.manage")
              ? "Analyze responses and manage feedback questions."
              : "Analyze responses by summary, question, or individual submission."}
          </p>
        </div>
      </div>
      <Tabs
        value={tab}
        onValueChange={(value) => {
          setTab(value as FeedbackView | "manage")
          if (value === "manage") setOpenedQuestions(true)
          setFilters(initialFilters)
        }}
        className="mt-7"
      >
        <div className="max-w-full overflow-x-auto overflow-y-hidden">
          <TabsList>
            <TabsTrigger value="summary">Summary</TabsTrigger>
            <TabsTrigger value="question">Question</TabsTrigger>
            <TabsTrigger value="individual">Individual</TabsTrigger>
            {permissions.can("feedback.settings.manage") && (
              <TabsTrigger value="manage">Manage questions</TabsTrigger>
            )}
          </TabsList>
        </div>
        <TabsContent value="summary" className="mt-6">
          <SummaryTab filters={filters} setFilters={setFilters} />
        </TabsContent>
        <TabsContent value="question" className="mt-6">
          <QuestionTab filters={filters} setFilters={setFilters} />
        </TabsContent>
        <TabsContent value="individual" className="mt-6">
          <IndividualTab filters={filters} setFilters={setFilters} />
        </TabsContent>
        {permissions.can("feedback.settings.manage") && (
          <TabsContent value="manage" className="mt-6" keepMounted>
            {openedQuestions && <FeedbackSettingsPage embedded />}
          </TabsContent>
        )}
      </Tabs>
    </main>
  )
}
