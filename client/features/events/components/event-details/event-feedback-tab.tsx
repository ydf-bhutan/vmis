"use client"

import { useState } from "react"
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
  Copy,
  Download,
  EllipsisVertical,
  Filter,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react"
import { toast } from "sonner"
import type { EventDetailsTabsContext } from "./event-details-tabs-context"
import { EmptyState } from "@/components/empty-state"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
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
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { MessageSquareText } from "lucide-react"
import { Switch } from "@/components/ui/switch"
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
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import {
  deleteAllEventFeedback,
  deleteEventFeedbackResponse,
  downloadEventFeedbackCsv,
  eventKeys,
  updateEventFeedbackQuestions,
} from "@/features/events/api/events-api"
import type {
  EventFeedbackQuestion,
  EventFeedbackQuestionSummary,
} from "@/features/events/api/events-api"
import {
  EVENT_FEEDBACK_WORD_LIMITS,
  feedbackWordCount,
} from "@/features/events/lib/event-feedback"

const feedbackResponseTypeLabels: Record<
  EventFeedbackQuestion["response_type"],
  string
> = {
  RATING: "Rating",
  YES_NO: "Yes or no",
  SINGLE_CHOICE: "Multiple choice",
  MULTIPLE_CHOICE: "Checkboxes",
  SHORT_TEXT: "Short answer",
  LONG_TEXT: "Paragraph",
}

