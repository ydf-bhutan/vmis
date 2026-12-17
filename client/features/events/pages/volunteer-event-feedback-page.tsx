"use client"

import Link from "next/link"
import { useEffect, useRef, useState, type FormEvent } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, CheckCircle2, MessageSquareText, Send } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { FeedbackNumericScale } from "@/features/feedback/components/feedback-numeric-scale"
import { FeedbackResponseQuestion } from "@/features/feedback/components/feedback-response-question"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  eventKeys,
  submitEventFeedback,
  type VolunteerEventDetail,
} from "../api/events-api"
import { useVolunteerEventDetail } from "../hooks/use-events"
import {
  canSubmitEventFeedback,
  EVENT_FEEDBACK_WORD_LIMITS,
  feedbackWordCount,
} from "../lib/event-feedback"
import { formatEventDate } from "../lib/event-time"

function hasFeedbackAnswer(value: unknown) {
  if (typeof value === "string") return Boolean(value.trim())
  if (Array.isArray(value)) return value.length > 0
  return value !== undefined && value !== null
}

function formatAnswer(answer: unknown, ratingMax: number | null | undefined) {
  if (Array.isArray(answer)) return answer.join(", ")
  if (typeof answer === "boolean") return answer ? "Yes" : "No"
  if (!hasFeedbackAnswer(answer)) return "No answer"
  if (typeof answer === "number" && ratingMax) return `${answer} / ${ratingMax}`
  return String(answer)
}

