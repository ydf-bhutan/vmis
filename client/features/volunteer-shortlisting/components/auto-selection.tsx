"use client"

import { useId, useImperativeHandle, useState, type Ref } from "react"
import { useMutation } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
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
import { Separator } from "@/components/ui/separator"
import { ApiError } from "@/lib/api/http"
import { useManagementQuery } from "@/features/management/hooks/use-management-mutation"
import {
  applySelection,
  downloadSelectionReport,
  previewSelection,
} from "../api/shortlists-api"
import {
  waitlistedCount,
  type RankingPreferences,
  type RankingSignal,
  type SelectionPolicy,
  type SelectionPreview,
  type SelectionRun,
  type ShortlistChatHistory,
} from "../types"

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
  gender: "Gender",
  min_events: "Minimum attended events",
}

export const rankingLabels: Record<RankingSignal, string> = {
  verified_hours: "Most verified participation hours",
  attended_events: "Most events attended",
  preferred_location: "Preferred location",
  event_threshold: "Preferred event attendance",
}

const manualRanking = ["verified_hours", "attended_events"] as const

export function rankingDescription(
  ranking: RankingSignal[],
  labels?: Record<string, string>
) {
  return ranking
    .map((signal) => {
      const value = labels?.[signal]
      if (signal === "event_threshold" && value)
        return `At least ${value} attended events`
      return value
        ? `${rankingLabels[signal]} (${value})`
        : rankingLabels[signal]
    })
    .join(", then ")
}

export type SelectionReviewHandle = { submit: (text: string) => boolean }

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