function FeedbackQuestionSummaryCard({
  question,
  summary,
  totalResponses,
  index,
}: {
  question: EventFeedbackQuestion
  summary: EventFeedbackQuestionSummary
  totalResponses: number
  index: number
}) {
  const title = index + 1 + ". " + question.prompt
  if (question.response_type === "RATING") {
    const distribution = Array.from(
      { length: question.rating_max },
      (_, optionIndex) => summary.option_counts[String(optionIndex + 1)] ?? 0
    )
    const rows = distribution.map((count, optionIndex) => ({
      rating: String(optionIndex + 1),
      responses: count,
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
      <section className="min-w-0 rounded-lg border bg-muted/20 p-4">
        <div className="min-w-0">
          <h3 className="line-clamp-2 text-sm font-medium">{title}</h3>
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
          <>
            <ChartContainer
              config={chartConfig}
              className="mt-3 h-40 w-full"
              role="img"
              aria-label={`Rating distribution: ${rows.map((row) => `${row.rating}, ${row.responses} responses`).join("; ")}`}
            >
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
            </ChartContainer>
            <p className="sr-only">
              {rows
                .map(
                  (row) =>
                    `${row.rating} out of ${question.rating_max}: ${row.responses} responses`
                )
                .join("; ")}
            </p>
          </>
        ) : (
          <p className="mt-4 text-sm text-muted-foreground">No answers yet.</p>
        )}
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
      <section className="min-w-0 space-y-3 rounded-lg border bg-muted/20 p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <h3 className="line-clamp-2 text-sm font-medium">{title}</h3>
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
  const groupedTextAnswers = Array.from(
    summary.text_answers.reduce((groups, answer) => {
      const key = answer.trim().replace(/\s+/g, " ")
      if (!groups.has(key)) groups.set(key, answer)
      return groups
    }, new Map<string, string>())
  )
  return (
    <section className="min-w-0 space-y-3 rounded-lg border bg-muted/20 p-4">
      <div className="min-w-0">
        <h3 className="line-clamp-2 text-sm font-medium">{title}</h3>
        <p className="mt-1 text-xs text-muted-foreground">
          {summary.answered_count} responses
        </p>
      </div>
      {summary.text_answers.length > 0 ? (
        <div
          className="max-h-72 space-y-1 overflow-y-auto pr-1"
          aria-label={"Written answers to " + question.prompt}
        >
          {groupedTextAnswers.map(([key, answer]) => (
            <div key={key} className="rounded-md bg-muted/30 px-4 py-3">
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
      {summary.answered_count > summary.text_answers.length && (
        <p className="text-xs text-muted-foreground">
          Showing the 100 most recent answers.
        </p>
      )}
    </section>
  )
}

export function EventFeedbackTab({
  context,
}: {
  context: EventDetailsTabsContext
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
  const [editingQuestions, setEditingQuestions] = useState(false)
  const [questions, setQuestions] = useState<EventFeedbackQuestion[]>([])
  const [activeQuestionId, setActiveQuestionId] = useState<string | null>(null)
  const [exportingFeedback, setExportingFeedback] = useState(false)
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
  const questionMutation = useMutation({
    mutationFn: () => updateEventFeedbackQuestions(context.event.id, questions),
    onSuccess: async (event) => {
      setQuestions(event.feedback_questions ?? [])
      setEditingQuestions(false)
      toast.success("Feedback questions saved.")
      await queryClient.invalidateQueries({
        queryKey: eventKeys.detail(event.id),
      })
    },
    onError: (error: Error) => toast.error(error.message),
  })
  const canConfigure =
    context.access.can("events.update") &&
    ["OPEN", "FULL", "COMPLETED"].includes(context.event.status)
  const hasFeedbackResponses =
    context.event.feedback_questions_locked === true ||
    (feedbackSummaryQuery.data?.data.total_responses ?? 0) > 0
  const defaultFeedbackSection =
    canConfigure && !hasFeedbackResponses ? "questions" : "responses"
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

  function removeQuestion(id: string) {
    const index = questions.findIndex((item) => item.id === id)
    const next = questions.filter((item) => item.id !== id)
    setQuestions(next)
    if (activeQuestionId === id) {
      setActiveQuestionId(next[Math.min(index, next.length - 1)]?.id ?? null)
    }
  }

  function addQuestion() {
    if (questions.length >= 9) return
    const question: EventFeedbackQuestion = {
      id: crypto.randomUUID(),
      prompt: "",
      response_type: "SINGLE_CHOICE",
      required: true,
      options: ["Option 1"],
      rating_max: 5,
    }
    setQuestions((current) => [...current, question])
    setActiveQuestionId(question.id)
  }

  function duplicateQuestion(id: string) {
    const index = questions.findIndex((item) => item.id === id)
    const source = questions[index]
    if (!source || questions.length >= 9) return
    const copy = {
      ...source,
      id: crypto.randomUUID(),
      options: [...source.options],
    }
    const next = [...questions]
    next.splice(index + 1, 0, copy)
    setQuestions(next)
    setActiveQuestionId(copy.id)
  }

  function moveQuestion(id: string, offset: -1 | 1) {
    const index = questions.findIndex((item) => item.id === id)
    const target = index + offset
    if (index < 0 || target < 0 || target >= questions.length) return
    const next = [...questions]
    ;[next[index], next[target]] = [next[target], next[index]]
    setQuestions(next)
  }

  async function downloadFeedbackCsv() {
    setExportingFeedback(true)
    try {
      const blob = await downloadEventFeedbackCsv(context.event.id)
      const url = URL.createObjectURL(blob)
      const link = document.createElement("a")
      link.href = url
      const safeTitle = context.event.title
        .normalize("NFKC")
        .replace(/[\u0000-\u001f\u007f<>:"/\\|?*]+/g, "-")
        .replace(/\s+/g, " ")
        .trim()
        .replace(/^[. ]+|[. ]+$/g, "")
        .slice(0, 140)
        .replace(/[. ]+$/g, "")
      link.download = `${safeTitle || "Event"} - Feedback responses.csv`
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      toast.success("Feedback responses downloaded.")
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not download feedback responses."
      )
    } finally {
      setExportingFeedback(false)
    }
  }
  return (
    <TabsContent value="feedback">
      <Accordion
        key={defaultFeedbackSection}
        multiple
        defaultValue={[defaultFeedbackSection]}
        className="space-y-3"
      >
        {!hasFeedbackResponses && (
          <AccordionItem
            value="questions"
            className="rounded-xl border bg-card px-4"
          >
            <AccordionTrigger className="text-base">
              Questionnaire
            </AccordionTrigger>
            <AccordionContent className="pb-4">
              <div className="space-y-4">
                <p className="text-sm text-muted-foreground">
                  {canConfigure
                    ? "Create custom questions for volunteers. Rating scales can be 1 to 3, 1 to 5, or 1 to 10. Editable until the first response is submitted."
                    : "Questions volunteers will answer at this event."}
                </p>
                <div className="space-y-3">
                  {!canConfigure ? (
                    feedbackQuestions.length ? (
                      <ol className="space-y-3">
                        {feedbackQuestions.map((question, index) => (
                          <li
                            key={question.id}
                            className="space-y-2 rounded-lg border bg-muted/20 p-4"
                          >
                            <div className="flex flex-wrap items-start justify-between gap-2">
                              <p className="font-medium">
                                {index + 1}. {question.prompt}
                                {question.required && (
                                  <span
                                    className="ml-1 text-destructive"
                                    aria-label="Required"
                                  >
                                    *
                                  </span>
                                )}
                              </p>
                              <Badge variant="outline">
                                {
                                  feedbackResponseTypeLabels[
                                    question.response_type
                                  ]
                                }
                              </Badge>
                            </div>
                            {question.response_type === "RATING" ? (
                              <p className="text-sm text-muted-foreground">
                                Rate from 1 to {question.rating_max}
                              </p>
                            ) : question.response_type === "YES_NO" ? (
                              <p className="text-sm text-muted-foreground">
                                Yes · No
                              </p>
                            ) : question.options.length > 0 ? (
                              <ul className="list-inside list-disc space-y-1 text-sm text-muted-foreground">
                                {question.options.map((option) => (
                                  <li key={option}>{option}</li>
                                ))}
                              </ul>
                            ) : null}
                          </li>
                        ))}
                      </ol>
                    ) : (
                      <p className="text-sm text-muted-foreground">
                        The event organizer has not added any feedback questions
                        yet.
                      </p>
                    )
                  ) : context.event.feedback_questions_locked ? (
                    <p className="text-sm text-muted-foreground">
                      {context.event.feedback_questions?.length ?? 0} feedback
                      questions are locked.
                    </p>
                  ) : editingQuestions ? (
                    <>
                      <div className="space-y-3">
                        {questions.length === 0 ? (
                          <EmptyState
                            icon={MessageSquareText}
                            title="No feedback questions yet"
                            description="Add a question to create a custom feedback form."
                            className="rounded-lg border bg-card py-10"
                          />
                        ) : (
                          questions.map((question, index) => (
                            <div
                              key={question.id}
                              className="space-y-5 rounded-lg border bg-card p-5"
                            >
                              {question.id !==
                              (activeQuestionId ?? questions.at(-1)?.id) ? (
                                <Button
                                  type="button"
                                  variant="ghost"
                                  className="h-auto w-full justify-start px-2 py-3 text-left"
                                  onClick={() =>
                                    setActiveQuestionId(question.id)
                                  }
                                >
                                  <span className="min-w-0 flex-1">
                                    <span className="block text-base font-medium">
                                      {question.prompt || "Question"}
                                    </span>
                                    <span className="mt-2 block truncate text-sm text-muted-foreground">
                                      {question.response_type ===
                                        "SINGLE_CHOICE" ||
                                      question.response_type ===
                                        "MULTIPLE_CHOICE"
                                        ? question.options[0] ||
                                          "No options yet"
                                        : feedbackResponseTypeLabels[
                                            question.response_type
                                          ]}
                                    </span>
                                  </span>
                                </Button>
                              ) : (
                                <>
                                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-[minmax(0,1fr)_14rem] sm:items-start">
                                    <div className="min-w-0 space-y-1.5">
                                      <Label
                                        htmlFor={`organizer-feedback-${question.id}`}
                                      >
                                        Question {index + 1}
                                      </Label>
                                      <Input
                                        id={`organizer-feedback-${question.id}`}
                                        value={question.prompt}
                                        maxLength={3000}
                                        placeholder="Untitled question"
                                        className="h-14 rounded-none border-0 border-b bg-muted/30 px-4 text-lg shadow-none focus-visible:ring-0"
                                        onChange={(event) =>
                                          feedbackWordCount(
                                            event.target.value
                                          ) <=
                                            EVENT_FEEDBACK_WORD_LIMITS.questionPrompt &&
                                          setQuestions((current) =>
                                            current.map((item) =>
                                              item.id === question.id
                                                ? {
                                                    ...item,
                                                    prompt: event.target.value,
                                                  }
                                                : item
                                            )
                                          )
                                        }
                                      />
                                    </div>
                                    <div className="space-y-1.5">
                                      <Label
                                        htmlFor={`organizer-feedback-type-${question.id}`}
                                      >
                                        Answer format
                                      </Label>
                                      <Select
                                        value={question.response_type}
                                        onValueChange={(value) =>
                                          setQuestions((current) =>
                                            current.map((item) =>
                                              item.id === question.id
                                                ? {
                                                    ...item,
                                                    response_type:
                                                      value as EventFeedbackQuestion["response_type"],
                                                    options:
                                                      value ===
                                                        "SINGLE_CHOICE" ||
                                                      value ===
                                                        "MULTIPLE_CHOICE"
                                                        ? ["Option 1"]
                                                        : [],
                                                  }
                                                : item
                                            )
                                          )
                                        }
                                      >
                                        <SelectTrigger
                                          id={`organizer-feedback-type-${question.id}`}
                                          className="w-full"
                                        >
                                          <SelectValue>
                                            {
                                              feedbackResponseTypeLabels[
                                                question.response_type
                                              ]
                                            }
                                          </SelectValue>
                                        </SelectTrigger>
                                        <SelectContent>
                                          <SelectItem value="RATING">
                                            Rating
                                          </SelectItem>
                                          <SelectItem value="YES_NO">
                                            Yes or no
                                          </SelectItem>
                                          <SelectItem value="SINGLE_CHOICE">
                                            Multiple choice
                                          </SelectItem>
                                          <SelectItem value="MULTIPLE_CHOICE">
                                            Checkboxes
                                          </SelectItem>
                                          <SelectItem value="SHORT_TEXT">
                                            Short answer
                                          </SelectItem>
                                          <SelectItem value="LONG_TEXT">
                                            Paragraph
                                          </SelectItem>
                                        </SelectContent>
                                      </Select>
                                      {question.response_type === "RATING" && (
                                        <div className="mt-3 space-y-1.5">
                                          <Label
                                            htmlFor={`organizer-feedback-scale-${question.id}`}
                                          >
                                            Rating scale
                                          </Label>
                                          <Select
                                            value={String(question.rating_max)}
                                            onValueChange={(value) =>
                                              setQuestions((current) =>
                                                current.map((item) =>
                                                  item.id === question.id
                                                    ? {
                                                        ...item,
                                                        rating_max:
                                                          Number(value),
                                                      }
                                                    : item
                                                )
                                              )
                                            }
                                            items={[
                                              { value: "3", label: "1 to 3" },
                                              { value: "5", label: "1 to 5" },
                                              { value: "10", label: "1 to 10" },
                                            ]}
                                          >
                                            <SelectTrigger
                                              id={`organizer-feedback-scale-${question.id}`}
                                              className="w-full"
                                            >
                                              <SelectValue />
                                            </SelectTrigger>
                                            <SelectContent>
                                              <SelectItem value="3">
                                                1 to 3
                                              </SelectItem>
                                              <SelectItem value="5">
                                                1 to 5
                                              </SelectItem>
                                              <SelectItem value="10">
                                                1 to 10
                                              </SelectItem>
                                            </SelectContent>
                                          </Select>
                                        </div>
                                      )}
                                    </div>
                                  </div>
                                  {(question.response_type ===
                                    "SINGLE_CHOICE" ||
                                    question.response_type ===
                                      "MULTIPLE_CHOICE") && (
                                    <div className="space-y-1.5">
                                      <Label
                                        htmlFor={`organizer-feedback-options-${question.id}`}
                                      >
                                        Answer choices
                                      </Label>
                                      <div className="space-y-2">
                                        {question.options.map(
                                          (option, optionIndex) => (
                                            <div
                                              key={optionIndex}
                                              className="space-y-1"
                                            >
                                              <div className="flex min-w-0 items-center gap-2">
                                                <span
                                                  aria-hidden="true"
                                                  className={`size-4 shrink-0 border-2 text-muted-foreground ${question.response_type === "MULTIPLE_CHOICE" ? "rounded-sm" : "rounded-full"}`}
                                                />
                                                <Input
                                                  aria-label={`Question ${index + 1}, option ${optionIndex + 1}`}
                                                  value={option}
                                                  maxLength={2000}
                                                  placeholder={`Option ${optionIndex + 1}`}
                                                  className="h-10 min-w-0 flex-1 rounded-none border-0 border-b px-1 shadow-none focus-visible:ring-0"
                                                  onChange={(event) =>
                                                    feedbackWordCount(
                                                      event.target.value
                                                    ) <=
                                                      EVENT_FEEDBACK_WORD_LIMITS.choiceOption &&
                                                    setQuestions((current) =>
                                                      current.map((item) => {
                                                        if (
                                                          item.id !==
                                                          question.id
                                                        )
                                                          return item
                                                        const options = [
                                                          ...item.options,
                                                        ]
                                                        options[optionIndex] =
                                                          event.target.value
                                                        return {
                                                          ...item,
                                                          options,
                                                        }
                                                      })
                                                    )
                                                  }
                                                />
                                                <Button
                                                  type="button"
                                                  variant="ghost"
                                                  size="icon-sm"
                                                  className="shrink-0"
                                                  aria-label={`Remove option ${optionIndex + 1}`}
                                                  disabled={
                                                    question.options.length <= 1
                                                  }
                                                  onClick={() =>
                                                    setQuestions((current) =>
                                                      current.map((item) =>
                                                        item.id === question.id
                                                          ? {
                                                              ...item,
                                                              options:
                                                                item.options.filter(
                                                                  (
                                                                    _,
                                                                    currentIndex
                                                                  ) =>
                                                                    currentIndex !==
                                                                    optionIndex
                                                                ),
                                                            }
                                                          : item
                                                      )
                                                    )
                                                  }
                                                >
                                                  <X className="size-4" />
                                                </Button>
                                              </div>
                                            </div>
                                          )
                                        )}
                                      </div>
                                      {question.options.length < 8 && (
                                        <Button
                                          type="button"
                                          variant="ghost"
                                          size="sm"
                                          onClick={() =>
                                            setQuestions((current) =>
                                              current.map((item) =>
                                                item.id === question.id
                                                  ? {
                                                      ...item,
                                                      options: [
                                                        ...item.options,
                                                        `Option ${item.options.length + 1}`,
                                                      ],
                                                    }
                                                  : item
                                              )
                                            )
                                          }
                                        >
                                          <Plus className="size-4" /> Add option
                                        </Button>
                                      )}
                                    </div>
                                  )}
                                  <div className="flex flex-wrap items-center justify-end gap-3 border-t pt-4">
                                    <Button
                                      type="button"
                                      variant="ghost"
                                      size="icon"
                                      aria-label={`Duplicate question ${index + 1}`}
                                      disabled={questions.length >= 9}
                                      onClick={() =>
                                        duplicateQuestion(question.id)
                                      }
                                    >
                                      <Copy className="size-4" />
                                    </Button>
                                    <Button
                                      type="button"
                                      variant="ghost"
                                      size="icon"
                                      aria-label={`Remove question ${index + 1}`}
                                      onClick={() =>
                                        removeQuestion(question.id)
                                      }
                                    >
                                      <Trash2 className="size-4" />
                                    </Button>
                                    <div
                                      aria-hidden="true"
                                      className="mx-1 h-8 w-px bg-border"
                                    />
                                    <label className="flex items-center gap-2 text-sm">
                                      <Switch
                                        checked={question.required}
                                        onCheckedChange={(required) =>
                                          setQuestions((current) =>
                                            current.map((item) =>
                                              item.id === question.id
                                                ? { ...item, required }
                                                : item
                                            )
                                          )
                                        }
                                      />
                                      Required
                                    </label>
                                    <DropdownMenu>
                                      <DropdownMenuTrigger
                                        render={
                                          <Button
                                            type="button"
                                            variant="ghost"
                                            size="icon"
                                            aria-label={`More actions for question ${index + 1}`}
                                          />
                                        }
                                      >
                                        <EllipsisVertical className="size-4" />
                                      </DropdownMenuTrigger>
                                      <DropdownMenuContent align="end">
                                        <DropdownMenuItem
                                          disabled={index === 0}
                                          onClick={() =>
                                            moveQuestion(question.id, -1)
                                          }
                                        >
                                          Move question up
                                        </DropdownMenuItem>
                                        <DropdownMenuItem
                                          disabled={
                                            index === questions.length - 1
                                          }
                                          onClick={() =>
                                            moveQuestion(question.id, 1)
                                          }
                                        >
                                          Move question down
                                        </DropdownMenuItem>
                                      </DropdownMenuContent>
                                    </DropdownMenu>
                                  </div>
                                </>
                              )}
                            </div>
                          ))
                        )}
                        {questions.length < 9 && (
                          <div className="flex justify-end">
                            <Button
                              type="button"
                              variant="outline"
                              onClick={addQuestion}
                            >
                              <Plus className="size-4" /> Add next question
                            </Button>
                          </div>
                        )}
                      </div>
                      <div className="flex justify-end gap-2 border-t pt-3">
                        <Button
                          type="button"
                          variant="outline"
                          disabled={questionMutation.isPending}
                          onClick={() => setEditingQuestions(false)}
                        >
                          Cancel
                        </Button>
                        <Button
                          type="button"
                          loading={questionMutation.isPending}
                          onClick={() => {
                            const incomplete = questions.find(
                              (question) =>
                                !question.prompt.trim() ||
                                feedbackWordCount(question.prompt) >
                                  EVENT_FEEDBACK_WORD_LIMITS.questionPrompt ||
                                question.options.some(
                                  (option) =>
                                    feedbackWordCount(option) >
                                    EVENT_FEEDBACK_WORD_LIMITS.choiceOption
                                ) ||
                                (["SINGLE_CHOICE", "MULTIPLE_CHOICE"].includes(
                                  question.response_type
                                ) &&
                                  new Set(
                                    question.options
                                      .map((option) => option.trim())
                                      .filter(Boolean)
                                  ).size < 2)
                            )
                            if (incomplete) {
                              toast.error(
                                "Keep question prompts within 30 words, choices within 20 words, and add at least two unique choices."
                              )
                              return
                            }
                            questionMutation.mutate()
                          }}
                        >
                          Save questions
                        </Button>
                      </div>
                    </>
                  ) : (
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <p className="text-sm text-muted-foreground">
                        {context.event.feedback_questions?.length ?? 0}{" "}
                        questions configured
                      </p>
                      <Button
                        type="button"
                        variant="outline"
                        onClick={() => {
                          setQuestions(context.event.feedback_questions ?? [])
                          setActiveQuestionId(
                            context.event.feedback_questions?.at(-1)?.id ?? null
                          )
                          setEditingQuestions(true)
                        }}
                      >
                        Edit questions
                      </Button>
                    </div>
                  )}
                </div>
              </div>
            </AccordionContent>
          </AccordionItem>
        )}
        {hasFeedbackResponses && (
          <AccordionItem
            value="responses"
            className="rounded-xl border bg-card px-4"
          >
            <AccordionTrigger className="text-base">
              Responses ({feedbackSummaryQuery.data?.data.total_responses ?? 0})
            </AccordionTrigger>
            <AccordionContent className="pb-4">
              {feedbackAvailable ? (
                <div id="event-feedback" className="scroll-mt-6 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="text-sm text-muted-foreground">
                        Feedback submitted by volunteers marked present at this
                        event.
                      </p>
                    </div>
                    <DropdownMenu>
                      <DropdownMenuTrigger
                        render={
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            aria-label="Response actions"
                          />
                        }
                      >
                        <EllipsisVertical className="size-5" />
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end" className="w-64">
                        <DropdownMenuItem
                          disabled={
                            exportingFeedback ||
                            !feedbackSummaryQuery.data?.data.total_responses
                          }
                          onClick={() => void downloadFeedbackCsv()}
                        >
                          <Download className="size-4" />
                          {exportingFeedback
                            ? "Preparing CSV..."
                            : "Download responses as CSV"}
                        </DropdownMenuItem>
                        {canConfigure && (
                          <DropdownMenuItem
                            variant="destructive"
                            disabled={
                              !feedbackSummaryQuery.data?.data.total_responses
                            }
                            onClick={() => setDeleteDialogOpen(true)}
                          >
                            <Trash2 className="size-4" />
                            Delete all responses
                          </DropdownMenuItem>
                        )}
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </div>
                  <Tabs defaultValue="summary" className="space-y-4">
                    <TabsList
                      variant="line"
                      className="w-full rounded-none border-b"
                    >
                      <TabsTrigger value="summary">Summary</TabsTrigger>
                      <TabsTrigger value="question">Question</TabsTrigger>
                      <TabsTrigger value="individual">Individual</TabsTrigger>
                    </TabsList>
                    <TabsContent
                      value="summary"
                      className="mx-auto w-full max-w-[900px] space-y-3"
                    >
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
                              onClick={() =>
                                void feedbackSummaryQuery.refetch()
                              }
                            >
                              Retry
                            </Button>
                          </div>
                        ) : feedbackSummaryQuery.data.data.total_responses >
                            0 && feedbackQuestions.length > 0 ? (
                          <div className="grid grid-cols-1 gap-3">
                            {feedbackQuestions.map((question, index) => {
                              const summary =
                                feedbackSummaryQuery.data.data.questions[
                                  question.id
                                ]
                              return summary ? (
                                <FeedbackQuestionSummaryCard
                                  key={question.id}
                                  question={question}
                                  summary={summary}
                                  totalResponses={
                                    feedbackSummaryQuery.data.data
                                      .total_responses
                                  }
                                  index={index}
                                />
                              ) : null
                            })}
                          </div>
                        ) : (
                          <p className="rounded-lg border bg-muted/20 p-3 text-sm text-muted-foreground">
                            {feedbackSummaryQuery.data.data.total_responses > 0
                              ? "No feedback questions are configured for this event."
                              : "Answer summaries will appear after volunteers submit feedback."}
                          </p>
                        )}
                      </div>
                    </TabsContent>
                    <TabsContent
                      value="question"
                      className="mx-auto w-full max-w-[900px] space-y-3"
                    >
                      {feedbackQuestions.length ? (
                        <>
                          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                            <Select
                              value={selectedSummaryQuestion.id}
                              onValueChange={(value) =>
                                setSelectedSummaryQuestionId(value ?? null)
                              }
                            >
                              <SelectTrigger className="w-full sm:w-[min(42rem,calc(100vw-12rem))] sm:flex-none">
                                <SelectValue>
                                  {feedbackQuestions.indexOf(
                                    selectedSummaryQuestion
                                  ) + 1}
                                  . {selectedSummaryQuestion.prompt}
                                </SelectValue>
                              </SelectTrigger>
                              <SelectContent>
                                {feedbackQuestions.map((question, index) => (
                                  <SelectItem
                                    key={question.id}
                                    value={question.id}
                                  >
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
                                disabled={
                                  feedbackQuestions.indexOf(
                                    selectedSummaryQuestion
                                  ) <= 0
                                }
                                onClick={() => {
                                  const index = feedbackQuestions.indexOf(
                                    selectedSummaryQuestion
                                  )
                                  setSelectedSummaryQuestionId(
                                    feedbackQuestions[index - 1]?.id ?? null
                                  )
                                }}
                              >
                                <ChevronLeft className="size-5" />
                              </Button>
                              <span className="min-w-20 text-center text-sm tabular-nums">
                                {feedbackQuestions.indexOf(
                                  selectedSummaryQuestion
                                ) + 1}{" "}
                                of {feedbackQuestions.length}
                              </span>
                              <Button
                                type="button"
                                variant="ghost"
                                size="icon"
                                aria-label="Next question"
                                disabled={
                                  feedbackQuestions.indexOf(
                                    selectedSummaryQuestion
                                  ) >=
                                  feedbackQuestions.length - 1
                                }
                                onClick={() => {
                                  const index = feedbackQuestions.indexOf(
                                    selectedSummaryQuestion
                                  )
                                  setSelectedSummaryQuestionId(
                                    feedbackQuestions[index + 1]?.id ?? null
                                  )
                                }}
                              >
                                <ChevronRight className="size-5" />
                              </Button>
                            </div>
                          </div>
                          {(() => {
                            const question = feedbackQuestions.find(
                              (item) => item.id === selectedSummaryQuestion.id
                            )
                            const summary =
                              question &&
                              feedbackSummaryQuery.data?.data.questions[
                                question.id
                              ]
                            const index = question
                              ? feedbackQuestions.indexOf(question)
                              : -1
                            if (!question || !summary)
                              return (
                                <p className="text-sm text-muted-foreground">
                                  Question summaries will appear after responses
                                  are submitted.
                                </p>
                              )
                            if (
                              question.response_type === "SHORT_TEXT" ||
                              question.response_type === "LONG_TEXT"
                            ) {
                              return (
                                <FeedbackQuestionSummaryCard
                                  question={question}
                                  summary={summary}
                                  totalResponses={
                                    feedbackSummaryQuery.data?.data
                                      .total_responses ?? 0
                                  }
                                  index={index}
                                />
                              )
                            }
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
                              <section className="rounded-lg border bg-muted/20 p-4 sm:p-5">
                                <h3 className="text-base font-medium break-words">
                                  {index + 1}. {question.prompt}
                                </h3>
                                <p className="mt-1 text-sm text-muted-foreground">
                                  {summary.answered_count} of{" "}
                                  {feedbackSummaryQuery.data?.data
                                    .total_responses ?? 0}{" "}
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
                                    const count =
                                      summary.option_counts[option] ?? 0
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
                                          {count === 1
                                            ? "response"
                                            : "responses"}
                                        </p>
                                      </li>
                                    )
                                  })}
                                </ul>
                              </section>
                            )
                          })()}
                        </>
                      ) : (
                        <p className="text-sm text-muted-foreground">
                          No feedback questions are configured.
                        </p>
                      )}
                    </TabsContent>
                    <TabsContent
                      value="individual"
                      className="mx-auto w-full max-w-[900px] space-y-3"
                    >
                      <div className="space-y-3 rounded-lg border p-3">
                        <div className="flex flex-wrap items-center justify-between gap-3">
                          <div className="flex items-center gap-2 text-sm font-medium">
                            <Filter
                              className="size-4 text-muted-foreground"
                              aria-hidden="true"
                            />
                            Find responses
                          </div>
                        </div>
                        <div className="grid gap-2 md:grid-cols-[minmax(12rem,1fr)_11rem_12rem_auto]">
                          <div className="relative min-w-0">
                            <Search
                              className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
                              aria-hidden="true"
                            />
                            <Input
                              aria-label="Search volunteers or comments"
                              className="pl-9"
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
                            <SelectTrigger className="w-full">
                              <SelectValue placeholder="Any rating" />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="ALL">Any rating</SelectItem>
                              {Array.from(
                                {
                                  length:
                                    primaryRatingQuestion?.rating_max ?? 0,
                                },
                                (_, index) =>
                                  (primaryRatingQuestion?.rating_max ?? 0) -
                                  index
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
                                sortBy: (sortBy ??
                                  "newest") as typeof current.sortBy,
                              }))
                            }}
                          >
                            <SelectTrigger className="w-full">
                              <SelectValue placeholder="Sort responses" />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="newest">
                                Newest first
                              </SelectItem>
                              <SelectItem value="oldest">
                                Oldest first
                              </SelectItem>
                              <SelectItem value="highest_rating">
                                Highest rated
                              </SelectItem>
                              <SelectItem value="lowest_rating">
                                Lowest rated
                              </SelectItem>
                            </SelectContent>
                          </Select>
                          <label className="flex items-center gap-2 rounded-md border px-3 text-sm whitespace-nowrap">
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
                            Rating filter and sort use “
                            {primaryRatingQuestion.prompt}”.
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
                            Could not load event feedback.{" "}
                            {feedbackQuery.error.message}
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
                                setFeedbackPage(
                                  feedbackQuery.data.meta.page - 1
                                )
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
                                setFeedbackPage(
                                  feedbackQuery.data.meta.page + 1
                                )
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
                              <div className="flex flex-wrap items-center gap-3">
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
                                    Submitted{" "}
                                    {formatDate(feedback.submitted_at)}
                                  </time>
                                </div>
                              </div>
                              <div className="space-y-3">
                                {feedbackQuestions.map((question, index) => {
                                  const answer =
                                    feedback.custom_answers?.[question.id]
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
                                          {question.response_type ===
                                            "RATING" &&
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
                                    <h3 className="font-medium">
                                      Additional comment
                                    </h3>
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
                  </Tabs>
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
                        <AlertDialogTitle>
                          Delete this response?
                        </AlertDialogTitle>
                        <AlertDialogDescription>
                          This permanently deletes the feedback submitted by{" "}
                          {feedbackToDelete?.volunteerName}. This cannot be
                          undone.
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
                                deleteResponseMutation.mutate(
                                  feedbackToDelete.id
                                )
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
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Feedback will appear after the event is completed and
                  volunteers have submitted their responses.
                </p>
              )}
            </AccordionContent>
          </AccordionItem>
        )}
      </Accordion>
    </TabsContent>
  )
}
