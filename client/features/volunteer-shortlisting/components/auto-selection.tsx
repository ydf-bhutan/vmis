"use client"

import { useState } from "react"
import { useMutation } from "@tanstack/react-query"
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
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Textarea } from "@/components/ui/textarea"
import { ApiError } from "@/lib/api/http"
import {
  applySelection,
  downloadSelectionReport,
  previewSelection,
} from "../api/shortlists-api"
import type { SelectionPolicy, SelectionPreview, SelectionRun, ShortlistChatHistory } from "../types"

const criteriaNames: Record<string, string> = {
  country_id: "Country",
  location_id: "Location",
  organization_id: "Organization / Institution",
  qualification_id: "Qualification",
  skill_id: "Approved skill",
  min_age: "Minimum age",
  max_age: "Maximum age",
  min_hours: "Minimum verified hours",
  max_hours: "Maximum verified hours",
}

export function CriteriaList({ labels }: { labels: Record<string, string> }) {
  if (Object.keys(labels).length === 0)
    return <p>All active volunteers in your scope.</p>
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
      {Object.entries(labels).map(([key, value]) => (
        <div key={key} className="contents">
          <dt className="font-medium">{criteriaNames[key]}</dt>
          <dd className="wrap-anywhere">{value}</dd>
        </div>
      ))}
    </dl>
  )
}

