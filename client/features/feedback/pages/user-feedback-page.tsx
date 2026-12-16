"use client"
import {
  BulkSelectionCell,
  BulkSelectionHead,
  CatalogBulkActions,
  CatalogBulkProvider,
} from "@/features/catalog-management/components/catalog-bulk-actions"
import { ListToolbar } from "@/components/list-toolbar"

import Link from "next/link"
import { useEffect, useMemo, useState } from "react"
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
import { EmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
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
  TableFrame,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import { QueryState } from "@/features/management/components/workflow-ui"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"
import { FeedbackFaceRating } from "../components/feedback-face-rating"
import { deleteMyFeedbackSubmission } from "../api"
import {
  feedbackKeys,
  useFeedbackForm,
  useMyFeedbackSubmissions,
  useSubmitFeedback,
} from "../hooks"
import type {
  FeedbackAnswerInput,
  FeedbackForm,
  FeedbackHandoff,
  FeedbackQuestion,
} from "../types"

type AnswerState = Record<string, number | string | string[] | undefined>

function writtenFeedbackError(value: string): string | null {
  const trimmed = value.trim()
  if (!trimmed) return "Written feedback is required."
  if (trimmed.length > 1000)
    return "Written feedback must be 1,000 characters or fewer."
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
  const min =
    question.question_type === "LINEAR_SCALE" ? (question.scale_min ?? 1) : 1
  const max =
    question.question_type === "LINEAR_SCALE" ? (question.scale_max ?? 5) : 5
  const isRating = question.question_type === "RATING"
  if (isRating && question.rating_style === "FACES")
    return (
      <div className="max-w-sm">
        <FeedbackFaceRating
          label={question.prompt}
          rating={value}
          disabled={disabled}
          onChange={onChange}
        />
      </div>
    )

  return (
    <div className={isRating ? "w-full" : "w-full max-w-xl"}>
      <RadioGroup
        value={value !== undefined ? String(value) : ""}
        onValueChange={(next) => onChange(Number(next))}
        className={
          isRating
            ? "flex w-fit max-w-full flex-wrap gap-1 sm:gap-2"
            : "grid w-full grid-cols-[repeat(auto-fit,minmax(2.5rem,1fr))] gap-2"
        }
        aria-label={question.prompt}
        disabled={disabled}
      >
        {Array.from({ length: max - min + 1 }, (_, index) => index + min).map(
          (rating) => (
            <Label
              key={rating}
              className={
                isRating
                  ? "flex size-11 cursor-pointer items-center justify-center rounded-md has-[[data-disabled]]:cursor-not-allowed has-[[data-disabled]]:opacity-50"
                  : "flex min-h-12 min-w-0 cursor-pointer flex-col items-center justify-center gap-2 text-sm font-normal text-muted-foreground has-[[data-checked]]:font-medium has-[[data-checked]]:text-foreground has-[[data-disabled]]:cursor-not-allowed has-[[data-disabled]]:opacity-50"
              }
            >
              {isRating ? (
                <>
                  <RadioGroupItem
                    value={String(rating)}
                    aria-label={`${rating} out of ${max}`}
                    className="peer sr-only"
                  />
                  <Star
                    aria-hidden="true"
                    className={`size-7 rounded-sm peer-focus-visible:ring-2 peer-focus-visible:ring-ring peer-focus-visible:ring-offset-2 ${rating <= (value ?? 0) ? "fill-primary-button text-primary-button" : "text-muted-foreground"}`}
                  />
                </>
              ) : (
                <>
                  <span aria-hidden="true">{rating}</span>
                  <RadioGroupItem
                    value={String(rating)}
                    aria-label={`${rating} out of ${max}`}
                  />
                </>
              )}
            </Label>
          )
        )}
      </RadioGroup>
      {!isRating && (question.scale_min_label || question.scale_max_label) && (
        <div className="mt-2 flex justify-between gap-4 text-xs text-muted-foreground">
          <span className="min-w-0 break-words">
            {question.scale_min_label}
          </span>
          <span className="min-w-0 text-right break-words">
            {question.scale_max_label}
          </span>
        </div>
      )}
    </div>
  )
}

function FeedbackFormContent({
  form,
  handoff,
  reloadForm,
}: {
  form: FeedbackForm
  handoff?: FeedbackHandoff
  reloadForm: () => Promise<boolean>
}) {
  const [answers, setAnswers] = useState<AnswerState>(() => {
    if (!handoff?.answer || handoff.formId !== form.id || handoff.reviewLatest)
      return {}
    return { [handoff.answer.questionId]: handoff.answer.rating }
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [submitted, setSubmitted] = useState(false)
  const [requestId, setRequestId] = useState(() => crypto.randomUUID())
  const [reviewRequired, setReviewRequired] = useState(false)
  const [reloading, setReloading] = useState(false)

  const questions = useMemo(
    () => [...form.questions].sort((a, b) => a.position - b.position),
    [form.questions]
  )
  const mutation = useSubmitFeedback(form, () => {
    setSubmitted(true)
    toast.success("Thank you. Your feedback has been submitted.")
  })

  async function reviewCurrentForm() {
    setReloading(true)
    if (!(await reloadForm())) {
      toast.error("Could not load the current feedback form. Please try again.")
    }
    setReloading(false)
  }

  function validate() {
    const nextErrors: Record<string, string> = {}
    const payload: FeedbackAnswerInput[] = []
    for (const question of questions) {
      const value = answers[question.id]
      const missing =
        value === undefined ||
        value === "" ||
        (Array.isArray(value) && value.length === 0) ||
        (typeof value === "string" && !value.trim())
      if (question.is_required && missing) {
        nextErrors[question.id] = "This question is required."
        continue
      }
      if (missing) continue
      if (
        ["TEXT", "SHORT_ANSWER", "PARAGRAPH"].includes(question.question_type)
      ) {
        const validationError = writtenFeedbackError(String(value))
        if (validationError) {
          nextErrors[question.id] = validationError
          continue
        }
      }
      payload.push(
        ["RATING", "LINEAR_SCALE"].includes(question.question_type)
          ? { question_id: question.id, rating_value: Number(value) }
          : ["MULTIPLE_CHOICE", "CHECKBOX"].includes(question.question_type)
            ? {
                question_id: question.id,
                selected_options: Array.isArray(value)
                  ? value
                  : [String(value)],
              }
            : { question_id: question.id, text_value: String(value).trim() }
      )
    }
    setErrors(nextErrors)
    return Object.keys(nextErrors).length ? null : payload
  }

  if (submitted)
    return (
      <Card className="mt-8">
        <CardContent className="space-y-4 px-5 py-6 text-center sm:px-6">
          <CheckCircle2
            className="mx-auto size-10 text-primary-button"
            aria-hidden="true"
          />
          <div>
            <h2 className="text-lg font-semibold">Feedback submitted</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Thank you for helping improve VMIS. Your feedback now appears
              below.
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
        </CardContent>
      </Card>
    )

  return (
    <form
      className="mt-7 space-y-4 sm:space-y-5"
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        if (reviewRequired || mutation.isPending) return
        const payload = validate()
        if (payload) {
          mutation.mutate(
            {
              form_version_id: form.id,
              request_id: requestId,
              answers: payload,
            },
            {
              onError: (error) => {
                if (error instanceof ApiError && error.status === 409) {
                  setReviewRequired(true)
                } else {
                  toast.error(error.message)
                }
              },
            }
          )
        }
      }}
    >
      {handoff && (handoff.reviewLatest || handoff.formId !== form.id) && (
        <p role="status" className="text-sm text-muted-foreground">
          The form changed. Please review the current questions before sending.
        </p>
      )}
      {reviewRequired && (
        <div className="space-y-2">
          <p role="alert">
            The form changed. Load the current questions before sending.
          </p>
          <Button
            type="button"
            variant="outline"
            disabled={reloading}
            onClick={() => void reviewCurrentForm()}
          >
            {reloading ? "Loading…" : "Review current form"}
          </Button>
        </div>
      )}
      {questions.map((question, index) => (
        <Card key={question.id}>
          <CardContent className="px-5 py-1 sm:px-6 sm:py-2">
            <fieldset className="w-full min-w-0">
              <legend className="w-full max-w-full [overflow-wrap:anywhere]">
                <span className="block text-xs text-muted-foreground">
                  Question {index + 1}
                  {question.is_required && <span> · Required</span>}
                </span>
                <span className="mt-2 block text-sm leading-6 font-semibold">
                  {question.prompt}
                </span>
              </legend>
              <div className="mt-4">
                {["RATING", "LINEAR_SCALE"].includes(question.question_type) ? (
                  <RatingQuestion
                    question={question}
                    value={answers[question.id] as number | undefined}
                    disabled={mutation.isPending}
                    onChange={(value) => {
                      setAnswers((current) => ({
                        ...current,
                        [question.id]: value,
                      }))
                      setErrors((current) => ({
                        ...current,
                        [question.id]: "",
                      }))
                    }}
                  />
                ) : question.question_type === "MULTIPLE_CHOICE" ? (
                  <RadioGroup
                    aria-label={question.prompt}
                    value={
                      typeof answers[question.id] === "string"
                        ? (answers[question.id] as string)
                        : ""
                    }
                    disabled={mutation.isPending}
                    onValueChange={(value) => {
                      setAnswers((current) => ({
                        ...current,
                        [question.id]: value,
                      }))
                      setErrors((current) => ({
                        ...current,
                        [question.id]: "",
                      }))
                    }}
                  >
                    {(question.options ?? []).map((option) => (
                      <Label
                        key={option}
                        className="flex min-h-9 min-w-0 cursor-pointer items-center gap-3 rounded-md px-2 py-2 font-normal whitespace-normal hover:bg-muted/50"
                      >
                        <RadioGroupItem value={option} />
                        <span className="min-w-0 [overflow-wrap:anywhere]">
                          {option}
                        </span>
                      </Label>
                    ))}
                  </RadioGroup>
                ) : question.question_type === "CHECKBOX" ? (
                  <div className="space-y-3">
                    {(question.options ?? []).map((option) => (
                      <Label
                        key={option}
                        className="flex min-h-9 min-w-0 cursor-pointer items-center gap-3 rounded-md px-2 py-2 font-normal whitespace-normal hover:bg-muted/50"
                      >
                        <Checkbox
                          disabled={mutation.isPending}
                          checked={
                            Array.isArray(answers[question.id]) &&
                            (answers[question.id] as string[]).includes(option)
                          }
                          onCheckedChange={(checked) => {
                            setAnswers((current) => {
                              const selected = Array.isArray(
                                current[question.id]
                              )
                                ? (current[question.id] as string[])
                                : []
                              return {
                                ...current,
                                [question.id]: checked
                                  ? [...selected, option]
                                  : selected.filter((item) => item !== option),
                              }
                            })
                            setErrors((current) => ({
                              ...current,
                              [question.id]: "",
                            }))
                          }}
                        />
                        <span className="min-w-0 [overflow-wrap:anywhere]">
                          {option}
                        </span>
                      </Label>
                    ))}
                  </div>
                ) : question.question_type === "SHORT_ANSWER" ? (
                  <Input
                    value={(answers[question.id] as string | undefined) ?? ""}
                    maxLength={question.text_limit ?? 1000}
                    disabled={mutation.isPending}
                    aria-label={question.prompt}
                    aria-invalid={Boolean(errors[question.id])}
                    placeholder="Your answer"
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
                ) : (
                  <div className="space-y-1.5">
                    <Textarea
                      value={(answers[question.id] as string | undefined) ?? ""}
                      maxLength={Math.min(question.text_limit ?? 1000, 1000)}
                      rows={4}
                      placeholder="Write your response"
                      className="bg-background"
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
              </div>
              {errors[question.id] && (
                <p role="alert" className="mt-3 text-sm text-destructive">
                  {errors[question.id]}
                </p>
              )}
            </fieldset>
          </CardContent>
        </Card>
      ))}
      {mutation.isError && (
        <p role="alert" className="text-sm text-destructive">
          {mutation.error.message}
        </p>
      )}
      <div className="flex justify-end pt-2">
        <Button type="submit" disabled={mutation.isPending || reviewRequired}>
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
  const lastPage = Math.max(1, list.data?.meta.total_pages ?? 1)
  if (list.isSuccess && !list.isPlaceholderData && page > lastPage)
    setPage(lastPage)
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
  const content = (
    <section className="mt-14" aria-labelledby="my-feedback-title">
      <div>
        <h2 id="my-feedback-title" className="text-lg font-semibold">
          Your feedback
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          A record of the feedback you have shared with VMIS.
        </p>
      </div>
      <ListToolbar
        onRefresh={() => void list.refetch()}
        refreshing={list.isFetching}
        className="mt-6 mb-2"
        secondaryActions={
          canDelete && !!list.data?.data.length && <CatalogBulkActions />
        }
      />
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
        <>
          <TableFrame>
            <Table responsive className="min-w-[34rem]">
              <TableHeader>
                <TableRow>
                  <BulkSelectionHead />
                  <TableHead>Overall rating</TableHead>
                  <TableHead>Shared</TableHead>
                  <TableHead className="w-20 text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {list.data.data.map((item) => (
                  <TableRow key={item.id}>
                    <BulkSelectionCell
                      id={item.id}
                      name={`Feedback shared ${formatDate(item.submitted_at)}`}
                    />
                    <TableCell
                      mobile="title"
                      mobileLabel="Overall rating"
                      className="whitespace-nowrap"
                    >
                      {item.overall_rating !== null
                        ? `${item.overall_rating} out of 5`
                        : "—"}
                    </TableCell>
                    <TableCell
                      mobileLabel="Shared"
                      className="whitespace-nowrap"
                    >
                      {formatDate(item.submitted_at)}
                    </TableCell>
                    <TableCell mobile="action">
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
            <DataTablePagination
              page={list.data.meta.page}
              pageSize={list.data.meta.page_size}
              totalItems={list.data.meta.total_items}
              onPageChange={setPage}
            />
          </TableFrame>
        </>
      ) : (
        <div className="mt-6">
          <EmptyState
            icon={MessageSquareText}
            title="No feedback yet"
            description="You have not submitted feedback yet."
          />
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
  return (
    <CatalogBulkProvider
      records={(list.data?.data ?? []).map((item) => ({
        id: item.id,
        name: `Feedback shared ${formatDate(item.submitted_at)}`,
      }))}
      scope={String(page)}
      onDelete={canDelete ? deleteMyFeedbackSubmission : undefined}
      disabled={remove.isPending || deleting}
      onComplete={() => cache.invalidateQueries({ queryKey: feedbackKeys })}
    >
      {content}
    </CatalogBulkProvider>
  )
}

export function UserFeedbackPage({
  embedded = false,
  fromPrompt = false,
}: {
  embedded?: boolean
  fromPrompt?: boolean
}) {
  const cache = useQueryClient()
  const accountId = useCurrentUser().data?.id
  const [handoff] = useState(() =>
    fromPrompt && accountId
      ? cache.getQueryData<FeedbackHandoff>([
          ...feedbackKeys,
          accountId,
          "handoff",
        ])
      : undefined
  )
  const [reviewingCurrent, setReviewingCurrent] = useState(false)
  useEffect(() => {
    if (fromPrompt && accountId) {
      cache.removeQueries({
        queryKey: [...feedbackKeys, accountId, "handoff"],
        exact: true,
      })
    }
  }, [accountId, cache, fromPrompt])
  const Container = embedded ? "div" : "main"
  const formQuery = useFeedbackForm({ refreshWhileOpen: false })
  if (formQuery.isPending || (fromPrompt && !formQuery.isFetchedAfterMount))
    return (
      <Container
        className={
          embedded
            ? "w-full max-w-[900px]"
            : "mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8"
        }
      >
        <PageTitle icon={MessageSquareText}>Feedback</PageTitle>
        <Skeleton className="mt-2 h-4 w-2/3" />
        <FormSkeleton />
      </Container>
    )
  if (!formQuery.data)
    return (
      <Container
        className={
          embedded
            ? "w-full max-w-[900px]"
            : "mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8"
        }
      >
        <PageTitle icon={MessageSquareText}>Feedback</PageTitle>
        <div className="mt-6">
          <QueryState
            error={formQuery.error}
            retry={() => void formQuery.refetch()}
          />
        </div>
      </Container>
    )
  return (
    <Container
      className={
        embedded
          ? "w-full max-w-[900px]"
          : "mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8"
      }
    >
      <PageTitle icon={MessageSquareText}>Feedback</PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        Tell us about your overall VMIS experience.
      </p>
      <FeedbackFormContent
        key={formQuery.data.id}
        form={formQuery.data}
        handoff={reviewingCurrent ? undefined : handoff}
        reloadForm={async () => {
          const latest = await formQuery.refetch()
          if (!latest.isSuccess || latest.data.id === formQuery.data?.id)
            return false
          setReviewingCurrent(true)
          return true
        }}
      />
      <FeedbackHistory />
    </Container>
  )
}
