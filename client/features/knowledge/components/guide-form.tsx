"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { CircleAlert, ExternalLink } from "lucide-react"
import { toast } from "sonner"
import { FormActions } from "@/components/form-actions"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { useFormChanges } from "@/hooks/use-form-changes"
import { restoreGuide, updateGuide } from "../api/guide-api"
import { useKnowledgeAction } from "../hooks/use-knowledge"
import { formatDay } from "../lib/wording"
import type { Guide } from "../types/guide"
import { RestoreGuideDialog } from "./restore-guide-dialog"

/** Reads `guide` once, so a background refresh never replaces unsaved work. */
export function GuideForm({
  guide: current,
  canManage,
  onSaved,
}: {
  guide: Guide
  canManage: boolean
  onSaved: (guide: Guide) => void
}) {
  const [guide] = useState(current)
  const [title, setTitle] = useState(guide.title)
  const [content, setContent] = useState(guide.content)
  const [active, setActive] = useState(guide.is_active)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [restoring, setRestoring] = useState(false)
  const changes = useFormChanges({ title, content, active }, (values) => {
    setTitle(values.title)
    setContent(values.content)
    setActive(values.active)
    setErrors({})
  })
  const save = useKnowledgeAction(
    (input: Pick<Guide, "title" | "content" | "is_active">) =>
      updateGuide(guide.id, { ...input, revision: guide.revision }),
    "Guide saved. Vimo uses it from the next question.",
    onSaved
  )
  const restore = useKnowledgeAction(
    () => restoreGuide(guide.id, guide.revision),
    "Vimo uses the VMIS text again.",
    onSaved
  )
  const busy = save.isPending || restore.isPending
  const locked = busy || !canManage

  function submit(event: FormEvent) {
    event.preventDefault()
    const next: Record<string, string> = {}
    if (title.trim().length < 3)
      next.title = "Enter a title of at least 3 characters."
    if (content.trim().length < 20)
      next.content = "Write at least 20 characters."
    setErrors(next)
    if (Object.keys(next).length)
      toast.error("Please correct the highlighted fields.")
    else
      save.mutate({
        title: title.trim(),
        content: content.trim(),
        is_active: active,
      })
  }

  return (
    <form className="space-y-6" onSubmit={submit} noValidate>
      {guide.has_update && (
        <Alert role="status">
          <CircleAlert aria-hidden="true" />
          <AlertTitle>VMIS has a newer text for this guide</AlertTitle>
          <AlertDescription>
            <p>
              Vimo still uses the edited text. Compare it with the VMIS text
              below, because the page may work differently now.
            </p>
            {canManage && (
              <div className="mt-3 flex flex-wrap gap-2">
                <Button
                  type="button"
                  size="sm"
                  disabled={busy}
                  onClick={() => setRestoring(true)}
                >
                  Use the VMIS text
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  loading={save.isPending}
                  disabled={busy || changes.dirty}
                  onClick={() => save.mutate(guide)}
                >
                  Keep the edited text
                </Button>
              </div>
            )}
          </AlertDescription>
        </Alert>
      )}

      <div className="flex items-center justify-between gap-4 rounded-lg border bg-card p-4">
        <div className="min-w-0">
          <Label htmlFor="guide-active">Vimo uses this guide</Label>
          <p
            id="guide-active-help"
            className="mt-1 text-xs text-muted-foreground"
          >
            When this is off, Vimo says it does not know how to do this.
          </p>
        </div>
        <Switch
          id="guide-active"
          aria-describedby="guide-active-help"
          checked={active}
          disabled={locked}
          onCheckedChange={setActive}
        />
      </div>

      <div className="grid gap-2">
        <Label htmlFor="guide-title">Title *</Label>
        <Input
          id="guide-title"
          value={title}
          maxLength={200}
          disabled={locked}
          aria-required="true"
          aria-invalid={Boolean(errors.title)}
          aria-describedby={errors.title ? "guide-title-error" : undefined}
          onChange={(event) => {
            setTitle(event.target.value)
            setErrors((all) => ({ ...all, title: "" }))
          }}
          className="bg-card"
        />
        {errors.title && (
          <FieldError id="guide-title-error">{errors.title}</FieldError>
        )}
      </div>

      <div className="grid gap-2">
        <Label htmlFor="guide-content">Steps *</Label>
        <Textarea
          id="guide-content"
          value={content}
          rows={8}
          maxLength={3000}
          disabled={locked}
          aria-required="true"
          aria-invalid={Boolean(errors.content)}
          aria-describedby={
            errors.content ? "guide-content-error" : "guide-content-help"
          }
          onChange={(event) => {
            setContent(event.target.value)
            setErrors((all) => ({ ...all, content: "" }))
          }}
          className="min-h-40 resize-y bg-card"
        />
        {errors.content ? (
          <FieldError id="guide-content-error">{errors.content}</FieldError>
        ) : (
          <p id="guide-content-help" className="text-xs text-muted-foreground">
            Name the page, the buttons and the order. Vimo answers from what is
            written here.
          </p>
        )}
      </div>

      <dl className="grid gap-4 border-t pt-6 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-muted-foreground">Page Vimo links</dt>
          <dd className="mt-1">
            <Link
              href={guide.url}
              target="_blank"
              className="inline-flex items-center gap-1.5 [overflow-wrap:anywhere] underline underline-offset-4"
            >
              Open the page
              <ExternalLink aria-hidden="true" className="size-3.5" />
            </Link>
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Used to answer</dt>
          <dd className="mt-1">
            {guide.limited
              ? "Only people who can open that page"
              : "Everyone who can use Vimo"}
          </dd>
        </div>
        {guide.updated_at && (
          <div>
            <dt className="text-muted-foreground">Last changed</dt>
            <dd className="mt-1">
              {formatDay(guide.updated_at)}
              {guide.updated_by_name && ` by ${guide.updated_by_name}`}
            </dd>
          </div>
        )}
      </dl>

      {guide.is_edited && (
        <section className="space-y-3 border-t pt-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-semibold">VMIS text</h2>
            {canManage && !guide.has_update && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={busy}
                onClick={() => setRestoring(true)}
              >
                Use the VMIS text
              </Button>
            )}
          </div>
          <div className="rounded-lg border bg-card p-4 text-sm">
            <p className="font-medium">{guide.original_title}</p>
            <p className="mt-1 text-muted-foreground">
              {guide.original_content}
            </p>
          </div>
        </section>
      )}

      <FormActions changes={changes} pending={save.isPending} />
      <RestoreGuideDialog
        open={restoring}
        pending={restore.isPending}
        onClose={() => setRestoring(false)}
        onConfirm={() =>
          restore.mutate(undefined, { onSettled: () => setRestoring(false) })
        }
      />
    </form>
  )
}
