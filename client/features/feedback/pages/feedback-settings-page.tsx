"use client"

import { useEffect, useRef, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  ArrowDown,
  ArrowUp,
  MessageSquareText,
  Pencil,
  Plus,
  Settings2,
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
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { Textarea } from "@/components/ui/textarea"
import {
  Choice,
  QueryState,
} from "@/features/locations/components/management-controls"
import { publishFeedbackSettings, saveFeedbackSettings } from "../api"
import { feedbackKeys, useFeedbackSettings } from "../hooks"
import type { FeedbackQuestionDraft, FeedbackQuestionType } from "../types"

const formatLabels: Record<FeedbackQuestionType, string> = {
  RATING: "Rating",
  LINEAR_SCALE: "Linear scale",
  MULTIPLE_CHOICE: "Multiple choice",
  CHECKBOX: "Checkboxes",
  SHORT_ANSWER: "Short answer",
  PARAGRAPH: "Paragraph",
  TEXT: "Paragraph",
}

function QuestionPreview({ question }: { question: FeedbackQuestionDraft }) {
  if (question.question_type === "RATING")
    return (
      <div
        className="flex gap-1.5 text-muted-foreground"
        aria-label="Rating from 1 to 5"
      >
        {[1, 2, 3, 4, 5].map((item) => (
          <Star key={item} className="size-5" aria-hidden="true" />
        ))}
      </div>
    )
  if (question.question_type === "LINEAR_SCALE")
    return (
      <p className="text-sm text-muted-foreground">
        {question.scale_min ?? 1} to {question.scale_max ?? 5}
        {question.scale_min_label ? ` · ${question.scale_min_label}` : ""}
        {question.scale_max_label ? ` – ${question.scale_max_label}` : ""}
      </p>
    )
  if (["MULTIPLE_CHOICE", "CHECKBOX"].includes(question.question_type))
    return (
      <ul className="space-y-2 text-sm text-muted-foreground">
        {(question.options ?? []).map((option) => (
          <li key={option} className="flex min-w-0 items-start gap-3">
            <span
              aria-hidden="true"
              className={`mt-0.5 size-4 shrink-0 border border-input ${question.question_type === "MULTIPLE_CHOICE" ? "rounded-full" : "rounded-sm"}`}
            />
            <span className="min-w-0 [overflow-wrap:anywhere]">{option}</span>
          </li>
        ))}
      </ul>
    )
  return (
    <p className="text-sm text-muted-foreground">
      {question.question_type === "SHORT_ANSWER"
        ? "Short answer text"
        : "Long answer text"}{" "}
      · {question.text_limit ?? 1000} characters maximum
    </p>
  )
}

const emptyQuestion: FeedbackQuestionDraft = {
  question_key: "",
  question_type: "RATING",
  prompt: "",
  is_required: false,
  is_active: true,
  position: 1,
  text_limit: null,
  metric_key: null,
  has_answers: false,
  options: [],
  scale_min: null,
  scale_max: null,
  scale_min_label: null,
  scale_max_label: null,
}

function QuestionEditor({
  question,
  onClose,
  onSave,
}: {
  question: FeedbackQuestionDraft | null
  onClose: () => void
  onSave: (question: FeedbackQuestionDraft) => void
}) {
  const [value, setValue] = useState<FeedbackQuestionDraft>(() =>
    question ? { ...question } : { ...emptyQuestion }
  )
  const [error, setError] = useState("")
  const promptRef = useRef<HTMLTextAreaElement>(null)
  useEffect(() => {
    promptRef.current?.focus()
  }, [])
  return (
    <Card>
      <CardContent className="space-y-6 px-5 sm:px-6">
        <section
          aria-label={question ? "Edit question" : "New question"}
          className="space-y-6"
        >
          <h3 className="text-base font-semibold">
            {question ? "Edit question" : "New question"}
          </h3>
          <div className="space-y-5">
            <div className="grid items-start gap-4 sm:grid-cols-2 sm:gap-6">
              <div className="space-y-2">
                <Label htmlFor="feedback-question-prompt">Question</Label>
                <Textarea
                  ref={promptRef}
                  id="feedback-question-prompt"
                  value={value.prompt}
                  maxLength={500}
                  rows={2}
                  placeholder="Enter your question"
                  onChange={(event) =>
                    setValue((current) => ({
                      ...current,
                      prompt: event.target.value,
                    }))
                  }
                />
                <p className="text-right text-xs text-muted-foreground">
                  {value.prompt.length}/500 characters
                </p>
              </div>
              <Choice
                label="Answer format"
                value={value.question_type}
                onChange={(next) => {
                  const questionType = next as FeedbackQuestionType
                  setValue((current) =>
                    questionType === current.question_type
                      ? current
                      : {
                          ...current,
                          question_type: questionType,
                          text_limit: [
                            "TEXT",
                            "SHORT_ANSWER",
                            "PARAGRAPH",
                          ].includes(questionType)
                            ? Math.min(current.text_limit ?? 1000, 1000)
                            : null,
                          metric_key:
                            questionType === "RATING"
                              ? current.metric_key
                              : null,
                          options: ["MULTIPLE_CHOICE", "CHECKBOX"].includes(
                            questionType
                          )
                            ? ["", ""]
                            : [],
                          scale_min: questionType === "LINEAR_SCALE" ? 1 : null,
                          scale_max: questionType === "LINEAR_SCALE" ? 5 : null,
                          scale_min_label: null,
                          scale_max_label: null,
                        }
                  )
                }}
                options={[
                  { value: "RATING", label: "Rating" },
                  { value: "LINEAR_SCALE", label: "Linear scale" },
                  { value: "MULTIPLE_CHOICE", label: "Multiple choice" },
                  { value: "CHECKBOX", label: "Checkboxes" },
                  { value: "SHORT_ANSWER", label: "Short answer" },
                  { value: "PARAGRAPH", label: "Paragraph" },
                  ...(value.question_type === "TEXT"
                    ? [{ value: "TEXT", label: "Paragraph (existing)" }]
                    : []),
                ]}
              />
            </div>
            {value.question_type === "RATING" && (
              <div className="flex items-center gap-3 text-muted-foreground">
                <span className="text-sm">Rating:</span>
                <QuestionPreview question={value} />
              </div>
            )}
            {["TEXT", "SHORT_ANSWER", "PARAGRAPH"].includes(
              value.question_type
            ) && (
              <div className="max-w-xs space-y-2">
                <Label htmlFor="feedback-text-limit">Character limit</Label>
                <Input
                  id="feedback-text-limit"
                  type="number"
                  min={1}
                  max={1000}
                  value={value.text_limit ?? 1000}
                  onChange={(event) =>
                    setValue((current) => ({
                      ...current,
                      text_limit: Number(event.target.value),
                    }))
                  }
                />
              </div>
            )}
            {["MULTIPLE_CHOICE", "CHECKBOX"].includes(value.question_type) && (
              <div className="space-y-2">
                <Label>Options</Label>
                {(value.options ?? []).map((option, index) => (
                  <div key={index} className="flex items-center gap-3">
                    <span
                      aria-hidden="true"
                      className={`size-4 shrink-0 border border-input ${value.question_type === "MULTIPLE_CHOICE" ? "rounded-full" : "rounded-sm"}`}
                    />
                    <Input
                      aria-label={`Option ${index + 1}`}
                      placeholder={`Option ${index + 1}`}
                      value={option}
                      maxLength={200}
                      onChange={(event) =>
                        setValue((current) => ({
                          ...current,
                          options: current.options.map((item, i) =>
                            i === index ? event.target.value : item
                          ),
                        }))
                      }
                    />
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Remove option ${index + 1}`}
                      disabled={value.options.length <= 2}
                      onClick={() =>
                        setValue((current) => ({
                          ...current,
                          options: current.options.filter(
                            (_, i) => i !== index
                          ),
                        }))
                      }
                    >
                      <Trash2 />
                    </Button>
                  </div>
                ))}
                <Button
                  variant="outline"
                  size="sm"
                  disabled={value.options.length >= 50}
                  onClick={() =>
                    setValue((current) => ({
                      ...current,
                      options: [...current.options, ""],
                    }))
                  }
                >
                  <Plus /> Add option
                </Button>
              </div>
            )}
            {value.question_type === "LINEAR_SCALE" && (
              <div className="grid gap-4 sm:grid-cols-2 sm:gap-x-6">
                <Choice
                  label="Scale starts at"
                  value={String(value.scale_min ?? 1)}
                  onChange={(next) =>
                    setValue((current) => ({
                      ...current,
                      scale_min: Number(next),
                    }))
                  }
                  options={[
                    { value: "0", label: "0" },
                    { value: "1", label: "1" },
                  ]}
                />
                <Choice
                  label="Scale ends at"
                  value={String(value.scale_max ?? 5)}
                  onChange={(next) =>
                    setValue((current) => ({
                      ...current,
                      scale_max: Number(next),
                    }))
                  }
                  options={Array.from({ length: 9 }, (_, i) => ({
                    value: String(i + 2),
                    label: String(i + 2),
                  }))}
                />
                <div className="space-y-2">
                  <Label htmlFor="scale-min-label">
                    Start label (optional)
                  </Label>
                  <Input
                    id="scale-min-label"
                    maxLength={100}
                    value={value.scale_min_label ?? ""}
                    onChange={(event) =>
                      setValue((current) => ({
                        ...current,
                        scale_min_label: event.target.value || null,
                      }))
                    }
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="scale-max-label">End label (optional)</Label>
                  <Input
                    id="scale-max-label"
                    maxLength={100}
                    value={value.scale_max_label ?? ""}
                    onChange={(event) =>
                      setValue((current) => ({
                        ...current,
                        scale_max_label: event.target.value || null,
                      }))
                    }
                  />
                </div>
              </div>
            )}
            <div className="flex flex-wrap items-center gap-x-8 gap-y-4 border-t pt-5">
              <div className="flex items-center gap-3">
                <Switch
                  id="feedback-question-required"
                  checked={value.is_required}
                  onCheckedChange={(is_required) =>
                    setValue((current) => ({ ...current, is_required }))
                  }
                />
                <Label htmlFor="feedback-question-required">
                  Answer required
                </Label>
              </div>
              <div className="flex items-center gap-3">
                <Switch
                  id="feedback-question-active"
                  checked={value.is_active}
                  onCheckedChange={(is_active) =>
                    setValue((current) => ({ ...current, is_active }))
                  }
                />
                <Label htmlFor="feedback-question-active">
                  Show this question
                </Label>
              </div>
            </div>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
          </div>
          <div className="flex flex-wrap justify-end gap-2">
            <Button variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button
              onClick={() => {
                const prompt = value.prompt.trim()
                if (!prompt) return setError("Enter a question.")
                if (!/[\p{L}\p{N}]/u.test(prompt))
                  return setError("Enter a meaningful question.")
                if (
                  ["TEXT", "SHORT_ANSWER", "PARAGRAPH"].includes(
                    value.question_type
                  ) &&
                  ((value.text_limit ?? 0) < 1 ||
                    (value.text_limit ?? 0) > 1000)
                )
                  return setError(
                    "Character limit must be between 1 and 1,000."
                  )
                const options = (value.options ?? []).map((option) =>
                  option.trim()
                )
                if (
                  ["MULTIPLE_CHOICE", "CHECKBOX"].includes(
                    value.question_type
                  ) &&
                  (options.length < 2 ||
                    options.some((option) => !option) ||
                    new Set(options).size !== options.length)
                )
                  return setError("Enter at least two distinct options.")
                onSave({
                  ...value,
                  prompt,
                  options,
                  question_key: value.question_key || crypto.randomUUID(),
                })
              }}
            >
              {question ? "Update question" : "Add question"}
            </Button>
          </div>
        </section>
      </CardContent>
    </Card>
  )
}

export function FeedbackSettingsPage({
  embedded = false,
}: {
  embedded?: boolean
}) {
  const Container = embedded ? "div" : "main"
  const query = useFeedbackSettings()
  const cache = useQueryClient()
  const account = useCurrentUser()
  const settingsKey = [
    ...feedbackKeys,
    account.data?.id ?? "anonymous",
    "settings",
  ]
  const [pending, setPending] = useState<{
    questions: FeedbackQuestionDraft[]
    expectedVersion: number
    draftVersion?: number
  } | null>(null)
  const [editing, setEditing] = useState<number | "new" | null>(null)
  const [deleting, setDeleting] = useState<number | null>(null)
  const serverQuestions =
    query.data?.questions.map((question) => ({ ...question })) ?? []
  const questions = pending?.questions ?? serverQuestions
  const saveMutation = useMutation({
    mutationFn: async (change: NonNullable<typeof pending>) => {
      let draftVersion = change.draftVersion
      if (draftVersion === undefined) {
        const saved = await saveFeedbackSettings(
          change.expectedVersion,
          change.questions
        )
        cache.setQueryData(settingsKey, saved)
        draftVersion = saved.editable_version
        setPending({ ...change, draftVersion })
      }
      return publishFeedbackSettings(draftVersion)
    },
    onSuccess: async (published) => {
      // Keep controls disabled until the authoritative form has been refreshed.
      cache.setQueryData(settingsKey, published)
      await cache.invalidateQueries({ queryKey: feedbackKeys })
      setPending(null)
    },
  })
  const busy = saveMutation.isPending || pending !== null

  function applyQuestions(next: FeedbackQuestionDraft[]) {
    if (!next.some((question) => question.is_active)) {
      toast.error("The form must have at least one visible question.")
      return false
    }
    if (!query.data || busy) return false
    const change = {
      questions: next,
      expectedVersion: query.data.editable_version,
    }
    setPending(change)
    saveMutation.mutate(change)
    return true
  }

  if (query.isPending)
    return (
      <Container
        className={
          embedded
            ? "w-full min-w-0"
            : "mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8"
        }
      >
        {!embedded && <PageTitle icon={Settings2}>Feedback settings</PageTitle>}
        <div className="mt-7 space-y-4">
          {[1, 2, 3].map((item) => (
            <Skeleton key={item} className="h-28" />
          ))}
        </div>
      </Container>
    )
  if (query.isError && !query.data)
    return (
      <Container
        className={
          embedded
            ? "w-full min-w-0"
            : "mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8"
        }
      >
        {!embedded && <PageTitle icon={Settings2}>Feedback settings</PageTitle>}
        <div className="mt-6">
          <QueryState error={query.error} retry={() => void query.refetch()} />
        </div>
      </Container>
    )

  function move(index: number, offset: number) {
    const target = index + offset
    if (target < 0 || target >= questions.length) return
    const next = [...questions]
    ;[next[index], next[target]] = [next[target], next[index]]
    applyQuestions(
      next.map((question, position) => ({
        ...question,
        position: position + 1,
      }))
    )
  }

  function editor(
    question: FeedbackQuestionDraft | null,
    index: number | "new"
  ) {
    return (
      <QuestionEditor
        key={question?.question_key ?? "new"}
        question={question}
        onClose={() => setEditing(null)}
        onSave={(updated) => {
          const next =
            typeof index === "number"
              ? questions.map((item, position) =>
                  position === index ? updated : item
                )
              : [...questions, { ...updated, position: questions.length + 1 }]
          if (applyQuestions(next)) setEditing(null)
        }}
      />
    )
  }

  return (
    <Container
      className={
        embedded
          ? "w-full min-w-0"
          : "mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8"
      }
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          {embedded ? (
            <h2 className="text-lg font-semibold">Feedback questions</h2>
          ) : (
            <PageTitle icon={Settings2}>Feedback settings</PageTitle>
          )}
          <p className="mt-1 text-sm text-muted-foreground">
            Manage the questions shown on the feedback form.
          </p>
        </div>
        {questions.length > 0 && (
          <Button
            disabled={busy || editing !== null}
            onClick={() => setEditing("new")}
          >
            <Plus className="size-4" /> Add question
          </Button>
        )}
      </div>
      {saveMutation.isPending && (
        <p className="mt-4 text-sm text-muted-foreground" role="status">
          Saving changes…
        </p>
      )}
      {saveMutation.isError && pending && (
        <div
          role="alert"
          className="mt-4 space-y-3 rounded-lg border border-destructive/40 p-4 text-sm"
        >
          <p>
            Changes could not be{" "}
            {pending.draftVersion === undefined ? "saved" : "published"}:{" "}
            {saveMutation.error.message}
          </p>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => saveMutation.mutate(pending)}>
              Retry
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                void query.refetch().then((result) => {
                  if (result.isSuccess) {
                    setPending(null)
                    saveMutation.reset()
                  }
                })
              }}
            >
              Discard local changes and reload
            </Button>
          </div>
        </div>
      )}
      {!pending && query.data?.has_unpublished_changes && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border p-4 text-sm">
          <p>There are saved changes that haven’t been published.</p>
          <Button
            size="sm"
            onClick={() => {
              const change = {
                questions: serverQuestions,
                expectedVersion: query.data!.editable_version,
                draftVersion: query.data!.editable_version,
              }
              setPending(change)
              saveMutation.mutate(change)
            }}
          >
            Publish changes
          </Button>
        </div>
      )}
      <div className="mt-7">
        {questions.length || editing === "new" ? (
          <div className="space-y-4">
            {questions.map((question, index) =>
              editing === index ? (
                editor(question, index)
              ) : (
                <Card key={question.question_key}>
                  <CardContent className="space-y-5 px-5 sm:px-6">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                      <span>Question {index + 1}</span>
                      <span>
                        {formatLabels[question.question_type]}
                        {question.is_required ? " · Required" : " · Optional"}
                        {!question.is_active && " · Hidden"}
                      </span>
                    </div>
                    <h3 className="text-base leading-6 font-medium [overflow-wrap:anywhere]">
                      {question.prompt}
                    </h3>
                    <QuestionPreview question={question} />
                    <div className="flex flex-wrap items-center justify-end gap-1 border-t pt-3">
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        aria-label="Move question up"
                        disabled={index === 0 || busy || editing !== null}
                        onClick={() => move(index, -1)}
                      >
                        <ArrowUp />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        aria-label="Move question down"
                        disabled={
                          index === questions.length - 1 ||
                          busy ||
                          editing !== null
                        }
                        onClick={() => move(index, 1)}
                      >
                        <ArrowDown />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        aria-label="Edit question"
                        disabled={busy || editing !== null}
                        onClick={() => setEditing(index)}
                      >
                        <Pencil />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        aria-label="Remove question"
                        disabled={busy || editing !== null}
                        onClick={() => setDeleting(index)}
                      >
                        <Trash2 />
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              )
            )}
            {editing === "new" && editor(null, "new")}
          </div>
        ) : (
          <EmptyState
            icon={MessageSquareText}
            title="No feedback questions"
            description="Add a question to build the feedback form."
            className="border-0"
            action={
              <Button disabled={busy} onClick={() => setEditing("new")}>
                <Plus className="size-4" /> Add question
              </Button>
            }
          />
        )}
      </div>
      <AlertDialog
        open={deleting !== null}
        onOpenChange={(open) => {
          if (!open) setDeleting(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Delete this question?</AlertDialogTitle>
            <AlertDialogDescription>
              {deleting === null
                ? "This question will be removed from the feedback form."
                : questions[deleting]?.has_answers
                  ? `“${questions[deleting]?.prompt}” already has responses. It will be removed from the active form, while its historical question text and answers remain available in past submissions.`
                  : `“${questions[deleting]?.prompt}” has no responses and will be removed from the next form version.`}
            </AlertDialogDescription>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setDeleting(null)}>
                Cancel
              </Button>
              <Button
                variant="destructive"
                onClick={() => {
                  if (deleting === null) return
                  if (
                    applyQuestions(
                      questions
                        .filter((_, index) => index !== deleting)
                        .map((question, index) => ({
                          ...question,
                          position: index + 1,
                        }))
                    )
                  )
                    setDeleting(null)
                }}
              >
                Delete question
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </Container>
  )
}
