"use client"

import { useRef, useState } from "react"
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
  EllipsisVertical,
  Search,
  Trash2,
} from "lucide-react"
import { toast } from "sonner"
import type { EventDetailsTabsContext } from "./event-details-tabs-context"
import { EmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { FeedbackExportMenu } from "@/features/feedback/components/feedback-export-menu"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Checkbox } from "@/components/ui/checkbox"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Input } from "@/components/ui/input"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { MessageSquareText } from "lucide-react"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPortal,
  AlertDialogPopup,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import {
  deleteAllEventFeedback,
  deleteEventFeedbackResponse,
  downloadEventFeedback,
  eventKeys,
} from "@/features/events/api/events-api"
import type {
  EventFeedbackAnswerFilters,
  EventFeedbackQuestion,
  EventFeedbackQuestionSummary,
} from "@/features/events/api/events-api"
import { EventFeedbackQuestions } from "./event-feedback-questions"
import { EventFeedbackWrittenAnswers } from "./event-feedback-written-answers"

function FeedbackQuestionSummaryCard({
  question,
  summary,
  totalResponses,
  index,
  onViewWrittenAnswers,
}: {
  question: EventFeedbackQuestion
  summary: EventFeedbackQuestionSummary
  totalResponses: number
  index: number
  onViewWrittenAnswers: () => void
}) {
  const [chart, setChart] = useState("bar")
  const [writtenPage, setWrittenPage] = useState(1)
  const writtenPageSize = 5
  const title = index + 1 + ". " + question.prompt
  if (question.response_type === "RATING") {
    const distribution = Array.from(
      { length: question.rating_max },
      (_, optionIndex) => summary.option_counts[String(optionIndex + 1)] ?? 0
    )
    const rows = distribution.map((count, optionIndex) => ({
      rating: String(optionIndex + 1),
      responses: count,
      fill: `var(--chart-${(optionIndex % 5) + 1})`,
    }))
    const chartConfig = {
      responses: { label: "Responses", color: "var(--chart-1)" },
    } satisfies ChartConfig
    const average =
      summary.answered_count > 0
        ? distribution.reduce(
            (total, count, optionIndex) => total + count * (optionIndex + 1),
            0
          ) / summary.answered_count
        : null
    return (
      <section className="min-w-0 rounded-lg border bg-card p-5">
        <Tabs value={chart} onValueChange={setChart}>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <h3 className="min-w-0 font-medium [overflow-wrap:anywhere]">
              {title}
            </h3>
            {summary.answered_count > 0 && (
              <TabsList aria-label={`Chart type for ${question.prompt}`}>
                <TabsTrigger value="bar">Bar</TabsTrigger>
                <TabsTrigger value="pie">Pie</TabsTrigger>
              </TabsList>
            )}
          </div>
          <div className="mt-2 flex items-baseline gap-1">
            <span className="text-2xl font-semibold tabular-nums">
              {average?.toFixed(1) ?? "—"}
            </span>
            <span className="text-sm text-muted-foreground">
              / {question.rating_max}
            </span>
            <span className="ml-auto text-xs text-muted-foreground">
              {summary.answered_count} responses
            </span>
          </div>
          {summary.answered_count > 0 ? (
            <TabsContent value={chart}>
              <ChartContainer
                config={chartConfig}
                className="mt-3 h-40 w-full"
                role="img"
                aria-label={`Rating distribution: ${rows.map((row) => `${row.rating}, ${row.responses} responses`).join("; ")}`}
              >
                {chart === "pie" ? (
                  <PieChart accessibilityLayer>
                    <ChartTooltip
                      content={<ChartTooltipContent nameKey="rating" />}
                    />
                    <Pie
                      data={rows.filter((row) => row.responses > 0)}
                      dataKey="responses"
                      nameKey="rating"
                      innerRadius={32}
                      outerRadius={58}
                    />
                  </PieChart>
                ) : (
                  <BarChart data={rows} accessibilityLayer>
                    <CartesianGrid vertical={false} />
                    <XAxis dataKey="rating" tickLine={false} axisLine={false} />
                    <YAxis
                      allowDecimals={false}
                      tickLine={false}
                      axisLine={false}
                      width={24}
                    />
                    <ChartTooltip content={<ChartTooltipContent />} />
                    <Bar
                      dataKey="responses"
                      fill="var(--color-responses)"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                )}
              </ChartContainer>
              <p className="sr-only">
                {rows
                  .map(
                    (row) =>
                      `${row.rating} out of ${question.rating_max}: ${row.responses} responses`
                  )
                  .join("; ")}
              </p>
            </TabsContent>
          ) : (
            <p className="mt-4 text-sm text-muted-foreground">
              No answers yet.
            </p>
          )}
        </Tabs>
      </section>
    )
  }
  if (
    question.response_type === "YES_NO" ||
    question.response_type === "SINGLE_CHOICE" ||
    question.response_type === "MULTIPLE_CHOICE"
  ) {
    const options =
      question.response_type === "YES_NO" ? ["Yes", "No"] : question.options
    const rows = options.map((option, optionIndex) => ({
      option,
      responses: summary.option_counts[option] ?? 0,
      fill: `var(--chart-${(optionIndex % 5) + 1})`,
    }))
    const showDonut =
      question.response_type === "YES_NO" ||
      (question.response_type === "SINGLE_CHOICE" && options.length <= 4)
    const chartConfig = {
      responses: { label: "Responses", color: "var(--chart-1)" },
    } satisfies ChartConfig
    return (
      <section className="min-w-0 space-y-3 rounded-lg border bg-card p-5">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <h3 className="font-medium [overflow-wrap:anywhere]">{title}</h3>
            <p className="mt-1 text-xs text-muted-foreground">
              {summary.answered_count} of {totalResponses} responses answered
              {question.response_type === "MULTIPLE_CHOICE"
                ? " · counts are selections"
                : ""}
            </p>
          </div>
        </div>
        {summary.answered_count > 0 ? (
          <ChartContainer
            config={chartConfig}
            className={showDonut ? "h-36 w-full" : "h-48 w-full"}
            role="img"
            aria-label={`${question.prompt}: ${rows.map((row) => `${row.option}, ${row.responses} selections`).join("; ")}`}
          >
            {showDonut ? (
              <PieChart accessibilityLayer>
                <ChartTooltip
                  content={<ChartTooltipContent nameKey="option" />}
                />
                <Pie
                  data={rows.filter((row) => row.responses > 0)}
                  dataKey="responses"
                  nameKey="option"
                  innerRadius={38}
                  outerRadius={62}
                  paddingAngle={2}
                >
                  {rows
                    .filter((row) => row.responses > 0)
                    .map((row) => (
                      <Cell key={row.option} fill={row.fill} />
                    ))}
                </Pie>
              </PieChart>
            ) : (
              <BarChart
                data={rows}
                layout="vertical"
                accessibilityLayer
                margin={{ right: 12 }}
              >
                <CartesianGrid horizontal={false} />
                <XAxis
                  type="number"
                  allowDecimals={false}
                  tickLine={false}
                  axisLine={false}
                />
                <YAxis
                  type="category"
                  dataKey="option"
                  width={115}
                  tickLine={false}
                  axisLine={false}
                  tickFormatter={(value: string) =>
                    value.length > 16 ? `${value.slice(0, 15)}…` : value
                  }
                />
                <ChartTooltip
                  content={<ChartTooltipContent nameKey="option" />}
                />
                <Bar
                  dataKey="responses"
                  fill="var(--color-responses)"
                  radius={[0, 4, 4, 0]}
                />
              </BarChart>
            )}
          </ChartContainer>
        ) : (
          <p className="text-sm text-muted-foreground">No answers yet.</p>
        )}
        <ul className="space-y-1.5" aria-label="Answer counts">
          {rows.map((row) => (
            <li
              key={row.option}
              className="flex min-w-0 items-start gap-2 text-xs"
            >
              {showDonut && (
                <span
                  className="mt-1 size-2 shrink-0 rounded-full"
                  style={{ backgroundColor: row.fill }}
                  aria-hidden="true"
                />
              )}
              <span className="min-w-0 flex-1 break-words">{row.option}</span>
              <span className="shrink-0 text-muted-foreground tabular-nums">
                {row.responses}
              </span>
            </li>
          ))}
        </ul>
      </section>
    )
  }
  const textAnswers = summary.text_answers
  const page = Math.min(
    writtenPage,
    Math.max(1, Math.ceil(textAnswers.length / writtenPageSize))
  )
  const start = (page - 1) * writtenPageSize
  return (
    <section className="min-w-0 space-y-3 rounded-lg border bg-card p-5">
      <div className="min-w-0">
        <h3 className="font-medium [overflow-wrap:anywhere]">{title}</h3>
        <p className="mt-1 text-xs text-muted-foreground">
          {summary.answered_count} responses
        </p>
      </div>
      {summary.text_answers.length > 0 ? (
        <div
          className="space-y-2"
          aria-label={"Written answers to " + question.prompt}
        >
          {textAnswers
            .slice(start, start + writtenPageSize)
            .map((answer, index) => (
              <div
                key={start + index}
                className="rounded-md bg-muted/30 px-4 py-3"
              >
                <p className="text-sm break-words whitespace-pre-wrap">
                  {answer}
                </p>
              </div>
            ))}
        </div>
      ) : (
        <p className="rounded-md bg-background px-3 py-2 text-sm text-muted-foreground">
          No written responses yet.
        </p>
      )}
      {textAnswers.length > writtenPageSize && (
        <DataTablePagination
          page={page}
          pageSize={writtenPageSize}
          totalItems={textAnswers.length}
          onPageChange={setWrittenPage}
        />
      )}
      {summary.answered_count > summary.text_answers.length && (
        <p className="text-xs text-muted-foreground">
          Showing the {textAnswers.length} most recent answers.
        </p>
      )}
      {summary.answered_count > 0 && (
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={onViewWrittenAnswers}
        >
          View all written answers
        </Button>
      )}
    </section>
  )
}