function CutoffTie({
  title,
  places,
  count,
  candidates,
  choices,
  delegated,
  disabled,
  onChange,
  delegateLabel = "Use earliest volunteer enrollment, then record order for exact matches.",
}: {
  title: string
  places: number
  count: number
  candidates: NonNullable<SelectionPreview["tie_candidates"]>
  choices: string[]
  delegated: boolean
  disabled: boolean
  onChange: (choices: string[], delegated: boolean) => void
  delegateLabel?: string
}) {
  return (
    <fieldset className="grid min-w-0 gap-3" disabled={disabled}>
      <legend className="mb-1 font-semibold">{title}</legend>
      <div className="space-y-1">
        <p>
          {count} volunteers have the same ranking. Choose {places} for the{" "}
          remaining {places === 1 ? "place" : "places"}.
        </p>
        <p className="text-muted-foreground" aria-live="polite">
          {delegated
            ? "Decision delegated"
            : `${choices.length} of ${places} chosen`}
        </p>
      </div>
      {count > candidates.length && (
        <p className="text-muted-foreground">
          Showing {candidates.length} tied volunteers. Use the enrollment rule
          for the full group or refine the criteria.
        </p>
      )}
      <div className="max-h-56 space-y-1 overflow-y-auto">
        {candidates.map((candidate) => {
          const checked = choices.includes(candidate.id)
          return (
            <Label
              key={candidate.id}
              className="min-w-0 items-start gap-3 rounded-md px-2 py-2 leading-normal hover:bg-muted/60"
            >
              <Checkbox
                checked={checked}
                disabled={!checked && choices.length >= places}
                onCheckedChange={(next) =>
                  onChange(
                    next
                      ? [...choices, candidate.id]
                      : choices.filter((id) => id !== candidate.id),
                    false
                  )
                }
              />
              <span className="wrap-anywhere">
                {candidate.name === candidate.username ? (
                  `@${candidate.username}`
                ) : (
                  <>
                    {candidate.name}{" "}
                    <span className="text-muted-foreground">
                      @{candidate.username}
                    </span>
                  </>
                )}
              </span>
            </Label>
          )
        })}
      </div>
      <Label className="items-start gap-3 rounded-md bg-muted/50 p-3 leading-normal">
        <Checkbox
          checked={delegated}
          onCheckedChange={(checked) => onChange([], checked)}
        />
        <span>{delegateLabel}</span>
      </Label>
    </fieldset>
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
  restoredPolicy,
  reviewRef,
  allowEvidenceRanking = true,
}: {
  id: string
  version: number
  previousRunId?: string
  criteria: Record<string, string>
  criteriaLabels?: Record<string, string>
  disabled: boolean
  onApplied: (result: SelectionRun) => void
  draft?: {
    method?: SelectionRun["method"]
    capacity?: number
    waitlistCapacity?: number
    ranking?: RankingSignal[]
    preferences?: RankingPreferences
    preferenceLabels?: Record<string, string>
  }
  inline?: boolean
  onDismissDraft?: () => void
  history?: ShortlistChatHistory
  restoredPolicy?: SelectionPolicy
  reviewRef?: Ref<SelectionReviewHandle>
  allowEvidenceRanking?: boolean
}) {
  const [open, setOpen] = useState(!!draft)
  const [method, setMethod] = useState<SelectionRun["method"]>(
    draft?.method === "ranked" ? "ranked" : "all"
  )
  const [capacity, setCapacity] = useState(draft?.capacity?.toString() ?? "")
  const [waitlistCapacity, setWaitlistCapacity] = useState(
    draft?.waitlistCapacity?.toString() ?? ""
  )
  const [ranking, setRanking] = useState<RankingSignal[]>(draft?.ranking ?? [])
  const [choices, setChoices] = useState<string[]>([])
  const [delegate, setDelegate] = useState(false)
  const [waitlistChoices, setWaitlistChoices] = useState<string[]>([])
  const [delegateWaitlist, setDelegateWaitlist] = useState(false)
  const [dismissedRestore, setDismissedRestore] = useState(false)
  const idPrefix = useId()
  const [restoredRunId] = useState(() => crypto.randomUUID())
  const [reviewed, setReview] = useState<{
    policy: SelectionPolicy
    preview: SelectionPreview
    runId: string
  } | null>(null)
  const restored = useManagementQuery({
    queryKey: [
      "management",
      "volunteer-shortlists",
      "preview",
      id,
      restoredPolicy,
    ],
    enabled: !!restoredPolicy && !dismissedRestore && !reviewed,
    queryFn: () => previewSelection(id, restoredPolicy!),
  })
  const review =
    reviewed ??
    (restoredPolicy && !dismissedRestore && restored.data
      ? { policy: restoredPolicy, preview: restored.data, runId: restoredRunId }
      : null)
  const tiePlaces = review?.preview.tie_places ?? 0
  const tieCount = review?.preview.tie_count ?? 0
  const tieCandidates = review?.preview.tie_candidates ?? []
  const waitlistPlaces = review?.preview.waitlist_tie_places ?? 0
  const waitlistCandidates = review?.preview.waitlist_tie_candidates ?? []
  const waitlistTieCount = review?.preview.waitlist_tie_count ?? 0
  const sharedTie =
    !!waitlistCandidates.length &&
    waitlistCandidates.some((person) =>
      tieCandidates.some(({ id }) => id === person.id)
    )
  const autoWaitlist = sharedTie && delegate
  const primaryResolved = !tiePlaces || delegate || choices.length === tiePlaces
  const tieResolved =
    primaryResolved &&
    (!waitlistPlaces ||
      autoWaitlist ||
      delegateWaitlist ||
      waitlistChoices.length === waitlistPlaces)
  const remainingCandidates = waitlistCandidates.filter(
    ({ id }) => !choices.includes(id)
  )

  function decidePrimary(nextChoices: string[], delegated: boolean) {
    setChoices(nextChoices)
    setDelegate(delegated)
    if (sharedTie) {
      setWaitlistChoices([])
      setDelegateWaitlist(false)
    }
  }

  function decideWaitlist(nextChoices: string[], delegated: boolean) {
    setWaitlistChoices(nextChoices)
    setDelegateWaitlist(delegated)
  }

  function resetTie() {
    setChoices([])
    setDelegate(false)
    decideWaitlist([], false)
  }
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
    onSuccess: (result) => {
      resetTie()
      setReview(result)
    },
  })
  const apply = useMutation({
    mutationFn: async (run: NonNullable<typeof review>) => {
      const reference = history?.reference(run.runId)
      const tie =
        tiePlaces || waitlistPlaces
          ? {
              ...(tiePlaces && {
                tie_choices: choices,
                delegate_tie: delegate,
              }),
              ...(waitlistPlaces && {
                waitlist_tie_choices: autoWaitlist ? [] : waitlistChoices,
                delegate_waitlist_tie: autoWaitlist || delegateWaitlist,
              }),
            }
          : undefined
      const result = await applySelection(
        id,
        run.policy,
        run.runId,
        run.preview.digest,
        reference,
        tie
      )
      if (reference) history?.saved(reference)
      return result
    },
    onSuccess: (result) => {
      dismiss()
      onApplied(result)
    },
  })
  const pending =
    preview.isPending ||
    apply.isPending ||
    (!!restoredPolicy && !dismissedRestore && restored.isFetching)
  const error =
    apply.error ?? preview.error ?? (!dismissedRestore ? restored.error : null)
  useImperativeHandle(reviewRef, () => ({
    submit(text) {
      if (pending) return false
      if (/^(?:please )?(?:retry|try again)[.!]?$/i.test(text)) {
        if (preview.isError && preview.variables) {
          preview.mutate(preview.variables)
          return true
        }
        if (restored.isError && !dismissedRestore) {
          void restored.refetch()
          return true
        }
        if (review && apply.isError && tieResolved) {
          if (apply.error instanceof ApiError && apply.error.status === 409) {
            apply.reset()
            preview.mutate(review.policy)
          } else {
            apply.mutate(review)
          }
          return true
        }
      }
      if (!review) return false
      if (
        /^(?:please )?(?:(?:confirm|save|run)(?: (?:the )?selection)?|go ahead|proceed)[.!]?$/i.test(
          text
        )
      ) {
        if (tieResolved && review.preview.selected_count > 0)
          apply.mutate(review)
        else document.getElementById(`${idPrefix}-review-guidance`)?.focus()
        return true
      }
      const useWaitlist = primaryResolved && !!waitlistPlaces && !autoWaitlist
      const candidatesForTie = useWaitlist ? remainingCandidates : tieCandidates
      const places = useWaitlist ? waitlistPlaces : tiePlaces
      if (!places) return false
      const decide = useWaitlist ? decideWaitlist : decidePrimary
      if (
        /^(?:please )?(?:you decide|decide for me|break the tie)[.!]?$/i.test(
          text
        )
      ) {
        decide([], true)
        return true
      }
      const match = /^(?:choose|select|pick)\s+(.+)$/i.exec(text)
      if (!match) return false
      const names = match[1].replace(/[.!]$/, "").split(/\s*,\s*|\s+and\s+/i)
      const candidates = names.map((name) =>
        candidatesForTie.filter((person) =>
          [person.name, person.username, `@${person.username}`].some(
            (value) => value.toLowerCase() === name.toLowerCase()
          )
        )
      )
      if (
        candidates.some((matches) => matches.length !== 1) ||
        names.length > places
      )
        return false
      decide([...new Set(candidates.map(([person]) => person.id))], false)
      return true
    },
  }))

  const Footer = inline ? "div" : DialogFooter
  const form = (
    <form
      className="grid gap-4"
      onSubmit={(event) => {
        event.preventDefault()
        if (review) {
          if (tieResolved && review.preview.selected_count > 0)
            apply.mutate(review)
          return
        }
        preview.mutate({
          version,
          ...(previousRunId ? { previous_run_id: previousRunId } : {}),
          method,
          capacity: method === "ranked" ? Number(capacity) : null,
          ...(method === "ranked" && waitlistCapacity !== ""
            ? { waitlist_capacity: Number(waitlistCapacity) }
            : {}),
          criteria,
          rationale: "",
          ranking: method === "ranked" ? ranking : [],
          ...(method === "ranked" && draft?.preferences
            ? { preferences: draft.preferences }
            : {}),
        })
      }}
    >
      {review ? (
        <div className="grid gap-4">
          <div className="space-y-1">
            <p className="font-medium">Selection overview</p>
            <p className="text-muted-foreground">
              {review.policy.method === "ranked"
                ? "Ranked by recorded evidence"
                : "All eligible volunteers"}
            </p>
            <p>
              {review.preview.eligible_count} eligible,{" "}
              {review.preview.selected_count} selected,{" "}
              {review.preview.waitlisted_count ??
                review.preview.eligible_count -
                  review.preview.selected_count}{" "}
              waitlisted
            </p>
            {review.policy.capacity !== null &&
              review.policy.capacity > review.preview.selected_count && (
                <p>
                  {review.policy.capacity} places,{" "}
                  {review.policy.capacity - review.preview.selected_count}{" "}
                  unfilled
                </p>
              )}
            {review.policy.waitlist_capacity != null &&
              review.policy.waitlist_capacity >
                (review.preview.waitlisted_count ?? 0) && (
                <p>
                  {review.policy.waitlist_capacity -
                    (review.preview.waitlisted_count ?? 0)}{" "}
                  waitlist places unfilled
                </p>
              )}
            {!review.preview.selected_count && (
              <p>No volunteers match these criteria. Go back to change them.</p>
            )}
            {!!review.preview.missing_evidence_count && (
              <p className="text-muted-foreground">
                {review.preview.missing_evidence_count} in scope are missing
                evidence for at least one requirement.
              </p>
            )}
          </div>
          <Separator />
          <div className="space-y-2">
            <p className="font-medium">Criteria and ranking</p>
            <CriteriaList labels={review.preview.criteria_labels} />
            {!!review.preview.ranking?.length && (
              <p>
                Priority:{" "}
                {rankingDescription(
                  review.preview.ranking,
                  review.preview.preference_labels
                )}
              </p>
            )}
          </div>
          {(tiePlaces > 0 || waitlistPlaces > 0) && <Separator />}
          {tiePlaces > 0 && (
            <CutoffTie
              title="Tie for selection"
              places={tiePlaces}
              count={tieCount}
              candidates={tieCandidates}
              choices={choices}
              delegated={delegate}
              disabled={pending}
              onChange={decidePrimary}
              delegateLabel={
                sharedTie
                  ? "Use earliest enrollment for both cutoffs, then record order for exact matches."
                  : undefined
              }
            />
          )}
          {waitlistPlaces > 0 &&
            (autoWaitlist ? (
              <p>The enrollment rule also fills the tied waitlist places.</p>
            ) : sharedTie && !primaryResolved ? (
              <p>
                Resolve the selection tie first to see who can fill the tied
                waitlist places.
              </p>
            ) : (
              <CutoffTie
                title="Tie for the waitlist"
                places={waitlistPlaces}
                count={waitlistTieCount - (sharedTie ? choices.length : 0)}
                candidates={remainingCandidates}
                choices={waitlistChoices}
                delegated={delegateWaitlist}
                disabled={pending}
                onChange={decideWaitlist}
              />
            ))}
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
              <RadioGroupItem value="ranked" /> Rank volunteers
            </Label>
            <Label>
              <RadioGroupItem value="all" /> Select all eligible
            </Label>
          </RadioGroup>
          {method === "ranked" && (
            <div className="grid gap-2">
              <Label htmlFor={`${idPrefix}-capacity`}>Number of places</Label>
              <Input
                id={`${idPrefix}-capacity`}
                type="number"
                min={1}
                max={5000}
                required
                value={capacity}
                onChange={(event) => setCapacity(event.target.value)}
              />
              <Label htmlFor={`${idPrefix}-waitlist`}>
                Waitlist limit (optional)
              </Label>
              <Input
                id={`${idPrefix}-waitlist`}
                type="number"
                min={0}
                max={5000}
                value={waitlistCapacity}
                onChange={(event) => setWaitlistCapacity(event.target.value)}
                aria-describedby={`${idPrefix}-waitlist-hint`}
              />
              <p
                id={`${idPrefix}-waitlist-hint`}
                className="text-muted-foreground"
              >
                Leave blank to waitlist all remaining matches. Enter 0 for no
                waitlist.
              </p>
              {allowEvidenceRanking && (
                <fieldset className="grid gap-2">
                  <legend className="mb-2 text-sm font-medium">
                    Ranking priorities
                  </legend>
                  {manualRanking.map((signal) => (
                    <Label key={signal}>
                      <Checkbox
                        checked={ranking.includes(signal)}
                        onCheckedChange={(checked) =>
                          setRanking((current) =>
                            checked
                              ? [...current, signal]
                              : current.filter((value) => value !== signal)
                          )
                        }
                      />
                      {rankingLabels[signal]}
                    </Label>
                  ))}
                  {ranking.length > 0 && (
                    <p className="text-muted-foreground">
                      {rankingDescription(ranking, draft?.preferenceLabels)}
                    </p>
                  )}
                </fieldset>
              )}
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
              setDismissedRestore(true)
              resetTie()
            } else {
              dismiss()
            }
          }}
        >
          {review ? "Back" : "Cancel"}
        </Button>
        <Button
          type="submit"
          disabled={
            pending || !tieResolved || review?.preview.selected_count === 0
          }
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
          <p
            id={`${idPrefix}-review-guidance`}
            tabIndex={-1}
            className="text-sm font-medium"
          >
            {!review.preview.selected_count
              ? "No selection to save"
              : tieResolved
                ? "Review the matches before saving this selection."
                : "Resolve the tied places before saving this selection."}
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
                ? "Saving this selection replaces the current shortlist members."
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
  version,
}: {
  id: string
} & (
  { run: SelectionRun; version?: never } | { run?: never; version: number }
)) {
  const download = useMutation({
    mutationFn: async () => {
      const blob = await downloadSelectionReport(id, run?.id)
      const url = URL.createObjectURL(blob)
      const link = document.createElement("a")
      link.href = url
      link.download = run
        ? `volunteer-selection-${run.id}.pdf`
        : `volunteer-shortlist-${id}-v${version}.pdf`
      document.body.append(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    },
  })
  return (
    <div className="flex flex-wrap items-center gap-3">
      {run && (
        <p className="text-sm">
          {run.selected_count} selected, {waitlistedCount(run)} waitlisted
          {" · "}
          <time dateTime={run.applied_at}>
            {new Intl.DateTimeFormat(undefined, {
              dateStyle: "medium",
              timeStyle: "short",
            }).format(new Date(run.applied_at))}
          </time>
        </p>
      )}
      <Button
        variant="outline"
        disabled={download.isPending}
        onClick={() => download.mutate()}
      >
        {download.isPending
          ? "Preparing PDF..."
          : run
            ? "Download selection PDF"
            : "Download current shortlist PDF"}
      </Button>
      {download.error && (
        <p role="alert" className="text-sm text-destructive">
          {download.error.message}
        </p>
      )}
    </div>
  )
}
