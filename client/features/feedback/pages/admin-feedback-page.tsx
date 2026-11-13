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
  FeedbackView,
  QualitativeFeedbackFilters,
} from "../types"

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
  { value: "VOLUNTEER", label: "Volunteer" },
  { value: "CLUSTER_COORDINATOR", label: "Cluster Coordinator" },
  { value: "DZONGKHAG_COORDINATOR", label: "Dzongkhag Coordinator" },
]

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
      <Label htmlFor={id}>{label}</Label>
      <div className="relative">
        <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          id={id}
          className="pl-9"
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
        render={<Button variant="outline" disabled={Boolean(format)} />}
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
          <div
            key={label}
            className="border-b pb-3 first:pl-0 last:border-r-0 sm:border-r sm:border-b-0 sm:px-4"
          >
            <p className="text-sm text-muted-foreground">{label}</p>
            <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
          </div>
        ))}
      </div>
      <div className="grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-[minmax(18rem,24rem)_14rem_auto]">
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
          <ExportMenu view="summary" filters={filters} />
        )}
      </div>
      {query.data.ratings.length ? (
        <div className="grid gap-5 xl:grid-cols-2">
          {query.data.ratings.map((question) => {
            const type = charts[question.question_key] ?? "bar"
            const rows = [1, 2, 3, 4, 5].map((rating, index) => ({
              rating: `${rating} star${rating === 1 ? "" : "s"}`,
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
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="font-medium">{question.prompt}</h3>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {question.responses} valid responses
                    </p>
                  </div>
                  <div className="flex rounded-md border p-0.5">
                    <Button
                      size="sm"
                      variant={type === "bar" ? "secondary" : "ghost"}
                      onClick={() =>
                        setCharts((current) => ({
                          ...current,
                          [question.question_key]: "bar",
                        }))
                      }
                    >
                      Bar
                    </Button>
                    <Button
                      size="sm"
                      variant={type === "pie" ? "secondary" : "ghost"}
                      onClick={() =>
                        setCharts((current) => ({
                          ...current,
                          [question.question_key]: "pie",
                        }))
                      }
                    >
                      Pie
                    </Button>
                  </div>
                </div>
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
              </section>
            )
          })}
        </div>
      ) : (
        <EmptyState
          icon={MessageSquareText}
          title="No quantitative questions"
          description="No rating questions match the active filters."
        />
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
        description="Add a question in Feedback settings."
      />
    )
  const change = (update: Partial<FeedbackFilters>) => {
    setPage(1)
    setFilters((current) => ({ ...current, ...update }))
  }
  return (
    <div className="space-y-6">
      <div className="grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-[20rem_14rem_14rem_auto]">
        <SearchField
          id="response-search"
          label="Search questions or responses"
          value={filters.search}
          onChange={(search) => change({ search })}
        />
        <Choice
          label="Role"
          value={filters.role_code || "all"}
          onChange={(value) =>
            change({ role_code: value === "all" ? "" : value })
          }
          options={roleOptions}
        />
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
        {permissions.can("feedback.export") && (
          <ExportMenu view="question" filters={filters} />
        )}
      </div>
      <section className="min-w-0 rounded-lg border bg-card">
        <div className="grid gap-4 border-b p-5 sm:p-6 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end">
          <Choice
            label="Question"
            value={effectiveSelected}
            onChange={(value) => {
              setSelected(value)
              setPage(1)
            }}
            options={questions.map((item, index) => ({
              value: item.question_key,
              label: `${index + 1}. ${item.prompt}`,
            }))}
          />
          <div className="text-sm text-muted-foreground lg:text-right">
            <p>
              Question {questions.indexOf(selectedQuestion!) + 1} of{" "}
              {questions.length}
            </p>
            <p className="mt-1">
              {selectedQuestion?.responses ?? 0}{" "}
              {selectedQuestion?.responses === 1 ? "response" : "responses"}
            </p>
          </div>
        </div>
        <div className="px-5 sm:px-6">
          <header className="border-b py-6">
            <h2 className="text-lg leading-7 font-semibold">
              {selectedQuestion?.prompt}
            </h2>
          </header>
          {selectedQuestion?.kind === "rating" ? (
            <div className="py-6">
              <div className="flex items-end justify-between gap-4 border-b pb-5">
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
                <Star className="size-8 fill-primary-button text-primary-button" />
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
                      className="grid grid-cols-[3.5rem_minmax(0,1fr)_3rem] items-center gap-3 text-sm"
                    >
                      <span>{rating} stars</span>
                      <div className="h-2.5 overflow-hidden rounded-full bg-muted">
                        <div
                          className="h-full rounded-full bg-primary-button"
                          style={{ width: `${percentage}%` }}
                        />
                      </div>
                      <span className="text-right text-muted-foreground tabular-nums">
                        {count}
                      </span>
                    </div>
                  )
                })}
              </div>
            </div>
          ) : responses.isPending ? (
            <div className="space-y-3 pt-5">
              <Skeleton className="h-24" />
              <Skeleton className="h-24" />
            </div>
          ) : responses.isError ? (
            <p role="alert" className="pt-5 text-sm text-destructive">
              {responses.error.message}
            </p>
          ) : responses.data.data.length ? (
            <>
              <div className="divide-y">
                {responses.data.data.map((response) => (
                  <article
                    key={`${response.submission_id}-${response.question_key}`}
                    className="py-6"
                  >
                    <p className="text-[15px] leading-7 whitespace-pre-wrap text-foreground">
                      {response.response}
                    </p>
                    <p className="mt-3 text-xs text-muted-foreground">
                      {response.user_name} · {response.role_label} ·{" "}
                      {formatDate(response.submitted_at)}
                    </p>
                  </article>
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
            <p className="py-12 text-center text-sm text-muted-foreground">
              No responses match the active filters.
            </p>
          )}
        </div>
      </section>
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
      <div className="grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-[20rem_14rem_14rem_auto]">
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
          <ExportMenu view="individual" filters={filters} />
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
        <section className="rounded-lg border bg-card">
          <div className="border-b p-5 sm:p-6">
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
            <div className="space-y-4 pt-5">
              <Skeleton className="h-16" />
              <Skeleton className="h-24" />
            </div>
          ) : detail.isError ? (
            <p role="alert" className="pt-5 text-sm text-destructive">
              {detail.error.message}
            </p>
          ) : detail.data ? (
            <div className="px-5 pt-6 sm:px-6">
              <div className="flex flex-col gap-1 sm:flex-row sm:items-start sm:justify-between">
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
              <div className="mt-6 divide-y border-t">
                {detail.data.answers.map((answer, answerIndex) => (
                  <article key={answer.question_id} className="py-6">
                    <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
                      Question {answerIndex + 1}
                    </p>
                    <h3 className="mt-2 leading-6 font-medium">
                      {answer.question_prompt}
                    </h3>
                    {answer.rating_value !== null ? (
                      <div className="mt-3 flex items-center gap-2">
                        <div className="flex gap-0.5">
                          {[1, 2, 3, 4, 5].map((value) => (
                            <Star
                              key={value}
                              className={`size-5 ${
                                value <= answer.rating_value!
                                  ? "fill-primary-button text-primary-button"
                                  : "text-muted-foreground/30"
                              }`}
                              aria-hidden="true"
                            />
                          ))}
                        </div>
                        <span className="text-sm font-medium">
                          {answer.rating_value} out of 5
                        </span>
                      </div>
                    ) : (
                      <p className="mt-3 text-[15px] leading-7 whitespace-pre-wrap text-foreground">
                        {answer.text_value || "Not answered"}
                      </p>
                    )}
                  </article>
                ))}
              </div>
            </div>
          ) : null}
          <DataTablePagination
            page={list.data.meta.page}
            pageSize={list.data.meta.page_size}
            totalItems={list.data.meta.total_items}
            onPageChange={(page) => update("page", page)}
          />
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
  const [tab, setTab] = useState<FeedbackView>("summary")
  const [filters, setFilters] = useState(initialFilters)
  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <PageTitle icon={MessageSquareText}>Feedback responses</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            Analyze responses by summary, question, or individual submission.
          </p>
        </div>
      </div>
      <Tabs
        value={tab}
        onValueChange={(value) => {
          setTab(value as FeedbackView)
          setFilters(initialFilters)
        }}
        className="mt-7"
      >
        <TabsList>
          <TabsTrigger value="summary">Summary</TabsTrigger>
          <TabsTrigger value="question">Question</TabsTrigger>
          <TabsTrigger value="individual">Individual</TabsTrigger>
        </TabsList>
        <TabsContent value="summary" className="mt-6">
          <SummaryTab filters={filters} setFilters={setFilters} />
        </TabsContent>
        <TabsContent value="question" className="mt-6">
          <QuestionTab filters={filters} setFilters={setFilters} />
        </TabsContent>
        <TabsContent value="individual" className="mt-6">
          <IndividualTab filters={filters} setFilters={setFilters} />
        </TabsContent>
      </Tabs>
    </main>
  )
}
