"use client"

import { useState, type SetStateAction } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  ArrowDown,
  ArrowUp,
  MessageSquareText,
  Pencil,
  Plus,
  Settings2,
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
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import {
  Choice,
  QueryState,
} from "@/features/locations/components/management-controls"
import { publishFeedbackSettings, saveFeedbackSettings } from "../api"
import { feedbackKeys, useFeedbackSettings } from "../hooks"
import type { FeedbackQuestionDraft, FeedbackQuestionType } from "../types"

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
}

function QuestionDialog({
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
  return (
    <Dialog open onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>
            {question ? "Edit question" : "Add question"}
          </DialogTitle>
          <DialogDescription>
            Choose how this question appears on the feedback form.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <Choice
            label="Answer format"
            value={value.question_type}
            onChange={(next) => {
              const questionType = next as FeedbackQuestionType
              setValue((current) => ({
                ...current,
                question_type: questionType,
                text_limit:
                  questionType === "TEXT"
                    ? Math.min(current.text_limit ?? 1000, 1000)
                    : null,
                metric_key:
                  questionType === "RATING" ? current.metric_key : null,
              }))
            }}
            options={[
              { value: "RATING", label: "Rating" },
              { value: "TEXT", label: "Written response" },
            ]}
          />
          <div className="space-y-2">
            <Label htmlFor="feedback-question-prompt">Question</Label>
            <Textarea
              id="feedback-question-prompt"
              value={value.prompt}
              maxLength={500}
              rows={3}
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
          {value.question_type === "TEXT" && (
            <div className="space-y-2">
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
          <div className="flex items-start justify-between gap-5">
            <div>
              <Label htmlFor="feedback-question-required">
                Answer required
              </Label>
              <p className="text-sm text-muted-foreground">
                Users must answer before submitting.
              </p>
            </div>
            <Switch
              id="feedback-question-required"
              checked={value.is_required}
              onCheckedChange={(is_required) =>
                setValue((current) => ({ ...current, is_required }))
              }
            />
          </div>
          <div className="flex items-start justify-between gap-5">
            <div>
              <Label htmlFor="feedback-question-active">
                Show this question
              </Label>
              <p className="text-sm text-muted-foreground">
                Turn off to hide it from the feedback form.
              </p>
            </div>
            <Switch
              id="feedback-question-active"
              checked={value.is_active}
              onCheckedChange={(is_active) =>
                setValue((current) => ({ ...current, is_active }))
              }
            />
          </div>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
        </div>
        <DialogFooter>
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
                value.question_type === "TEXT" &&
                ((value.text_limit ?? 0) < 1 || (value.text_limit ?? 0) > 1000)
              )
                return setError("Character limit must be between 1 and 1,000.")
              onSave({
                ...value,
                prompt,
                question_key: value.question_key || crypto.randomUUID(),
              })
            }}
          >
            {question ? "Update question" : "Add question"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export function FeedbackSettingsPage() {
  const query = useFeedbackSettings()
  const cache = useQueryClient()
  const [local, setLocal] = useState<{
    sourceVersion: number
    questions: FeedbackQuestionDraft[]
  } | null>(null)
  const [editing, setEditing] = useState<number | "new" | null>(null)
  const [deleting, setDeleting] = useState<number | null>(null)
  const sourceVersion = query.data?.editable_version ?? 0
  const serverQuestions =
    query.data?.questions.map((question) => ({ ...question })) ?? []
  const questions =
    local?.sourceVersion === sourceVersion ? local.questions : serverQuestions
  function setQuestions(update: SetStateAction<FeedbackQuestionDraft[]>): void {
    setLocal((current) => {
      const base =
        current?.sourceVersion === sourceVersion
          ? current.questions
          : serverQuestions
      return {
        sourceVersion,
        questions: typeof update === "function" ? update(base) : update,
      }
    })
  }
  const refresh = async () => {
    await cache.invalidateQueries({ queryKey: feedbackKeys })
  }
  const saveMutation = useMutation({
    mutationFn: async () => {
      const saved = await saveFeedbackSettings(
        query.data!.editable_version,
        questions
      )
      return publishFeedbackSettings(saved.editable_version)
    },
    onSuccess: async () => {
      toast.success("Feedback form updated.")
      setLocal(null)
      await refresh()
    },
    onError: (error) => toast.error(error.message),
  })
  const busy = saveMutation.isPending
  const hasLocalChanges = local?.sourceVersion === sourceVersion
  const hasChanges =
    Boolean(hasLocalChanges) || Boolean(query.data?.has_unpublished_changes)

  if (query.isPending)
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <PageTitle icon={Settings2}>Feedback settings</PageTitle>
        <div className="mt-7 space-y-4">
          {[1, 2, 3].map((item) => (
            <Skeleton key={item} className="h-28" />
          ))}
        </div>
      </main>
    )
  if (query.isError)
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <PageTitle icon={Settings2}>Feedback settings</PageTitle>
        <div className="mt-6">
          <QueryState error={query.error} retry={() => void query.refetch()} />
        </div>
      </main>
    )

  function move(index: number, offset: number) {
    const target = index + offset
    if (target < 0 || target >= questions.length) return
    setQuestions((current) => {
      const next = [...current]
      ;[next[index], next[target]] = [next[target], next[index]]
      return next.map((question, position) => ({
        ...question,
        position: position + 1,
      }))
    })
  }

  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <PageTitle icon={Settings2}>Feedback settings</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage the questions shown on the feedback form.
          </p>
        </div>
        {questions.length > 0 && (
          <Button onClick={() => setEditing("new")}>
            <Plus className="size-4" /> Add question
          </Button>
        )}
      </div>
      <div className="mt-7 overflow-hidden rounded-lg border bg-card">
        {questions.length ? (
          <div className="divide-y">
            {questions.map((question, index) => (
              <section key={question.question_key} className="p-4 sm:p-5">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                  <h2 className="min-w-0 font-medium">
                    {index + 1}. {question.prompt}
                  </h2>
                  <div className="flex shrink-0 gap-1">
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label="Move question up"
                      disabled={index === 0 || busy}
                      onClick={() => move(index, -1)}
                    >
                      <ArrowUp />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label="Move question down"
                      disabled={index === questions.length - 1 || busy}
                      onClick={() => move(index, 1)}
                    >
                      <ArrowDown />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label="Edit question"
                      disabled={busy}
                      onClick={() => setEditing(index)}
                    >
                      <Pencil />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label="Remove question"
                      disabled={busy}
                      onClick={() => setDeleting(index)}
                    >
                      <Trash2 />
                    </Button>
                  </div>
                </div>
              </section>
            ))}
          </div>
        ) : (
          <EmptyState
            icon={MessageSquareText}
            title="No feedback questions"
            description="Add a question to build the feedback form."
            className="border-0"
            action={
              <Button onClick={() => setEditing("new")}>
                <Plus className="size-4" /> Add question
              </Button>
            }
          />
        )}
      </div>
      {hasChanges && (
        <div className="mt-6 flex justify-end">
          <Button
            disabled={busy || !questions.some((question) => question.is_active)}
            onClick={() => saveMutation.mutate()}
          >
            {saveMutation.isPending ? "Saving..." : "Save changes"}
          </Button>
        </div>
      )}
      {editing !== null && (
        <QuestionDialog
          key={editing === "new" ? "new" : questions[editing]?.question_key}
          question={typeof editing === "number" ? questions[editing] : null}
          onClose={() => setEditing(null)}
          onSave={(question) => {
            setQuestions((current) =>
              typeof editing === "number"
                ? current.map((item, index) =>
                    index === editing ? question : item
                  )
                : [...current, { ...question, position: current.length + 1 }]
            )
            setEditing(null)
          }}
        />
      )}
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
                  setQuestions((current) =>
                    current
                      .filter((_, index) => index !== deleting)
                      .map((question, index) => ({
                        ...question,
                        position: index + 1,
                      }))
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
    </main>
  )
}