export function VolunteerEventFeedbackPage({ eventId }: { eventId: string }) {
  const access = usePermissions()
  const user = useCurrentUser()
  const query = useVolunteerEventDetail(eventId)
  const queryClient = useQueryClient()
  const [feedbackValue, setFeedbackDraft] = useState("")
  const [customFeedbackAnswers, setCustomFeedbackAnswers] = useState<
    Record<string, unknown>
  >({})
  const confirmationRef = useRef<HTMLHeadingElement>(null)
  const event = query.data
  const feedbackMutation = useMutation({
    mutationFn: (submission: Parameters<typeof submitEventFeedback>[1]) =>
      submitEventFeedback(eventId, submission),
    onSuccess: (response) => {
      const ownerId = user.data?.id ?? "signed-out"
      const key = eventKeys.volunteerDetail(eventId, ownerId)
      queryClient.setQueryData<VolunteerEventDetail>(key, (previous) =>
        previous ? { ...previous, current_user_feedback: response } : previous
      )
      void queryClient.invalidateQueries({
        queryKey: eventKeys.myFeedback(ownerId, 1).slice(0, -1),
      })
      void queryClient.invalidateQueries({
        queryKey: eventKeys
          .myParticipationFeed(ownerId, "ALL", "")
          .slice(0, -2),
      })
    },
  })
  const submitted = event?.current_user_feedback
  useEffect(() => {
    if (submitted && feedbackMutation.isSuccess)
      confirmationRef.current?.focus()
  }, [submitted, feedbackMutation.isSuccess])

  const feedbackQuestions = event?.feedback_questions ?? []
  const requiredFeedbackQuestions = feedbackQuestions.filter(
    (question) => question.required
  )
  const answeredRequiredFeedbackCount = requiredFeedbackQuestions.filter(
    (question) => hasFeedbackAnswer(customFeedbackAnswers[question.id])
  ).length

  function saveFeedback(formEvent: FormEvent<HTMLFormElement>) {
    formEvent.preventDefault()
    if (
      !event ||
      submitted ||
      feedbackMutation.isPending ||
      !access.can("registrations.create") ||
      !canSubmitEventFeedback(event) ||
      answeredRequiredFeedbackCount < requiredFeedbackQuestions.length
    )
      return
    feedbackMutation.mutate({
      content: feedbackValue.trim() || null,
      custom_answers: Object.fromEntries(
        Object.entries(customFeedbackAnswers).filter(([, answer]) =>
          hasFeedbackAnswer(answer)
        )
      ),
    })
  }

  return (
    <section
      aria-labelledby="participation-feedback-title"
      className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8"
    >
      <Link
        href={`/dashboard/volunteer-events/${encodeURIComponent(eventId)}`}
        className={buttonVariants({
          variant: "outline",
          className: "mb-4",
        })}
      >
        <ArrowLeft aria-hidden="true" />
        Back to event
      </Link>
      <header>
        <PageTitle
          id="participation-feedback-title"
          icon={MessageSquareText}
          className="scroll-mt-20"
          ref={confirmationRef}
          tabIndex={-1}
        >
          {submitted ? "Your submitted feedback" : "Event feedback"}
        </PageTitle>
        {event && (
          <p className="mt-1 text-sm wrap-anywhere text-muted-foreground">
            {submitted
              ? event.title
              : `Tell us about your experience at ${event.title}.`}
          </p>
        )}
      </header>
      {query.isPending || access.isLoading ? (
        <div
          role="status"
          aria-label="Loading event feedback"
          className="mt-7 space-y-4"
        >
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-36 w-full" />
        </div>
      ) : query.isError || !event ? (
        <Card className="mt-7">
          <CardContent className="space-y-3">
            <p role="alert" className="text-sm">
              Event feedback could not be loaded.
            </p>
            <Button variant="outline" onClick={() => void query.refetch()}>
              Try again
            </Button>
          </CardContent>
        </Card>
      ) : submitted ? (
        <>
          <Card className="mt-7">
            <CardContent className="space-y-4 px-5 py-6 text-center sm:px-6">
              <CheckCircle2
                className="mx-auto size-10 text-primary-button"
                aria-hidden="true"
              />
              <div>
                <h2 className="text-lg font-semibold">Feedback submitted</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Thank you for sharing your experience. Your answers are shown
                  below.
                </p>
              </div>
            </CardContent>
          </Card>
          <Card className="mt-5">
            <CardContent className="space-y-4">
              <p className="text-sm text-muted-foreground">
                Submitted on{" "}
                {formatEventDate(submitted.submitted_at, event.timezone_name)}.
                Your response is visible to event administrators.
              </p>
              <dl className="divide-y">
                {feedbackQuestions.map((question) => (
                  <div key={question.id} className="space-y-1 py-3">
                    <dt className="text-sm font-medium">{question.prompt}</dt>
                    <dd className="text-sm wrap-anywhere whitespace-pre-wrap text-muted-foreground">
                      {formatAnswer(
                        submitted.custom_answers?.[question.id],
                        question.rating_max
                      )}
                    </dd>
                  </div>
                ))}
                {submitted.content && (
                  <div className="space-y-1 py-3">
                    <dt className="text-sm font-medium">Additional comment</dt>
                    <dd className="text-sm wrap-anywhere whitespace-pre-wrap text-muted-foreground">
                      {submitted.content}
                    </dd>
                  </div>
                )}
              </dl>
            </CardContent>
          </Card>
        </>
      ) : !access.can("registrations.create") ||
        !canSubmitEventFeedback(event) ? (
        <Card className="mt-7">
          <CardContent>
            <p className="text-sm text-muted-foreground">
              Feedback opens after the event is complete and your attendance is
              confirmed.
            </p>
          </CardContent>
        </Card>
      ) : (
        <form className="mt-7 space-y-4 sm:space-y-5" onSubmit={saveFeedback}>
          {feedbackQuestions.map((question, index) => {
            const value = customFeedbackAnswers[question.id]
            return (
              <FeedbackResponseQuestion
                key={question.id}
                index={index}
                prompt={question.prompt}
                promptId={`event-feedback-question-${question.id}`}
                required={question.required}
                disabled={feedbackMutation.isPending}
              >
                {question.response_type === "RATING" ? (
                  <FeedbackNumericScale
                    label={question.prompt}
                    max={question.rating_max}
                    value={typeof value === "number" ? value : undefined}
                    disabled={feedbackMutation.isPending}
                    onChange={(rating) =>
                      setCustomFeedbackAnswers((current) => ({
                        ...current,
                        [question.id]: rating,
                      }))
                    }
                  />
                ) : question.response_type === "YES_NO" ? (
                  <RadioGroup
                    aria-label={question.prompt}
                    value={typeof value === "boolean" ? String(value) : ""}
                    onValueChange={(choice) =>
                      setCustomFeedbackAnswers((current) => ({
                        ...current,
                        [question.id]: choice === "true",
                      }))
                    }
                    className="flex flex-wrap gap-x-4 gap-y-2"
                  >
                    {[true, false].map((choice) => (
                      <label
                        key={String(choice)}
                        className="inline-flex items-center gap-2 text-sm"
                      >
                        <RadioGroupItem value={String(choice)} />
                        {choice ? "Yes" : "No"}
                      </label>
                    ))}
                  </RadioGroup>
                ) : question.response_type === "SINGLE_CHOICE" ? (
                  <RadioGroup
                    aria-label={question.prompt}
                    value={typeof value === "string" ? value : ""}
                    onValueChange={(choice) =>
                      setCustomFeedbackAnswers((current) => ({
                        ...current,
                        [question.id]: choice,
                      }))
                    }
                    className="grid min-w-0 gap-2"
                  >
                    {question.options.map((option) => (
                      <label
                        key={option}
                        className="flex min-w-0 items-center gap-3 rounded-md px-2 py-2 text-sm [overflow-wrap:anywhere] hover:bg-muted/40"
                      >
                        <RadioGroupItem value={option} className="mt-0.5" />
                        <span className="min-w-0">{option}</span>
                      </label>
                    ))}
                  </RadioGroup>
                ) : question.response_type === "MULTIPLE_CHOICE" ? (
                  <div className="grid min-w-0 gap-2">
                    {question.options.map((option) => {
                      const selected =
                        Array.isArray(value) && value.includes(option)
                      return (
                        <label
                          key={option}
                          className="flex min-w-0 items-center gap-3 rounded-md px-2 py-2 text-sm hover:bg-muted/40"
                        >
                          <Checkbox
                            className="mt-0.5 shrink-0"
                            checked={selected}
                            onCheckedChange={(checked) =>
                              setCustomFeedbackAnswers((current) => {
                                const previous = Array.isArray(
                                  current[question.id]
                                )
                                  ? (current[question.id] as string[])
                                  : []
                                return {
                                  ...current,
                                  [question.id]:
                                    checked === true
                                      ? [...previous, option]
                                      : previous.filter(
                                          (item) => item !== option
                                        ),
                                }
                              })
                            }
                          />
                          <span className="min-w-0 [overflow-wrap:anywhere] break-words">
                            {option}
                          </span>
                        </label>
                      )
                    })}
                  </div>
                ) : question.response_type === "SHORT_TEXT" ? (
                  <div className="space-y-1">
                    <Input
                      value={typeof value === "string" ? value : ""}
                      maxLength={8000}
                      placeholder="Write your response"
                      aria-labelledby={`event-feedback-question-${question.id}`}
                      onChange={(change) => {
                        if (
                          feedbackWordCount(change.target.value) <=
                          EVENT_FEEDBACK_WORD_LIMITS.shortAnswer
                        ) {
                          setCustomFeedbackAnswers((current) => ({
                            ...current,
                            [question.id]: change.target.value,
                          }))
                        }
                      }}
                    />
                    <p className="text-right text-xs text-muted-foreground">
                      Word count:{" "}
                      {feedbackWordCount(
                        typeof value === "string" ? value : ""
                      )}{" "}
                      / {EVENT_FEEDBACK_WORD_LIMITS.shortAnswer} words
                    </p>
                  </div>
                ) : (
                  <div className="space-y-1.5">
                    <Textarea
                      value={typeof value === "string" ? value : ""}
                      maxLength={30000}
                      rows={4}
                      className="bg-background"
                      placeholder="Write your response"
                      aria-labelledby={`event-feedback-question-${question.id}`}
                      onChange={(change) => {
                        if (
                          feedbackWordCount(change.target.value) <=
                          EVENT_FEEDBACK_WORD_LIMITS.paragraphAnswer
                        ) {
                          setCustomFeedbackAnswers((current) => ({
                            ...current,
                            [question.id]: change.target.value,
                          }))
                        }
                      }}
                    />
                    <p className="text-right text-xs text-muted-foreground">
                      Word count:{" "}
                      {feedbackWordCount(
                        typeof value === "string" ? value : ""
                      )}{" "}
                      / {EVENT_FEEDBACK_WORD_LIMITS.paragraphAnswer} words
                    </p>
                  </div>
                )}
              </FeedbackResponseQuestion>
            )
          })}
          <Card>
            <CardContent className="space-y-1.5 px-5 py-1 sm:px-6 sm:py-2">
              <Label htmlFor="volunteer-event-feedback">
                Additional comment{" "}
                <span className="text-muted-foreground">(optional)</span>
              </Label>
              <Textarea
                id="volunteer-event-feedback"
                value={feedbackValue}
                disabled={feedbackMutation.isPending}
                maxLength={30000}
                rows={4}
                className="bg-background"
                placeholder="Write your response"
                onChange={(change) => {
                  if (
                    feedbackWordCount(change.target.value) <=
                    EVENT_FEEDBACK_WORD_LIMITS.additionalComment
                  ) {
                    setFeedbackDraft(change.target.value)
                  }
                }}
              />
              <p className="text-right text-xs text-muted-foreground">
                {feedbackWordCount(feedbackValue)} /{" "}
                {EVENT_FEEDBACK_WORD_LIMITS.additionalComment} words
              </p>
            </CardContent>
          </Card>
          <p className="text-sm text-muted-foreground">
            Event administrators can see your response. You can’t edit it after
            submission.
          </p>
          <div className="flex flex-wrap justify-end gap-3 pt-2">
            {feedbackMutation.isError && (
              <p role="alert" className="w-full text-sm text-destructive">
                {feedbackMutation.error.message}
              </p>
            )}
            <Button
              type="submit"
              loading={feedbackMutation.isPending}
              disabled={
                answeredRequiredFeedbackCount < requiredFeedbackQuestions.length
              }
            >
              <Send className="size-4" aria-hidden="true" />
              Submit feedback
            </Button>
          </div>
        </form>
      )}
    </section>
  )
}
