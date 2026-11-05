"use client"

import Link from "next/link"
import { useMemo, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  CheckCircle2,
  Eye,
  MessageSquareText,
  Send,
  Star,
  Trash2,
} from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import { QueryState } from "@/features/management/components/workflow-ui"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { deleteMyFeedbackSubmission, submitFeedback } from "../api"
import {
  feedbackKeys,
  useFeedbackForm,
  useMyFeedbackSubmissions,
} from "../hooks"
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
  const cache = useQueryClient()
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
    onSuccess: async () => {
      setSubmitted(true)
      toast.success("Thank you. Your feedback has been submitted.")
      await cache.invalidateQueries({ queryKey: feedbackKeys })
    },
    onError: (error) => toast.error(error.message),
  })

  function validate() {
    const nextErrors: Record<string, string> = {}
    const payload: FeedbackAnswerInput[] = []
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
      }
      payload.push(
        question.question_type === "RATING"
          ? { question_id: question.id, rating_value: Number(value) }
          : { question_id: question.id, text_value: String(value).trim() }
      )
    }
    setErrors(nextErrors)
    return Object.keys(nextErrors).length ? null : payload
  }

  if (submitted)
    return (
      <section className="mt-8 space-y-4 border-y py-10 text-center">
        <CheckCircle2
          className="mx-auto size-10 text-primary-button"
          aria-hidden="true"
        />
        <div>
          <h2 className="text-lg font-semibold">Feedback submitted</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Thank you for helping improve VMIS. Your feedback now appears below.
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
    )

  return (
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

function FeedbackHistory() {
  const [page, setPage] = useState(1)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)
  const cache = useQueryClient()
  const permissions = usePermissions()
  const canDelete = permissions.can("feedback.delete_own")
  const list = useMyFeedbackSubmissions(page)
  const remove = useMutation({
    mutationFn: () => deleteMyFeedbackSubmission(deletingId!),
    onSuccess: async () => {
      toast.success("Your feedback was deleted.")
      setDeleting(false)
      setDeletingId(null)
      await cache.invalidateQueries({ queryKey: feedbackKeys })
    },
    onError: (error) => toast.error(error.message),
  })
  return (
    <section className="mt-12" aria-labelledby="my-feedback-title">
      <div>
        <h2 id="my-feedback-title" className="text-lg font-semibold">
          Your feedback
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          A record of the feedback you have shared with VMIS.
        </p>
      </div>
      {list.isPending ? (
        <div className="mt-7 space-y-3">
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
        </div>
      ) : list.isError ? (
        <div className="mt-6">
          <QueryState error={list.error} retry={() => void list.refetch()} />
        </div>
      ) : list.data.data.length ? (
        <div className="mt-7">
          <div className="overflow-x-auto rounded-lg border">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-24">Sl. No.</TableHead>
                  <TableHead>Overall rating</TableHead>
                  <TableHead>Shared</TableHead>
                  <TableHead className="w-20 text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {list.data.data.map((item, itemIndex) => (
                  <TableRow key={item.id}>
                    <TableCell className="font-medium tabular-nums">
                      {(list.data.meta.page - 1) * list.data.meta.page_size +
                        itemIndex +
                        1}
                    </TableCell>
                    <TableCell className="whitespace-nowrap">
                      {item.overall_rating !== null
                        ? `${item.overall_rating} out of 5`
                        : "—"}
                    </TableCell>
                    <TableCell className="whitespace-nowrap">
                      {formatDate(item.submitted_at)}
                    </TableCell>
                    <TableCell>
                      <div className="flex justify-end gap-1">
                        <Button
                          nativeButton={false}
                          render={
                            <Link href={`/dashboard/feedback/${item.id}`} />
                          }
                          variant="ghost"
                          size="icon-sm"
                          aria-label={`View feedback shared ${formatDate(item.submitted_at)}`}
                          title="View feedback"
                        >
                          <Eye className="size-4" />
                        </Button>
                        {canDelete && (
                          <Button
                            variant="ghost"
                            size="icon-sm"
                            className="text-destructive"
                            aria-label={`Delete feedback shared ${formatDate(item.submitted_at)}`}
                            title="Delete feedback"
                            onClick={() => {
                              setDeletingId(item.id)
                              setDeleting(true)
                            }}
                          >
                            <Trash2 className="size-4" />
                          </Button>
                        )}
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <DataTablePagination
            page={list.data.meta.page}
            pageSize={list.data.meta.page_size}
            totalItems={list.data.meta.total_items}
            onPageChange={setPage}
          />
        </div>
      ) : (
        <div className="mt-7">
          <p className="py-12 text-center text-sm text-muted-foreground">
            You have not submitted feedback yet.
          </p>
        </div>
      )}
      <AlertDialog open={canDelete && deleting} onOpenChange={setDeleting}>
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Delete your feedback?</AlertDialogTitle>
            <AlertDialogDescription>
              This permanently removes this submission and all of its answers.
              This action cannot be undone.
            </AlertDialogDescription>
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={remove.isPending}
                onClick={() => setDeleting(false)}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={remove.isPending}
                onClick={() => remove.mutate()}
              >
                {remove.isPending ? "Deleting..." : "Delete feedback"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </section>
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
  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
      <PageTitle icon={MessageSquareText}>Feedback</PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        Tell us about your overall VMIS experience.
      </p>
      <FeedbackFormContent key={formQuery.data.id} form={formQuery.data} />
      <FeedbackHistory />
    </main>
  )
}