export function EventFeedbackTab({
  context,
}: {
  context: Pick<
    EventDetailsTabsContext,
    | "event"
    | "access"
    | "formatDate"
    | "feedbackAvailable"
    | "feedbackQuery"
    | "feedbackPage"
    | "setFeedbackPage"
    | "feedbackSummaryQuery"
    | "feedbackFilters"
    | "setFeedbackFilters"
  >
}) {
  const {
    formatDate,
    feedbackAvailable,
    feedbackQuery,
    setFeedbackPage,
    feedbackSummaryQuery,
    feedbackFilters,
    setFeedbackFilters,
  } = context
  const queryClient = useQueryClient()
  const actorId = useCurrentUser().data?.id
  const [view, setView] = useState("summary")
  const questionTabRef = useRef<HTMLButtonElement>(null)
  const [questionSearch, setQuestionSearch] = useState("")
  const [answerSearch, setAnswerSearch] = useState("")
  const answerTerm = useDebouncedValue(answerSearch.trim())
  const [answerSort, setAnswerSort] =
    useState<EventFeedbackAnswerFilters["sortBy"]>("newest")
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false)
  const [feedbackToDelete, setFeedbackToDelete] = useState<{
    id: string
    volunteerName: string
  } | null>(null)
  function goToResponsePosition(input: HTMLInputElement) {
    const total = feedbackQuery.data?.meta.total_items ?? 0
    const position = Number(input.value)
    if (Number.isInteger(position) && position >= 1 && position <= total) {
      setFeedbackPage(position)
      return
    }
    input.value = String(context.feedbackPage)
  }
  const [selectedSummaryQuestionId, setSelectedSummaryQuestionId] = useState<
    string | null
  >(null)
  const canConfigure =
    context.access.can("events.update") &&
    ((Boolean(actorId) && context.event.created_by_user_id === actorId) ||
      context.access.can("events.manage_all")) &&
    ["OPEN", "FULL", "COMPLETED"].includes(context.event.status)
  const hasFeedbackResponses =
    context.event.feedback_questions_locked === true ||
    (feedbackSummaryQuery.data?.data.total_responses ?? 0) > 0
  const deleteResponsesMutation = useMutation({
    mutationFn: () => deleteAllEventFeedback(context.event.id),
    onSuccess: async (result) => {
      setDeleteDialogOpen(false)
      setFeedbackPage(1)
      toast.success(
        `${result.data} feedback response${result.data === 1 ? "" : "s"} deleted.`
      )
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error: Error) => toast.error(error.message),
  })
  const deleteResponseMutation = useMutation({
    mutationFn: (feedbackId: string) =>
      deleteEventFeedbackResponse(context.event.id, feedbackId),
    onSuccess: async () => {
      const currentPage = feedbackQuery.data?.meta.page ?? 1
      const total = feedbackQuery.data?.meta.total_items ?? 0
      setFeedbackToDelete(null)
      if (currentPage > 1 && currentPage >= total) {
        setFeedbackPage(currentPage - 1)
      }
      toast.success("Feedback response deleted.")
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
    },
    onError: (error: Error) => toast.error(error.message),
  })
  const hasActiveFeedbackFilters =
    feedbackFilters.search.trim().length > 0 ||
    feedbackFilters.rating !== "ALL" ||
    feedbackFilters.hasComment ||
    feedbackFilters.sortBy !== "newest"
  const feedbackQuestions = context.event.feedback_questions ?? []
  const selectedSummaryQuestion =
    feedbackQuestions.find(
      (question) => question.id === selectedSummaryQuestionId
    ) ?? feedbackQuestions[0]
  const primaryRatingQuestion = feedbackQuestions.find(
    (question) => question.response_type === "RATING"
  )
  const canEditQuestions = canConfigure && !hasFeedbackResponses
  const summary = feedbackSummaryQuery.data?.data
  const metrics = [
    { label: "Submissions", value: summary?.total_responses ?? 0 },
    { label: "Feedback questions", value: feedbackQuestions.length },
  ]

  const shownQuestions = feedbackQuestions.filter((question) =>
    question.prompt.toLowerCase().includes(questionSearch.trim().toLowerCase())
  )
  const selectedIndex = feedbackQuestions.indexOf(selectedSummaryQuestion)
  const isWrittenQuestion =
    selectedSummaryQuestion?.response_type === "SHORT_TEXT" ||
    selectedSummaryQuestion?.response_type === "LONG_TEXT"
  const writtenFilters: EventFeedbackAnswerFilters = {
    questionId: selectedSummaryQuestion?.id ?? "",
    search: isWrittenQuestion ? answerTerm : "",
    sortBy: isWrittenQuestion ? answerSort : "newest",
  }
  const exportSelection =
    view === "summary"
      ? { view: "summary" as const, search: questionSearch }
      : view === "question"
        ? { view: "question" as const, filters: writtenFilters }
        : { view: "individual" as const, filters: feedbackFilters }
  const canExport =
    view === "summary"
      ? shownQuestions.length > 0 && Boolean(summary?.total_responses)
      : view === "question"
        ? (!isWrittenQuestion || answerTerm === answerSearch.trim()) &&
          Boolean(
            selectedSummaryQuestion &&
            summary?.questions[selectedSummaryQuestion.id]?.answered_count
          )
        : Boolean(feedbackQuery.data?.meta.total_items)
  const prefix =
    context.event.title
      .replace(/[<>:"/\\|?*]+/g, "-")
      .trim()
      .slice(0, 120) || "Event"

  function selectQuestion(index: number) {
    setSelectedSummaryQuestionId(feedbackQuestions[index]?.id ?? null)
    setAnswerSearch("")
    setAnswerSort("newest")
  }

  return (
    <TabsContent
      value="feedback"
      id="event-feedback"
      className="min-w-0 scroll-mt-6"
    >
      <PageTitle icon={MessageSquareText} aria-level={2}>
        Feedback responses
      </PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        {canConfigure
          ? "Analyze responses and manage feedback questions."
          : "Analyze event feedback by question or individual response."}
      </p>
      <Tabs value={view} onValueChange={setView} className="mt-7">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="max-w-full overflow-x-auto overflow-y-hidden">
            <TabsList aria-label="Event feedback views">
              <TabsTrigger value="summary">Summary</TabsTrigger>
              <TabsTrigger value="question" ref={questionTabRef}>
                Question
              </TabsTrigger>
              <TabsTrigger value="individual">Individual</TabsTrigger>
              <TabsTrigger value="manage">Manage questions</TabsTrigger>
            </TabsList>
          </div>
          {feedbackAvailable && view !== "manage" && (
            <div className="ml-auto flex items-center gap-2">
              <FeedbackExportMenu
                disabled={!canExport}
                download={(format) =>
                  downloadEventFeedback(
                    context.event.id,
                    format,
                    exportSelection
                  )
                }
                filename={(format) =>
                  `${prefix} - Feedback ${exportSelection.view}.${format}`
                }
              />
              {canConfigure && (
                <DropdownMenu>
                  <DropdownMenuTrigger
                    render={
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        aria-label="Response actions"
                      />
                    }
                  >
                    <EllipsisVertical aria-hidden="true" />
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuItem
                      variant="destructive"
                      disabled={
                        !feedbackSummaryQuery.data?.data.total_responses
                      }
                      onClick={() => setDeleteDialogOpen(true)}
                    >
                      <Trash2 aria-hidden="true" />
                      Delete all responses
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              )}
            </div>
          )}
        </div>
        <TabsContent value="manage" className="mt-6" keepMounted>
          <EventFeedbackQuestions
            key={context.event.id}
            eventId={context.event.id}
            questions={feedbackQuestions}
            canEdit={canEditQuestions}
            locked={hasFeedbackResponses}
          />
        </TabsContent>
        {feedbackAvailable ? (
          <>
            <TabsContent value="summary" className="mt-6 min-w-0 space-y-6">
              <div className="space-y-3">
                {feedbackSummaryQuery.isPending ? (
                  <Skeleton className="h-36 w-full" />
                ) : feedbackSummaryQuery.isError ? (
                  <div
                    role="alert"
                    className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3"
                  >
                    <p className="text-sm text-destructive">
                      Could not load feedback summary.
                    </p>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => void feedbackSummaryQuery.refetch()}
                    >
                      Retry
                    </Button>
                  </div>
                ) : (
                  <>
                    <div className="grid gap-3 sm:grid-cols-2">
                      {metrics.map(({ label, value }) => (
                        <Card key={label}>
                          <CardContent>
                            <p className="text-sm text-muted-foreground">
                              {label}
                            </p>
                            <p className="mt-1 text-2xl font-semibold tabular-nums">
                              {value}
                            </p>
                          </CardContent>
                        </Card>
                      ))}
                    </div>
                    <div className="max-w-sm">
                      <Input
                        type="search"
                        aria-label="Search questions"
                        placeholder="Search questions"
                        maxLength={255}
                        className="bg-card"
                        value={questionSearch}
                        onChange={(event) =>
                          setQuestionSearch(event.target.value)
                        }
                      />
                    </div>
                    {summary &&
                    summary.total_responses > 0 &&
                    shownQuestions.length > 0 ? (
                      <div className="grid gap-5">
                        {shownQuestions.map((question) => {
                          const questionSummary = summary.questions[question.id]
                          return questionSummary ? (
                            <FeedbackQuestionSummaryCard
                              key={question.id}
                              question={question}
                              summary={questionSummary}
                              totalResponses={summary.total_responses}
                              index={feedbackQuestions.indexOf(question)}
                              onViewWrittenAnswers={() => {
                                selectQuestion(
                                  feedbackQuestions.indexOf(question)
                                )
                                setView("question")
                                questionTabRef.current?.focus()
                              }}
                            />
                          ) : null
                        })}
                      </div>
                    ) : (
                      <EmptyState
                        icon={MessageSquareText}
                        title={
                          summary?.total_responses
                            ? questionSearch.trim() && feedbackQuestions.length
                              ? "No matching questions"
                              : "No feedback questions"
                            : "No feedback submitted yet"
                        }
                        description={
                          summary?.total_responses
                            ? questionSearch.trim() && feedbackQuestions.length
                              ? "Try a different question search."
                              : "View additional comments in Individual."
                            : "Answer summaries will appear after participants submit feedback."
                        }
                      />
                    )}
                  </>
                )}
              </div>
            </TabsContent>
            <TabsContent value="question" className="mt-6 min-w-0 space-y-6">
              {feedbackQuestions.length ? (
                <>
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                    <Select
                      value={selectedSummaryQuestion.id}
                      onValueChange={(value) =>
                        selectQuestion(
                          feedbackQuestions.findIndex(
                            (question) => question.id === value
                          )
                        )
                      }
                    >
                      <SelectTrigger
                        aria-label="Select feedback question"
                        className="w-full min-w-0 sm:max-w-2xl"
                      >
                        <SelectValue>
                          {feedbackQuestions.indexOf(selectedSummaryQuestion) +
                            1}
                          . {selectedSummaryQuestion.prompt}
                        </SelectValue>
                      </SelectTrigger>
                      <SelectContent>
                        {feedbackQuestions.map((question, index) => (
                          <SelectItem key={question.id} value={question.id}>
                            {index + 1}. {question.prompt}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <div className="flex shrink-0 items-center gap-1">
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        aria-label="Previous question"
                        disabled={selectedIndex <= 0}
                        onClick={() => selectQuestion(selectedIndex - 1)}
                      >
                        <ChevronLeft className="size-5" />
                      </Button>
                      <span className="min-w-20 text-center text-sm tabular-nums">
                        {feedbackQuestions.indexOf(selectedSummaryQuestion) + 1}{" "}
                        of {feedbackQuestions.length}
                      </span>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        aria-label="Next question"
                        disabled={selectedIndex >= feedbackQuestions.length - 1}
                        onClick={() => selectQuestion(selectedIndex + 1)}
                      >
                        <ChevronRight className="size-5" />
                      </Button>
                    </div>
                  </div>
                  {isWrittenQuestion ? (
                    <div className="space-y-5">
                      <div className="grid max-w-xl gap-3 sm:grid-cols-[minmax(0,1fr)_11rem]">
                        <Input
                          type="search"
                          className="bg-card"
                          aria-label="Search written answers"
                          placeholder="Search written answers"
                          maxLength={255}
                          value={answerSearch}
                          onChange={(event) =>
                            setAnswerSearch(event.target.value)
                          }
                        />
                        <Select
                          value={answerSort}
                          onValueChange={(value) =>
                            setAnswerSort(
                              value === "oldest" ? "oldest" : "newest"
                            )
                          }
                        >
                          <SelectTrigger
                            aria-label="Sort written answers"
                            className="w-full bg-card"
                          >
                            <SelectValue>
                              {answerSort === "oldest"
                                ? "Oldest first"
                                : "Newest first"}
                            </SelectValue>
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="newest">Newest first</SelectItem>
                            <SelectItem value="oldest">Oldest first</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <EventFeedbackWrittenAnswers
                        key={JSON.stringify(writtenFilters)}
                        eventId={context.event.id}
                        filters={writtenFilters}
                        formatDate={formatDate}
                      />
                    </div>
                  ) : (
                    (() => {
                      const question = feedbackQuestions.find(
                        (item) => item.id === selectedSummaryQuestion.id
                      )
                      const summary =
                        question &&
                        feedbackSummaryQuery.data?.data.questions[question.id]
                      const index = question
                        ? feedbackQuestions.indexOf(question)
                        : -1
                      if (!question || !summary)
                        return (
                          <p className="text-sm text-muted-foreground">
                            Question summaries will appear after responses are
                            submitted.
                          </p>
                        )
                      const options =
                        question.response_type === "RATING"
                          ? Array.from(
                              { length: question.rating_max },
                              (_, optionIndex) => String(optionIndex + 1)
                            )
                          : question.response_type === "YES_NO"
                            ? ["Yes", "No"]
                            : question.options
                      return (
                        <section className="rounded-lg border bg-card p-5">
                          <h3 className="text-base font-medium break-words">
                            {index + 1}. {question.prompt}
                          </h3>
                          <p className="mt-1 text-sm text-muted-foreground">
                            {summary.answered_count} of{" "}
                            {feedbackSummaryQuery.data?.data.total_responses ??
                              0}{" "}
                            responses answered
                            {question.response_type === "MULTIPLE_CHOICE"
                              ? " · Volunteers could select more than one option."
                              : ""}
                          </p>
                          <ul
                            className="mt-4 divide-y"
                            aria-label="Responses by option"
                          >
                            {options.map((option) => {
                              const count = summary.option_counts[option] ?? 0
                              return (
                                <li
                                  key={option}
                                  className="py-3 first:pt-0 last:pb-0"
                                >
                                  <p className="text-sm font-medium break-words">
                                    {option}
                                  </p>
                                  <p className="mt-1 text-sm text-muted-foreground tabular-nums">
                                    {count}{" "}
                                    {count === 1 ? "response" : "responses"}
                                  </p>
                                </li>
                              )
                            })}
                          </ul>
                        </section>
                      )
                    })()
                  )}
                </>
              ) : (
                <p className="text-sm text-muted-foreground">
                  No feedback questions are configured.
                </p>
              )}
            </TabsContent>
            <TabsContent value="individual" className="mt-6 min-w-0 space-y-6">
              <div className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[minmax(12rem,20rem)_10rem_11rem_auto] lg:items-center lg:justify-start">
                  <div className="relative min-w-0">
                    <Search
                      className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <Input
                      aria-label="Search volunteers or comments"
                      maxLength={255}
                      className="bg-card pl-9"
                      placeholder="Search volunteer or comment"
                      value={feedbackFilters.search}
                      onChange={(event) => {
                        setFeedbackPage(1)
                        setFeedbackFilters((current) => ({
                          ...current,
                          search: event.target.value,
                        }))
                      }}
                    />
                  </div>
                  <Select
                    value={feedbackFilters.rating}
                    disabled={!primaryRatingQuestion}
                    onValueChange={(rating) => {
                      setFeedbackPage(1)
                      setFeedbackFilters((current) => ({
                        ...current,
                        rating: rating ?? "ALL",
                      }))
                    }}
                  >
                    <SelectTrigger
                      aria-label="Filter by rating"
                      className="w-full bg-card"
                    >
                      <SelectValue placeholder="Any rating" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="ALL">Any rating</SelectItem>
                      {Array.from(
                        {
                          length: primaryRatingQuestion?.rating_max ?? 0,
                        },
                        (_, index) =>
                          (primaryRatingQuestion?.rating_max ?? 0) - index
                      ).map((rating) => (
                        <SelectItem key={rating} value={String(rating)}>
                          {rating} / {primaryRatingQuestion?.rating_max}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <Select
                    value={feedbackFilters.sortBy}
                    onValueChange={(sortBy) => {
                      setFeedbackPage(1)
                      setFeedbackFilters((current) => ({
                        ...current,
                        sortBy: (sortBy ?? "newest") as typeof current.sortBy,
                      }))
                    }}
                  >
                    <SelectTrigger
                      aria-label="Sort responses"
                      className="w-full bg-card"
                    >
                      <SelectValue placeholder="Sort responses" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="newest">Newest first</SelectItem>
                      <SelectItem value="oldest">Oldest first</SelectItem>
                      <SelectItem value="highest_rating">
                        Highest rated
                      </SelectItem>
                      <SelectItem value="lowest_rating">
                        Lowest rated
                      </SelectItem>
                    </SelectContent>
                  </Select>
                  <label className="flex min-h-8 items-center gap-2 text-sm whitespace-nowrap">
                    <Checkbox
                      checked={feedbackFilters.hasComment}
                      onCheckedChange={(checked) => {
                        setFeedbackPage(1)
                        setFeedbackFilters((current) => ({
                          ...current,
                          hasComment: checked === true,
                        }))
                      }}
                    />
                    Has comment
                  </label>
                </div>
                {primaryRatingQuestion && (
                  <p className="text-xs text-muted-foreground">
                    Rating filter and sort use “{primaryRatingQuestion.prompt}”.
                  </p>
                )}
                {hasActiveFeedbackFilters && (
                  <div className="flex justify-end">
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        setFeedbackPage(1)
                        setFeedbackFilters({
                          search: "",
                          rating: "ALL",
                          hasComment: false,
                          sortBy: "newest",
                        })
                      }}
                    >
                      Clear filters
                    </Button>
                  </div>
                )}
              </div>
              {feedbackQuery.isPending ? (
                <Skeleton className="h-40 w-full" />
              ) : feedbackQuery.isError ? (
                <div role="alert" className="space-y-3">
                  <p className="text-sm text-destructive">
                    Could not load event feedback. {feedbackQuery.error.message}
                  </p>
                  <Button
                    variant="outline"
                    onClick={() => void feedbackQuery.refetch()}
                  >
                    Retry
                  </Button>
                </div>
              ) : feedbackQuery.data.data.length ? (
                <>
                  <div className="flex flex-wrap items-center gap-2 border-b pb-3">
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      aria-label="Previous response"
                      disabled={feedbackQuery.data.meta.page <= 1}
                      onClick={() =>
                        setFeedbackPage(feedbackQuery.data.meta.page - 1)
                      }
                    >
                      <ChevronLeft className="size-4" />
                    </Button>
                    <Input
                      key={feedbackQuery.data.meta.page}
                      type="text"
                      inputMode="numeric"
                      pattern="[0-9]*"
                      aria-label="Response number"
                      className="w-16 text-center tabular-nums"
                      defaultValue={feedbackQuery.data.meta.page}
                      onBlur={(event) =>
                        goToResponsePosition(event.currentTarget)
                      }
                      onKeyDown={(event) => {
                        if (event.key === "Enter") {
                          event.currentTarget.blur()
                        }
                      }}
                    />
                    <span className="text-sm text-muted-foreground tabular-nums">
                      of {feedbackQuery.data.meta.total_items}
                      {hasActiveFeedbackFilters ? " matching" : ""}
                    </span>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      aria-label="Next response"
                      disabled={
                        feedbackQuery.data.meta.page >=
                        feedbackQuery.data.meta.total_items
                      }
                      onClick={() =>
                        setFeedbackPage(feedbackQuery.data.meta.page + 1)
                      }
                    >
                      <ChevronRight className="size-4" />
                    </Button>
                    {canConfigure && (
                      <Button
                        type="button"
                        variant="outline"
                        className="ml-auto"
                        onClick={() => {
                          const feedback = feedbackQuery.data.data[0]
                          if (feedback) {
                            setFeedbackToDelete({
                              id: feedback.id,
                              volunteerName: feedback.volunteer_name,
                            })
                          }
                        }}
                      >
                        <Trash2 className="size-4" aria-hidden="true" />
                        Delete response
                      </Button>
                    )}
                  </div>
                  {feedbackQuery.data.data.map((feedback) => (
                    <div key={feedback.id} className="space-y-4">
                      <div className="flex flex-wrap items-center gap-3 rounded-lg border bg-card p-5">
                        <Avatar className="size-10 shrink-0">
                          <AvatarFallback>
                            {feedback.volunteer_name
                              .split(/\s+/)
                              .slice(0, 2)
                              .map((part) => part[0])
                              .join("")
                              .toUpperCase()}
                          </AvatarFallback>
                        </Avatar>
                        <div className="min-w-0">
                          <p className="font-medium [overflow-wrap:anywhere]">
                            {feedback.volunteer_name}
                          </p>
                          <time
                            className="text-xs text-muted-foreground"
                            dateTime={feedback.submitted_at}
                          >
                            Submitted {formatDate(feedback.submitted_at)}
                          </time>
                        </div>
                      </div>
                      <div className="space-y-3">
                        {feedbackQuestions.map((question, index) => {
                          const answer = feedback.custom_answers?.[question.id]
                          const options =
                            question.response_type === "YES_NO"
                              ? ["Yes", "No"]
                              : question.options
                          const selectedOptions = Array.isArray(answer)
                            ? answer.filter(
                                (value): value is string =>
                                  typeof value === "string"
                              )
                            : typeof answer === "boolean"
                              ? [answer ? "Yes" : "No"]
                              : typeof answer === "string"
                                ? [answer]
                                : []
                          const isChoice = [
                            "YES_NO",
                            "SINGLE_CHOICE",
                            "MULTIPLE_CHOICE",
                          ].includes(question.response_type)
                          return (
                            <section
                              key={question.id}
                              className="min-w-0 space-y-3 rounded-lg border bg-card p-4 sm:p-5"
                            >
                              <h3 className="font-medium [overflow-wrap:anywhere]">
                                {index + 1}. {question.prompt}
                                {question.required && (
                                  <span
                                    className="ml-1 text-destructive"
                                    aria-label="required"
                                  >
                                    *
                                  </span>
                                )}
                              </h3>
                              {isChoice ? (
                                <div className="space-y-2">
                                  {question.response_type ===
                                  "MULTIPLE_CHOICE" ? (
                                    options.map((option) => (
                                      <div
                                        key={option}
                                        className={`flex items-center gap-3 rounded-md border p-3 text-sm ${selectedOptions.includes(option) ? "border-primary bg-primary/5 font-medium" : "text-muted-foreground"}`}
                                      >
                                        <Checkbox
                                          checked={selectedOptions.includes(
                                            option
                                          )}
                                          disabled
                                          aria-label={option}
                                        />
                                        <span className="min-w-0 [overflow-wrap:anywhere]">
                                          {option}
                                        </span>
                                      </div>
                                    ))
                                  ) : (
                                    <RadioGroup
                                      value={selectedOptions[0] ?? ""}
                                      disabled
                                      aria-label={question.prompt}
                                    >
                                      {options.map((option) => (
                                        <div
                                          key={option}
                                          className={`flex items-center gap-3 rounded-md border p-3 text-sm ${selectedOptions.includes(option) ? "border-primary bg-primary/5 font-medium" : "text-muted-foreground"}`}
                                        >
                                          <RadioGroupItem
                                            value={option}
                                            aria-label={option}
                                          />
                                          <span className="min-w-0 [overflow-wrap:anywhere]">
                                            {option}
                                          </span>
                                        </div>
                                      ))}
                                    </RadioGroup>
                                  )}
                                  {selectedOptions.length === 0 && (
                                    <p className="text-sm text-muted-foreground">
                                      No answer
                                    </p>
                                  )}
                                </div>
                              ) : (
                                <p className="text-sm [overflow-wrap:anywhere] whitespace-pre-wrap">
                                  {question.response_type === "RATING" &&
                                  typeof answer === "number" &&
                                  Number.isInteger(answer) &&
                                  answer >= 1 &&
                                  answer <= question.rating_max
                                    ? `${answer} of ${question.rating_max}`
                                    : typeof answer === "string" &&
                                        answer.trim()
                                      ? answer
                                      : "No answer"}
                                </p>
                              )}
                            </section>
                          )
                        })}
                        {feedback.content && (
                          <section className="space-y-2 rounded-lg border bg-card p-4 sm:p-5">
                            <h3 className="font-medium">Additional comment</h3>
                            <p className="text-sm [overflow-wrap:anywhere] whitespace-pre-wrap">
                              {feedback.content}
                            </p>
                          </section>
                        )}
                      </div>
                    </div>
                  ))}
                </>
              ) : (
                <EmptyState
                  title={
                    hasActiveFeedbackFilters
                      ? "No responses match these filters"
                      : "No volunteer feedback yet"
                  }
                  description={
                    hasActiveFeedbackFilters
                      ? "Try adjusting the search or filters."
                      : "Submitted feedback will appear here after volunteers participate in this event."
                  }
                  className="py-8 sm:py-8"
                />
              )}
            </TabsContent>
            <AlertDialog
              open={feedbackToDelete !== null}
              onOpenChange={(open) => {
                if (!open && !deleteResponseMutation.isPending) {
                  setFeedbackToDelete(null)
                }
              }}
            >
              <AlertDialogPortal>
                <AlertDialogBackdrop />
                <AlertDialogPopup>
                  <AlertDialogTitle>Delete this response?</AlertDialogTitle>
                  <AlertDialogDescription>
                    This permanently deletes the feedback submitted by{" "}
                    {feedbackToDelete?.volunteerName}. This cannot be undone.
                  </AlertDialogDescription>
                  <div className="flex justify-end gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      disabled={deleteResponseMutation.isPending}
                      onClick={() => setFeedbackToDelete(null)}
                    >
                      Keep response
                    </Button>
                    <Button
                      type="button"
                      variant="destructive"
                      loading={deleteResponseMutation.isPending}
                      disabled={!feedbackToDelete}
                      onClick={() => {
                        if (feedbackToDelete) {
                          deleteResponseMutation.mutate(feedbackToDelete.id)
                        }
                      }}
                    >
                      Delete response
                    </Button>
                  </div>
                </AlertDialogPopup>
              </AlertDialogPortal>
            </AlertDialog>
            <AlertDialog
              open={deleteDialogOpen}
              onOpenChange={setDeleteDialogOpen}
            >
              <AlertDialogPortal>
                <AlertDialogBackdrop />
                <AlertDialogPopup>
                  <AlertDialogTitle>
                    Delete all feedback responses?
                  </AlertDialogTitle>
                  <AlertDialogDescription>
                    This permanently deletes all{" "}
                    {feedbackSummaryQuery.data?.data.total_responses ?? 0}{" "}
                    responses for this event. It also unlocks the feedback
                    questions so they can be edited again.
                  </AlertDialogDescription>
                  <div className="flex justify-end gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      disabled={deleteResponsesMutation.isPending}
                      onClick={() => setDeleteDialogOpen(false)}
                    >
                      Cancel
                    </Button>
                    <Button
                      type="button"
                      variant="destructive"
                      loading={deleteResponsesMutation.isPending}
                      onClick={() => deleteResponsesMutation.mutate()}
                    >
                      Delete all responses
                    </Button>
                  </div>
                </AlertDialogPopup>
              </AlertDialogPortal>
            </AlertDialog>
          </>
        ) : (
          <>
            {["summary", "question", "individual"].map((tab) => (
              <TabsContent key={tab} value={tab} className="mt-6">
                <EmptyState
                  icon={MessageSquareText}
                  title="Feedback unavailable"
                  description={
                    context.event.cancelled_at
                      ? "This event was cancelled."
                      : "Responses will be available after the event is completed."
                  }
                />
              </TabsContent>
            ))}
          </>
        )}
      </Tabs>
    </TabsContent>
  )
}