export function AutoSelection({
  id,
  version,
  previousRunId,
  criteria,
  criteriaLabels = criteria,
  disabled,
  onApplied,
  draft,
  inline = false,
  onDismissDraft,
  history,
}: {
  id: string
  version: number
  previousRunId?: string
  criteria: Record<string, string>
  criteriaLabels?: Record<string, string>
  disabled: boolean
  onApplied: (result: SelectionRun) => void
  draft?: { method?: SelectionRun["method"]; capacity?: number }
  inline?: boolean
  onDismissDraft?: () => void
  history?: ShortlistChatHistory
}) {
  const [open, setOpen] = useState(!!draft)
  const [method, setMethod] = useState<SelectionRun["method"]>(
    draft?.method ?? "draw"
  )
  const [capacity, setCapacity] = useState(draft?.capacity?.toString() ?? "")
  const [rationale, setRationale] = useState("")
  const [review, setReview] = useState<{
    policy: SelectionPolicy
    preview: SelectionPreview
    runId: string
  } | null>(null)
  const reasonCriteria = [
    "country_id",
    "location_id",
    "min_age",
    "max_age",
  ].filter((key) => key in criteria)
  function dismiss() {
    setOpen(false)
    onDismissDraft?.()
  }
  const preview = useMutation({
    mutationFn: async (policy: SelectionPolicy) => {
      const reference = history?.reference()
      const result = reference
        ? await previewSelection(id, policy, reference)
        : await previewSelection(id, policy)
      if (reference) history?.saved(reference)
      return { policy, preview: result, runId: crypto.randomUUID() }
    },
    onSuccess: setReview,
  })
  const apply = useMutation({
    mutationFn: async (run: NonNullable<typeof review>) => {
      const reference = history?.reference(run.runId)
      const result = reference
        ? await applySelection(id, run.policy, run.runId, run.preview.digest, reference)
        : await applySelection(id, run.policy, run.runId, run.preview.digest)
      if (reference) history?.saved(reference)
      return result
    },
    onSuccess: (result) => {
      dismiss()
      onApplied(result)
    },
  })
  const pending = preview.isPending || apply.isPending
  const error = apply.error ?? preview.error

  const Footer = inline ? "div" : DialogFooter
  const form = (
    <form
      className="grid gap-4"
      onSubmit={(event) => {
        event.preventDefault()
        if (review) {
          apply.mutate(review)
          return
        }
        preview.mutate({
          version,
          ...(previousRunId ? { previous_run_id: previousRunId } : {}),
          method,
          capacity: method === "draw" ? Number(capacity) : null,
          criteria,
          rationale,
        })
      }}
    >
      {review ? (
        <div className="grid gap-2">
          <p>
            {review.policy.method === "draw"
              ? "Random draw"
              : "Select all eligible"}
          </p>
          <p>
            {review.preview.eligible_count} eligible,{" "}
            {review.preview.selected_count} selected,{" "}
            {review.preview.eligible_count - review.preview.selected_count}{" "}
            waitlisted
          </p>
          {review.policy.capacity !== null && (
            <p>
              {review.policy.capacity} places,{" "}
              {review.policy.capacity - review.preview.selected_count} unfilled
            </p>
          )}
          {!!review.preview.missing_evidence_count && (
            <p>
              {review.preview.missing_evidence_count} in scope are missing
              evidence for at least one requirement.
            </p>
          )}
          <CriteriaList labels={review.preview.criteria_labels} />
          {review.policy.rationale && (
            <p className="wrap-anywhere">{review.policy.rationale}</p>
          )}
        </div>
      ) : (
        <>
          <CriteriaList labels={criteriaLabels} />
          <RadioGroup
            aria-label="Selection method"
            value={method}
            onValueChange={(value) =>
              setMethod(value as SelectionRun["method"])
            }
          >
            <Label>
              <RadioGroupItem value="draw" /> Random draw with waitlist
            </Label>
            <Label>
              <RadioGroupItem value="all" /> Select all eligible
            </Label>
          </RadioGroup>
          {method === "draw" && (
            <div className="grid gap-2">
              <Label htmlFor="selection-capacity">Number of places</Label>
              <Input
                id="selection-capacity"
                type="number"
                min={1}
                max={5000}
                required
                value={capacity}
                onChange={(event) => setCapacity(event.target.value)}
              />
            </div>
          )}
          {reasonCriteria.length > 0 && (
            <div className="grid gap-2">
              <Label htmlFor="selection-rationale">
                Why are these criteria needed?
              </Label>
              <p
                id="selection-rationale-criteria"
                className="text-muted-foreground"
              >
                {reasonCriteria.map((key) => criteriaNames[key]).join(", ")}
              </p>
              <Textarea
                id="selection-rationale"
                aria-describedby="selection-rationale-criteria"
                required
                maxLength={500}
                value={rationale}
                onChange={(event) => setRationale(event.target.value)}
              />
            </div>
          )}
        </>
      )}
      {error && (
        <p role="alert" className="text-destructive">
          {error instanceof ApiError &&
          error.status === 404 &&
          error.message === "Not Found"
            ? "The selection endpoint is unavailable. Check that the backend is running the current VMIS version."
            : error.message}
        </p>
      )}
      <Footer
        className={inline ? "flex flex-wrap justify-end gap-2" : undefined}
      >
        <Button
          type="button"
          variant="outline"
          disabled={pending}
          onClick={() => {
            if (review) {
              apply.reset()
              setReview(null)
            } else {
              dismiss()
            }
          }}
        >
          {review ? "Back" : "Cancel"}
        </Button>
        <Button
          type="submit"
          disabled={pending || review?.preview.selected_count === 0}
        >
          {pending
            ? "Working..."
            : review
              ? "Run selection"
              : "Preview selection"}
        </Button>
      </Footer>
    </form>
  )

  if (inline) {
    return (
      <div className="grid gap-3">
        {review && (
          <p className="text-sm font-medium">
            Review the matches before saving this selection.
          </p>
        )}
        {form}
      </div>
    )
  }

  return (
    <>
      <Button
        disabled={disabled}
        onClick={() => {
          preview.reset()
          apply.reset()
          setReview(null)
          setOpen(true)
        }}
      >
        Auto-select
      </Button>
      <Dialog
        open={open}
        onOpenChange={(next) => {
          if (!next && !pending) dismiss()
        }}
      >
        <DialogContent
          className="max-h-[90dvh] overflow-y-auto sm:max-w-lg"
          showCloseButton={!pending}
        >
          <DialogHeader>
            <DialogTitle>
              {review ? "Review automatic selection" : "Auto-select volunteers"}
            </DialogTitle>
            <DialogDescription>
              {review
                ? "Running selection saves the result and locks membership for this shortlist."
                : "VMIS applies these criteria to all volunteers in your scope. To change them, close this dialog and edit the shortlist filters."}
            </DialogDescription>
          </DialogHeader>
          {form}
        </DialogContent>
      </Dialog>
    </>
  )
}

export function SelectionReport({
  id,
  run,
}: {
  id: string
  run: SelectionRun
}) {
  const download = useMutation({
    mutationFn: async () => {
      const blob = await downloadSelectionReport(id, run.id)
      const url = URL.createObjectURL(blob)
      const link = document.createElement("a")
      link.href = url
      link.download = `volunteer-selection-${run.id}.pdf`
      document.body.append(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    },
  })
  return (
    <div className="flex flex-wrap items-center gap-3">
      <p className="text-sm">
        {run.selected_count} selected, {run.eligible_count - run.selected_count}{" "}
        waitlisted
        {" · "}
        <time dateTime={run.applied_at}>
          {new Intl.DateTimeFormat(undefined, {
            dateStyle: "medium",
            timeStyle: "short",
          }).format(new Date(run.applied_at))}
        </time>
      </p>
      <Button
        variant="outline"
        disabled={download.isPending}
        onClick={() => download.mutate()}
      >
        {download.isPending ? "Preparing PDF..." : "Download selection PDF"}
      </Button>
      {download.error && (
        <p role="alert" className="text-sm text-destructive">
          {download.error.message}
        </p>
      )}
    </div>
  )
}
