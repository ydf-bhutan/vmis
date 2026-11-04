"use client"

import { useMemo, useState } from "react"
import { useMutation } from "@tanstack/react-query"
import { CheckCircle2, MessageSquareText, Send, Star } from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { QueryState } from "@/features/management/components/workflow-ui"
import { submitFeedback } from "../api"
import { useFeedbackForm } from "../hooks"
import type {
  FeedbackAnswerInput,
  FeedbackForm,
  FeedbackQuestion,
} from "../types"

type AnswerState = Record<string, number | string | undefined>

function writtenFeedbackError(value: string): string | null {
  const trimmed = value.trim()
  if (!trimmed) return "Written feedback is required."
  if (trimmed.length > 1000)
    return "Written feedback must be 1,000 characters or fewer."
  if (!/\p{L}/u.test(trimmed)) return "Use words, not only numbers or symbols."
  if (/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/u.test(trimmed))
    return "Remove unsupported control characters."
  return null
}

function FormSkeleton() {
  return (
    <div className="mt-7 space-y-6" aria-label="Loading feedback form">
      {[1, 2, 3, 4].map((item) => (
        <div key={item} className="space-y-3 border-b pb-6">
          <Skeleton className="h-5 w-3/4" />
          <Skeleton className="h-10 w-full max-w-xl" />
        </div>
      ))}
    </div>
  )
}

function RatingQuestion({
  question,
  value,
  disabled,
  onChange,
}: {
  question: FeedbackQuestion
  value?: number
  disabled: boolean
  onChange: (value: number) => void
}) {
  return (
    <RadioGroup
      value={value ? String(value) : ""}
      onValueChange={(next) => onChange(Number(next))}
      className="flex w-fit max-w-full gap-1 sm:gap-2"
      aria-label={question.prompt}
      disabled={disabled}
    >
      {[1, 2, 3, 4, 5].map((rating) => {
        const active = rating <= (value ?? 0)
        return (
          <Label
            key={rating}
            className="group flex size-12 cursor-pointer flex-col items-center justify-center gap-0.5 rounded-lg transition-colors hover:bg-muted/40 has-focus-visible:ring-3 has-focus-visible:ring-ring/50 sm:size-14"
          >
            <RadioGroupItem
              value={String(rating)}
              className="sr-only"
              aria-label={`${rating} ${rating === 1 ? "star" : "stars"}`}
            />
            <Star
              className={`size-7 transition-all duration-150 sm:size-8 ${
                active
                  ? "scale-105 fill-primary-button text-primary-button drop-shadow-[0_0_6px_currentColor]"
                  : "text-muted-foreground/45"
              }`}
              aria-hidden="true"
            />
            <span
              aria-hidden="true"
              className={`text-[11px] font-medium ${
                active ? "text-primary-button" : "text-muted-foreground"
              }`}
            >
              {rating}
            </span>
          </Label>
        )
      })}
    </RadioGroup>
  )
}

