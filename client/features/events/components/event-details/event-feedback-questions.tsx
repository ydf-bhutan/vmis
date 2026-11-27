"use client"

import { useEffect, useId, useRef, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  ArrowDown,
  ArrowUp,
  Copy,
  MessageSquareText,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react"
import { toast } from "sonner"
import { EmptyState } from "@/components/empty-state"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import {
  FeedbackChoicePreview,
  FeedbackQuestionCard,
  FeedbackQuestionEditorCard,
} from "@/features/feedback/components/feedback-question-card"
import { Choice } from "@/features/locations/components/management-controls"
import {
  eventKeys,
  updateEventFeedbackQuestions,
  type EventFeedbackQuestion,
} from "@/features/events/api/events-api"
import {
  EVENT_FEEDBACK_WORD_LIMITS,
  feedbackWordCount,
} from "@/features/events/lib/event-feedback"

export const eventFeedbackFormats = {
  RATING: "Rating",
  YES_NO: "Yes or no",
  SINGLE_CHOICE: "Multiple choice",
  MULTIPLE_CHOICE: "Checkboxes",
  SHORT_TEXT: "Short answer",
  LONG_TEXT: "Paragraph",
} satisfies Record<EventFeedbackQuestion["response_type"], string>

const formatChoices = Object.entries(eventFeedbackFormats).map(
  ([value, label]) => ({
    value,
    label,
  })
)
const questionLimit = 9
const optionLimit = 8

function hasOptions(format: string) {
  return format === "SINGLE_CHOICE" || format === "MULTIPLE_CHOICE"
}

export function QuestionPreview({
  question,
}: {
  question: EventFeedbackQuestion
}) {
  if (
    question.response_type === "YES_NO" ||
    hasOptions(question.response_type)
  ) {
    return (
      <FeedbackChoicePreview
        options={
          question.response_type === "YES_NO" ? ["Yes", "No"] : question.options
        }
        multiple={question.response_type === "MULTIPLE_CHOICE"}
      />
    )
  }

  const description =
    question.response_type === "RATING"
      ? `1 to ${question.rating_max}`
      : question.response_type === "SHORT_TEXT"
        ? `Short answer text (up to ${EVENT_FEEDBACK_WORD_LIMITS.shortAnswer} words)`
        : `Long answer text (up to ${EVENT_FEEDBACK_WORD_LIMITS.paragraphAnswer} words)`
  return <p className="text-sm text-muted-foreground">{description}</p>
}

export function EventQuestionEditor({
  question,
  isNew,
  onCancel,
  onApply,
}: {
  question: EventFeedbackQuestion
  isNew: boolean
  onCancel: () => void
  onApply: (question: EventFeedbackQuestion) => void
}) {
  const [value, setValue] = useState(question)
  const [error, setError] = useState("")
  const fieldId = useId()
  const promptRef = useRef<HTMLTextAreaElement>(null)
  useEffect(() => {
    promptRef.current?.focus()
  }, [])

  function apply() {
    const prompt = value.prompt.trim()
    const options = value.options.map((option) => option.trim())
    if (
      !prompt ||
      feedbackWordCount(prompt) > EVENT_FEEDBACK_WORD_LIMITS.questionPrompt
    ) {
      setError(
        `Enter a question with up to ${EVENT_FEEDBACK_WORD_LIMITS.questionPrompt} words.`
      )
      return
    }
    if (
      hasOptions(value.response_type) &&
      (options.length < 2 ||
        options.some(
          (option) =>
            !option ||
            feedbackWordCount(option) > EVENT_FEEDBACK_WORD_LIMITS.choiceOption
        ) ||
        new Set(options.map((option) => option.toLowerCase())).size !==
          options.length)
    ) {
      setError(
        `Enter at least two distinct choices, each with up to ${EVENT_FEEDBACK_WORD_LIMITS.choiceOption} words.`
      )
      return
    }
    onApply({ ...value, prompt, options })
  }

  return (
    <FeedbackQuestionEditorCard
      title={isNew ? "New question" : "Edit question"}
      actions={
        <>
          <Button type="button" variant="outline" onClick={onCancel}>
            Cancel
          </Button>
          <Button type="button" onClick={apply}>
            {isNew ? "Add question" : "Update question"}
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        <div className="grid min-w-0 items-start gap-4 sm:grid-cols-2 sm:gap-6">
          <div className="min-w-0 space-y-2">
            <Label htmlFor={`${fieldId}-prompt`}>Question</Label>
            <Textarea
              ref={promptRef}
              id={`${fieldId}-prompt`}
              rows={2}
              maxLength={3000}
              placeholder="Enter your question"
              value={value.prompt}
              onChange={(event) =>
                setValue({ ...value, prompt: event.target.value })
              }
            />
            <p className="text-right text-xs text-muted-foreground">
              {feedbackWordCount(value.prompt)}/
              {EVENT_FEEDBACK_WORD_LIMITS.questionPrompt} words
            </p>
          </div>
          <Choice
            label="Answer format"
            value={value.response_type}
            options={formatChoices}
            onChange={(next) => {
              if (!next || next === value.response_type) return
              const response_type =
                next as EventFeedbackQuestion["response_type"]
              setValue({
                ...value,
                response_type,
                options: hasOptions(response_type)
                  ? hasOptions(value.response_type)
                    ? value.options
                    : ["", ""]
                  : [],
              })
            }}
          />
        </div>
        {value.response_type === "RATING" && (
          <div className="max-w-xs">
            <Choice
              label="Rating scale"
              value={String(value.rating_max)}
              options={Array.from(new Set([3, 5, 10, value.rating_max]))
                .sort((a, b) => a - b)
                .map((max) => ({ value: String(max), label: `1 to ${max}` }))}
              onChange={(next) => {
                if (next) setValue({ ...value, rating_max: Number(next) })
              }}
            />
          </div>
        )}
        {hasOptions(value.response_type) && (
          <div className="min-w-0 space-y-2">
            <p className="text-sm font-medium">Options</p>
            {value.options.map((option, index) => (
              <div
                key={index}
                className="flex min-w-0 items-center gap-2 sm:gap-3"
              >
                <span
                  aria-hidden="true"
                  className={`size-4 shrink-0 border border-input ${value.response_type === "MULTIPLE_CHOICE" ? "rounded-sm" : "rounded-full"}`}
                />
                <Input
                  className="min-w-0 flex-1 shrink"
                  aria-label={`Option ${index + 1}`}
                  placeholder={`Option ${index + 1}`}
                  value={option}
                  maxLength={2000}
                  onChange={(event) =>
                    setValue({
                      ...value,
                      options: value.options.map((item, position) =>
                        position === index ? event.target.value : item
                      ),
                    })
                  }
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  className="shrink-0"
                  aria-label={`Remove option ${index + 1}`}
                  disabled={value.options.length <= 2}
                  onClick={() =>
                    setValue({
                      ...value,
                      options: value.options.filter(
                        (_, position) => position !== index
                      ),
                    })
                  }
                >
                  <Trash2 />
                </Button>
              </div>
            ))}
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={value.options.length >= optionLimit}
              onClick={() =>
                setValue({ ...value, options: [...value.options, ""] })
              }
            >
              <Plus /> Add option
            </Button>
          </div>
        )}
        <div className="flex items-center gap-3 border-t pt-5">
          <Switch
            id={`${fieldId}-required`}
            checked={value.required}
            onCheckedChange={(required) => setValue({ ...value, required })}
          />
          <Label htmlFor={`${fieldId}-required`}>Answer required</Label>
        </div>
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
      </div>
    </FeedbackQuestionEditorCard>
  )
}

export function EventFeedbackQuestions({
  eventId,
  questions,
  canEdit,
  locked,
}: {
  eventId: string
  questions: EventFeedbackQuestion[]
  canEdit: boolean
  locked: boolean
}) {
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState<EventFeedbackQuestion[] | null>(null)
  const [edit, setEdit] = useState<{
    question: EventFeedbackQuestion
    isNew: boolean
  } | null>(null)
  const displayed = canEdit ? (draft ?? questions) : questions
  const save = useMutation({
    mutationFn: (next: EventFeedbackQuestion[]) =>
      updateEventFeedbackQuestions(eventId, next),
    onSuccess: (event) => {
      queryClient.setQueryData(eventKeys.detail(eventId), event)
      setDraft(null)
      toast.success("Feedback questions saved.")
      void queryClient.invalidateQueries({
        queryKey: eventKeys.detail(eventId),
      })
    },
  })
  const editing = canEdit && edit !== null
  const busy = editing || save.isPending
  const add = (
    <Button
      type="button"
      disabled={busy || displayed.length >= questionLimit}
      onClick={() =>
        setEdit({
          isNew: true,
          question: {
            id: crypto.randomUUID(),
            prompt: "",
            response_type: "SINGLE_CHOICE",
            required: true,
            options: ["", ""],
            rating_max: 5,
          },
        })
      }
    >
      <Plus /> Add question
    </Button>
  )

  function move(index: number, offset: -1 | 1) {
    const next = [...displayed]
    const [question] = next.splice(index, 1)
    next.splice(index + offset, 0, question)
    setDraft(next)
  }

  function renderEditor(current: NonNullable<typeof edit>) {
    return (
      <EventQuestionEditor
        key={current.question.id}
        question={current.question}
        isNew={current.isNew}
        onCancel={() => setEdit(null)}
        onApply={(updated) => {
          setDraft(
            current.isNew
              ? [...displayed, updated]
              : displayed.map((item) =>
                  item.id === updated.id ? updated : item
                )
          )
          setEdit(null)
        }}
      />
    )
  }

  return (
    <div className="space-y-7">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold">Feedback questions</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {locked
              ? "Questions are locked because feedback has been submitted."
              : canEdit
                ? "Edit the questionnaire before the first response is submitted."
                : "Questions shown on the event feedback form."}
          </p>
        </div>
        {canEdit && displayed.length > 0 && add}
      </div>
      <div className="space-y-4">
        {displayed.map((question, index) =>
          editing && edit.question.id === question.id ? (
            renderEditor(edit)
          ) : (
            <FeedbackQuestionCard
              key={question.id}
              number={index + 1}
              prompt={question.prompt}
              format={eventFeedbackFormats[question.response_type]}
              required={question.required}
              actions={
                canEdit && (
                  <>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Move question ${index + 1} up`}
                      disabled={busy || index === 0}
                      onClick={() => move(index, -1)}
                    >
                      <ArrowUp />
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Move question ${index + 1} down`}
                      disabled={busy || index === displayed.length - 1}
                      onClick={() => move(index, 1)}
                    >
                      <ArrowDown />
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Edit question ${index + 1}`}
                      disabled={busy}
                      onClick={() => setEdit({ question, isNew: false })}
                    >
                      <Pencil />
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Duplicate question ${index + 1}`}
                      disabled={busy || displayed.length >= questionLimit}
                      onClick={() => {
                        const next = [...displayed]
                        next.splice(index + 1, 0, {
                          ...question,
                          id: crypto.randomUUID(),
                        })
                        setDraft(next)
                      }}
                    >
                      <Copy />
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Remove question ${index + 1}`}
                      disabled={busy}
                      onClick={() =>
                        setDraft(
                          displayed.filter((item) => item.id !== question.id)
                        )
                      }
                    >
                      <Trash2 />
                    </Button>
                  </>
                )
              }
            >
              <QuestionPreview question={question} />
            </FeedbackQuestionCard>
          )
        )}
        {editing && edit.isNew && renderEditor(edit)}
        {!displayed.length && !editing && (
          <EmptyState
            icon={MessageSquareText}
            title="No feedback questions"
            description={
              canEdit
                ? "Add a question to build the feedback form."
                : "No questions have been added for this event."
            }
            className="border-0"
            action={canEdit && add}
          />
        )}
      </div>
      {canEdit && draft && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
          <p
            role={save.isError ? "alert" : undefined}
            className={
              save.isError
                ? "text-sm text-destructive"
                : "text-sm text-muted-foreground"
            }
          >
            {save.isError ? save.error.message : "Unsaved changes"}
          </p>
          <div className="ml-auto flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => {
                setDraft(null)
                save.reset()
              }}
            >
              Discard changes
            </Button>
            <Button
              type="button"
              loading={save.isPending}
              disabled={editing}
              onClick={() => save.mutate(draft)}
            >
              Save questions
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
