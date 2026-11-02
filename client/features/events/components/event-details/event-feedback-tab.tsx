"use client"

import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Filter, Plus, Search, Trash2 } from "lucide-react"
import { toast } from "sonner"
import type { EventDetailsTabsContext } from "./event-details-tabs-context"
import { EmptyState } from "@/components/empty-state"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { MessageSquareText, Star } from "lucide-react"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { TabsContent } from "@/components/ui/tabs"
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import {
  eventKeys,
  updateEventFeedbackQuestions,
} from "@/features/events/api/events-api"
import type { EventFeedbackQuestion } from "@/features/events/api/events-api"

const feedbackResponseTypeLabels: Record<
  EventFeedbackQuestion["response_type"],
  string
> = {
  RATING: "Rating (1–5)",
  YES_NO: "Yes or no",
  SINGLE_CHOICE: "Choose one",
  MULTIPLE_CHOICE: "Choose multiple",
  SHORT_TEXT: "Short answer",
  LONG_TEXT: "Long answer",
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
  const hasActiveFeedbackFilters =
    feedbackFilters.search.trim().length > 0 ||
    feedbackFilters.rating !== "ALL" ||
    feedbackFilters.hasComment ||
    feedbackFilters.sortBy !== "newest"
  return (
    <TabsContent value="feedback" className="space-y-5">
      {canConfigure && (
        <Card>
          <CardHeader>
            <CardTitle>Feedback questionnaire</CardTitle>
            <CardDescription>
              Four fixed 1–5 ratings, plus up to five custom questions.
              {context.event.feedback_questions_locked
                ? " Locked after the first volunteer response."
                : " Editable until the first response is submitted."}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {context.event.feedback_questions_locked ? (
              <p className="text-sm text-muted-foreground">
                {context.event.feedback_questions?.length ?? 0} custom questions
                are in use.
              </p>
            ) : editingQuestions ? (
              <>
                <div className="space-y-3">
                  {questions.map((question, index) => (
                    <div
                      key={question.id}
                      className="space-y-3 rounded-lg border bg-muted/10 p-4"
                    >
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-[minmax(0,1fr)_13rem_auto] sm:items-start">
                        <div className="min-w-0 space-y-1.5">
                          <Label htmlFor={`organizer-feedback-${question.id}`}>
                            Question {index + 1}
                          </Label>
                          <Textarea
                            id={`organizer-feedback-${question.id}`}
                            value={question.prompt}
                            maxLength={180}
                            rows={2}
                            className="min-h-20 resize-y"
                            onChange={(event) =>
                              setQuestions((current) =>
                                current.map((item) =>
                                  item.id === question.id
                                    ? { ...item, prompt: event.target.value }
                                    : item
                                )
                              )
                            }
                          />
                          <p className="text-right text-xs text-muted-foreground">
                            {question.prompt.length}/180 characters
                          </p>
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
                                        options: [],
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
                                Rating (1–5)
                              </SelectItem>
                              <SelectItem value="YES_NO">Yes or no</SelectItem>
                              <SelectItem value="SINGLE_CHOICE">
                                Choose one
                              </SelectItem>
                              <SelectItem value="MULTIPLE_CHOICE">
                                Choose multiple
                              </SelectItem>
                              <SelectItem value="SHORT_TEXT">
                                Short answer
                              </SelectItem>
                              <SelectItem value="LONG_TEXT">
                                Long answer
                              </SelectItem>
                            </SelectContent>
                          </Select>
                        </div>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          aria-label={`Remove question ${index + 1}`}
                          className="justify-self-start sm:mt-6 sm:justify-self-end"
                          onClick={() =>
                            setQuestions((current) =>
                              current.filter((item) => item.id !== question.id)
                            )
                          }
                        >
                          <Trash2 className="size-4" />
                        </Button>
                      </div>
                      {(question.response_type === "SINGLE_CHOICE" ||
                        question.response_type === "MULTIPLE_CHOICE") && (
                        <div className="space-y-1.5">
                          <Label
                            htmlFor={`organizer-feedback-options-${question.id}`}
                          >
                            Answer choices
                          </Label>
                          <p className="text-xs text-muted-foreground">
                            Enter 2–8 choices, one per line. Each choice can be
                            up to 120 characters.
                          </p>
                          <Textarea
                            id={`organizer-feedback-options-${question.id}`}
                            rows={4}
                            maxLength={967}
                            className="min-h-24 resize-y"
                            value={question.options.join("\n")}
                            onChange={(event) =>
                              setQuestions((current) =>
                                current.map((item) =>
                                  item.id === question.id
                                    ? {
                                        ...item,
                                        options: event.target.value
                                          .split("\n")
                                          .slice(0, 8),
                                      }
                                    : item
                                )
                              )
                            }
                          />
                        </div>
                      )}
                      <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-3">
                        <div>
                          <p className="text-sm font-medium">
                            Answer requirement
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {question.required
                              ? "Volunteers must answer this question."
                              : "Volunteers can skip this question."}
                          </p>
                        </div>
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
                      </div>
                    </div>
                  ))}
                </div>
                {questions.length < 5 && (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() =>
                      setQuestions((current) => [
                        ...current,
                        {
                          id: crypto.randomUUID(),
                          prompt: "",
                          response_type: "SHORT_TEXT",
                          required: true,
                          options: [],
                        },
                      ])
                    }
                  >
                    <Plus className="size-4" />
                    Add question
                  </Button>
                )}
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
                          question.options.some(
                            (option) => option.trim().length > 120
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
                          "Complete each question, use at least two unique choices, and keep each choice within 120 characters."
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
                  {context.event.feedback_questions?.length ?? 0} custom
                  questions configured
                </p>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    setQuestions(context.event.feedback_questions ?? [])
                    setEditingQuestions(true)
                  }}
                >
                  Edit questions
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      )}
      {feedbackAvailable ? (
        <Card id="event-feedback" className="scroll-mt-6">
          <CardHeader>
            <CardTitle>Volunteer feedback</CardTitle>
            <CardDescription>
              Feedback submitted by volunteers marked present at this event.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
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
            ) : feedbackSummaryQuery.data.data.total_responses > 0 ? (
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                {(
                  [
                    [
                      "Overall experience",
                      feedbackSummaryQuery.data.data.overall_rating,
                    ],
                    [
                      "Event organization",
                      feedbackSummaryQuery.data.data.organization_rating,
                    ],
                    [
                      "Activity relevance",
                      feedbackSummaryQuery.data.data.relevance_rating,
                    ],
                    [
                      "Feeling safe and supported",
                      feedbackSummaryQuery.data.data.safety_rating,
                    ],
                  ] as const
                ).map(([label, summary]) => {
                  const maxCount = Math.max(...summary.distribution, 1)
                  return (
                    <section
                      key={label}
                      className="min-w-0 rounded-lg border bg-muted/20 p-3"
                      aria-label={`${label} rating summary`}
                    >
                      <h3 className="truncate text-sm font-medium">{label}</h3>
                      <div className="mt-1 flex items-baseline gap-1">
                        <span className="text-2xl font-semibold tabular-nums">
                          {summary.average?.toFixed(1) ?? "—"}
                        </span>
                        <span className="text-sm text-muted-foreground">
                          / 5
                        </span>
                        <span className="ml-auto text-xs text-muted-foreground">
                          {feedbackSummaryQuery.data.data.total_responses}{" "}
                          responses
                        </span>
                      </div>
                      <TooltipProvider>
                        <div
                          role="group"
                          className="mt-8 grid h-16 grid-cols-5 items-end gap-2 border-b border-border px-1"
                          aria-label={`Rating distribution: ${summary.distribution.map((count, index) => `${index + 1} stars, ${count}`).join("; ")}`}
                        >
                          {summary.distribution.map((count, index) => (
                            <div
                              key={index}
                              className="flex h-full min-w-0 items-end justify-center"
                            >
                              <Tooltip>
                                <TooltipTrigger
                                  render={
                                    <div
                                      tabIndex={0}
                                      aria-label={`${index + 1} star${index === 0 ? "" : "s"}: ${count} response${count === 1 ? "" : "s"}`}
                                      className="flex h-full w-full cursor-help items-end justify-center outline-none focus-visible:ring-2 focus-visible:ring-ring"
                                    />
                                  }
                                >
                                  <div
                                    className={`w-3/5 max-w-8 rounded-t-sm ${count ? "bg-primary" : "bg-muted"}`}
                                    style={{
                                      height: `${count ? Math.max((count / maxCount) * 100, 12) : 4}%`,
                                    }}
                                  />
                                </TooltipTrigger>
                                <TooltipContent>
                                  {index + 1} star{index === 0 ? "" : "s"}:{" "}
                                  {count} response{count === 1 ? "" : "s"}
                                </TooltipContent>
                              </Tooltip>
                            </div>
                          ))}
                        </div>
                        <div className="grid grid-cols-5 gap-2 px-1">
                          {summary.distribution.map((_, index) => (
                            <span
                              key={index}
                              className="text-center text-[10px] text-muted-foreground tabular-nums"
                            >
                              {index + 1} star{index === 0 ? "" : "s"}
                            </span>
                          ))}
                        </div>
                      </TooltipProvider>
                    </section>
                  )
                })}
              </div>
            ) : (
              <p className="rounded-lg border bg-muted/20 p-3 text-sm text-muted-foreground">
                Rating summaries will appear after volunteers submit feedback.
              </p>
            )}
            <div className="space-y-3 rounded-lg border p-3">
              <div className="flex items-center gap-2 text-sm font-medium">
                <Filter
                  className="size-4 text-muted-foreground"
                  aria-hidden="true"
                />
                Find responses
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
                    {[5, 4, 3, 2, 1].map((rating) => (
                      <SelectItem key={rating} value={String(rating)}>
                        {rating} stars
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
                  <SelectTrigger className="w-full">
                    <SelectValue placeholder="Sort responses" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="newest">Newest first</SelectItem>
                    <SelectItem value="oldest">Oldest first</SelectItem>
                    <SelectItem value="highest_rating">
                      Highest rated
                    </SelectItem>
                    <SelectItem value="lowest_rating">Lowest rated</SelectItem>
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
                <p className="text-sm text-muted-foreground">
                  {feedbackQuery.data.meta.total_items} response
                  {feedbackQuery.data.meta.total_items === 1 ? "" : "s"}
                  {hasActiveFeedbackFilters ? " match these filters" : ""}
                </p>
                <Accordion className="divide-y rounded-lg border">
                  {feedbackQuery.data.data.map((feedback) => (
                    <AccordionItem
                      key={feedback.id}
                      value={feedback.id}
                      className="border-0 px-3"
                    >
                      <AccordionTrigger className="gap-3 hover:no-underline">
                        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-2">
                          <Avatar className="size-9 shrink-0">
                            <AvatarFallback>
                              {feedback.volunteer_name
                                .split(/\s+/)
                                .slice(0, 2)
                                .map((part) => part[0])
                                .join("")
                                .toUpperCase()}
                            </AvatarFallback>
                          </Avatar>
                          <span className="min-w-0 flex-1 truncate font-medium">
                            {feedback.volunteer_name}
                          </span>
                          <span
                            className="flex items-center gap-1 text-sm tabular-nums"
                            aria-label={`Overall rating ${feedback.overall_rating ?? "not rated"} out of 5`}
                          >
                            {Array.from({ length: 5 }, (_, index) => (
                              <Star
                                key={index}
                                aria-hidden="true"
                                className={`size-3.5 ${feedback.overall_rating !== null && index < feedback.overall_rating ? "fill-current text-primary" : "text-muted-foreground/40"}`}
                              />
                            ))}
                            {feedback.overall_rating != null ? (
                              <span className="ml-1">
                                {feedback.overall_rating}/5
                              </span>
                            ) : null}
                          </span>
                          {feedback.content && (
                            <Badge variant="outline" className="gap-1">
                              <MessageSquareText className="size-3" />
                              Comment
                            </Badge>
                          )}
                          <time
                            className="text-xs font-normal text-muted-foreground"
                            dateTime={feedback.submitted_at}
                          >
                            {formatDate(feedback.submitted_at)}
                          </time>
                        </div>
                      </AccordionTrigger>
                      <AccordionContent>
                        <div className="space-y-3 pb-2">
                          <div className="grid gap-2 sm:grid-cols-2">
                            {(
                              [
                                ["Overall experience", feedback.overall_rating],
                                [
                                  "Event organization",
                                  feedback.organization_rating,
                                ],
                                [
                                  "Activity relevance",
                                  feedback.relevance_rating,
                                ],
                                [
                                  "Feeling safe and supported",
                                  feedback.safety_rating,
                                ],
                              ] as const
                            ).map(([label, rating]) => (
                              <div
                                key={label}
                                className="flex items-center justify-between gap-3 rounded-md bg-muted/40 px-3 py-2"
                              >
                                <span className="text-sm text-muted-foreground">
                                  {label}
                                </span>
                                <span
                                  className="flex shrink-0 items-center gap-1"
                                  aria-label={`${rating ?? "Not rated"} out of 5`}
                                >
                                  {Array.from({ length: 5 }, (_, index) => (
                                    <Star
                                      key={index}
                                      aria-hidden="true"
                                      className={`size-3.5 ${rating !== null && index < rating ? "fill-current text-primary" : "text-muted-foreground/40"}`}
                                    />
                                  ))}
                                  {rating != null ? (
                                    <span className="ml-1 text-xs font-medium">
                                      {rating}/5
                                    </span>
                                  ) : null}
                                </span>
                              </div>
                            ))}
                          </div>
                          {context.event.feedback_questions?.length ? (
                            <div className="grid gap-2 sm:grid-cols-2">
                              {context.event.feedback_questions.map(
                                (question) => {
                                  const answer =
                                    feedback.custom_answers?.[question.id]
                                  return (
                                    <div
                                      key={question.id}
                                      className="min-w-0 rounded-md border p-3"
                                    >
                                      <p className="text-xs [overflow-wrap:anywhere] text-muted-foreground">
                                        {question.prompt}
                                      </p>
                                      <p className="mt-1 text-sm font-medium [overflow-wrap:anywhere] whitespace-pre-wrap">
                                        {Array.isArray(answer)
                                          ? answer.join(", ")
                                          : typeof answer === "boolean"
                                            ? answer
                                              ? "Yes"
                                              : "No"
                                            : answer === undefined
                                              ? "No answer"
                                              : question.response_type ===
                                                  "RATING"
                                                ? `${String(answer)}/5`
                                                : String(answer)}
                                      </p>
                                    </div>
                                  )
                                }
                              )}
                            </div>
                          ) : null}
                          {feedback.content ? (
                            <div className="rounded-md border bg-background p-3">
                              <p className="text-xs font-medium text-muted-foreground">
                                Volunteer comment
                              </p>
                              <p className="mt-1 text-sm [overflow-wrap:anywhere] whitespace-pre-wrap">
                                {feedback.content}
                              </p>
                            </div>
                          ) : (
                            <p className="text-xs text-muted-foreground">
                              No additional comment.
                            </p>
                          )}
                        </div>
                      </AccordionContent>
                    </AccordionItem>
                  ))}
                </Accordion>
                <DataTablePagination
                  page={feedbackQuery.data.meta.page}
                  pageSize={feedbackQuery.data.meta.page_size}
                  totalItems={feedbackQuery.data.meta.total_items}
                  onPageChange={setFeedbackPage}
                />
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
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Volunteer feedback</CardTitle>
            <CardDescription>
              Feedback will appear after the event is completed and volunteers
              have submitted their responses.
            </CardDescription>
          </CardHeader>
        </Card>
      )}
    </TabsContent>
  )
}