function FeedbackFormContent({ form }: { form: FeedbackForm }) {
  const [answers, setAnswers] = useState<AnswerState>({})
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [submitted, setSubmitted] = useState(false)
  const [requestId, setRequestId] = useState(() => crypto.randomUUID())

  const questions = useMemo(
    () => [...form.questions].sort((a, b) => a.position - b.position),
    [form.questions]
  )
  const mutation = useMutation({
    mutationFn: (payload: FeedbackAnswerInput[]) =>
      submitFeedback({
        form_version_id: form.id,
        request_id: requestId,
        answers: payload,
      }),
    onSuccess: () => {
      setSubmitted(true)
      toast.success("Thank you. Your feedback has been submitted.")
    },
    onError: (error) => toast.error(error.message),
  })

  function validate() {
    const nextErrors: Record<string, string> = {}
    const payload: FeedbackAnswerInput[] = []
    let writtenAnswerCount = 0
    for (const question of questions) {
      const value = answers[question.id]
      const missing =
        value === undefined ||
        value === "" ||
        (typeof value === "string" && !value.trim())
      if (question.is_required && missing) {
        nextErrors[question.id] = "This question is required."
        continue
      }
      if (missing) continue
      if (question.question_type === "TEXT") {
        const validationError = writtenFeedbackError(String(value))
        if (validationError) {
          nextErrors[question.id] = validationError
          continue
        }
        writtenAnswerCount += 1
      }
      payload.push(
        question.question_type === "RATING"
          ? { question_id: question.id, rating_value: Number(value) }
          : { question_id: question.id, text_value: String(value).trim() }
      )
    }
    const firstWrittenQuestion = questions.find(
      (question) => question.question_type === "TEXT"
    )
    if (firstWrittenQuestion && writtenAnswerCount === 0) {
      nextErrors[firstWrittenQuestion.id] ??=
        "Provide at least one written feedback response."
    }
    setErrors(nextErrors)
    return Object.keys(nextErrors).length ? null : payload
  }

  if (submitted)
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <PageTitle icon={MessageSquareText}>Feedback</PageTitle>
        <section className="mt-8 space-y-4 border-t pt-8 text-center">
          <CheckCircle2
            className="mx-auto size-10 text-primary-button"
            aria-hidden="true"
          />
          <div>
            <h2 className="text-lg font-semibold">Feedback submitted</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Thank you for helping improve VMIS. You may submit feedback again
              whenever you have a new experience to share.
            </p>
          </div>
          <Button
            variant="outline"
            onClick={() => {
              setAnswers({})
              setSubmitted(false)
              setRequestId(crypto.randomUUID())
            }}
          >
            Submit more feedback
          </Button>
        </section>
      </main>
    )

  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
      <PageTitle icon={MessageSquareText}>Feedback</PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        Tell us about your overall VMIS experience.
      </p>
      <form
        className="mt-7 space-y-8"
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          const payload = validate()
          if (payload) mutation.mutate(payload)
        }}
      >
        {questions.map((question, index) => (
          <fieldset key={question.id} className="space-y-3">
            <legend className="text-sm leading-6 font-semibold">
              {index + 1}. {question.prompt}
              {question.is_required && <span aria-hidden="true"> *</span>}
            </legend>
            {question.question_type === "RATING" ? (
              <RatingQuestion
                question={question}
                value={answers[question.id] as number | undefined}
                disabled={mutation.isPending}
                onChange={(value) => {
                  setAnswers((current) => ({
                    ...current,
                    [question.id]: value,
                  }))
                  setErrors((current) => ({ ...current, [question.id]: "" }))
                }}
              />
            ) : (
              <div className="space-y-1.5">
                <Textarea
                  value={(answers[question.id] as string | undefined) ?? ""}
                  maxLength={Math.min(question.text_limit ?? 1000, 1000)}
                  rows={4}
                  disabled={mutation.isPending}
                  aria-label={question.prompt}
                  aria-invalid={Boolean(errors[question.id])}
                  onChange={(event) => {
                    setAnswers((current) => ({
                      ...current,
                      [question.id]: event.target.value,
                    }))
                    setErrors((current) => ({
                      ...current,
                      [question.id]: "",
                    }))
                  }}
                />
                <p className="text-right text-xs text-muted-foreground">
                  {String(answers[question.id] ?? "").length}/
                  {Math.min(question.text_limit ?? 1000, 1000)} characters
                </p>
              </div>
            )}
            {errors[question.id] && (
              <p role="alert" className="text-sm text-destructive">
                {errors[question.id]}
              </p>
            )}
          </fieldset>
        ))}
        {mutation.isError && (
          <p role="alert" className="text-sm text-destructive">
            {mutation.error.message}
          </p>
        )}
        <div className="flex justify-end">
          <Button type="submit" disabled={mutation.isPending}>
            <Send className="size-4" />
            {mutation.isPending ? "Submitting..." : "Submit feedback"}
          </Button>
        </div>
      </form>
    </main>
  )
}

export function UserFeedbackPage() {
  const formQuery = useFeedbackForm()
  if (formQuery.isPending)
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <PageTitle icon={MessageSquareText}>Feedback</PageTitle>
        <Skeleton className="mt-2 h-4 w-2/3" />
        <FormSkeleton />
      </main>
    )
  if (formQuery.isError)
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <PageTitle icon={MessageSquareText}>Feedback</PageTitle>
        <div className="mt-6">
          <QueryState
            error={formQuery.error}
            retry={() => void formQuery.refetch()}
          />
        </div>
      </main>
    )
  return <FeedbackFormContent key={formQuery.data.id} form={formQuery.data} />
}
