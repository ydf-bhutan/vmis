"use client"

import {
  useCallback,
  useEffect,
  useId,
  useImperativeHandle,
  useRef,
  useState,
  type Ref,
} from "react"
import { ArrowUp, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  InputGroup,
  InputGroupAddon,
  InputGroupTextarea,
} from "@/components/ui/input-group"
import { VimoIcon } from "@/features/assistant/components/vimo-icon"
import {
  VimoReply,
  VimoThinking,
} from "@/features/assistant/components/vimo-reply"
import { SkillPicker } from "@/features/portfolio-records/components/skill-picker"
import { ApiError } from "@/lib/api/http"
import {
  interpretShortlistRequest,
  type ClarificationAnswers,
} from "../api/shortlists-api"
import type {
  RankingPreferences,
  RankingSignal,
  SelectionPolicy,
  SelectionRun,
  ShortlistChatHistory,
} from "../types"
import type { ShortlistKind } from "../lib/routes"
import {
  AutoSelection,
  CriteriaList,
  rankingDescription,
  type SelectionReviewHandle,
} from "./auto-selection"
import { SelectionChatResult } from "./selection-chat-result"

export type VimoProposal = {
  assignmentType?: "ORGANIZATION" | "ADMINISTRATIVE_AREA"
  minHours?: string
  maxHours?: string
  skill?: { id: string; name: string }
  method?: SelectionRun["method"]
  capacity?: number
  waitlistCapacity?: number
  ranking?: RankingSignal[]
  preferences?: RankingPreferences
  preferenceLabels?: Record<string, string>
  reviewRequested?: boolean
  additionalCriteria?: Record<string, string>
  additionalLabels?: Record<string, string>
  needsInput?: boolean
  allowUnfiltered?: boolean
}

export type ShortlistSearch = {
  pathname: string
  id: string
  kind: ShortlistKind
  onApply?: (filters: VimoProposal) => void
  selection?: { version: number; onApplied: (result: SelectionRun) => void }
  existingRun?: SelectionRun
}

const hourOptions = [
  ["minimum", "At least"],
  ["exact", "Exactly"],
  ["maximum", "At most"],
] as const

export type ShortlistClarification = {
  request: string
  amount: string | null
  skills: { id: string; name: string }[]
  chooseCatalogSkill: boolean
  answers: ClarificationAnswers
  question: string
}

type Turn =
  | {
      role: "user" | "assistant"
      content: string
      hidden?: boolean
      proposal?: VimoProposal
    }
  | { role: "result"; run: SelectionRun }

function proposalCriteria(
  proposal: VimoProposal | null
): Record<string, string> {
  return {
    ...proposal?.additionalCriteria,
    ...(proposal?.skill ? { skill_id: proposal.skill.id } : {}),
    ...(proposal?.minHours !== undefined
      ? { min_hours: proposal.minHours }
      : {}),
    ...(proposal?.maxHours !== undefined
      ? { max_hours: proposal.maxHours }
      : {}),
  }
}

function proposalLabels(proposal: VimoProposal | null) {
  return {
    ...proposalCriteria(proposal),
    ...proposal?.additionalLabels,
    ...(proposal?.skill ? { skill_id: proposal.skill.name } : {}),
  }
}

function ProposedCriteria({
  proposal,
  kind,
  selection,
}: {
  proposal: VimoProposal
  kind: ShortlistKind
  selection: boolean
}) {
  const labels = proposalLabels(proposal)
  return (
    <>
      <p className="font-medium">Proposed criteria</p>
      {Object.keys(labels).length > 0 && <CriteriaList labels={labels} />}
      <ul className="space-y-1 text-muted-foreground">
        {proposal.assignmentType && (
          <li>
            {proposal.assignmentType === "ORGANIZATION"
              ? "Cluster coordinator"
              : "Dzongkhag coordinator"}
          </li>
        )}
        {selection && proposal.method === "all" && (
          <li>Select all eligible volunteers</li>
        )}
        {selection && proposal.capacity !== undefined && (
          <li>Rank matches for {proposal.capacity} places</li>
        )}
        {selection && proposal.waitlistCapacity !== undefined && (
          <li>
            {proposal.waitlistCapacity === 0
              ? "No waitlist"
              : `Up to ${proposal.waitlistCapacity} on the waitlist`}
          </li>
        )}
        {!!proposal.ranking?.length && (
          <li>
            Priority:{" "}
            {rankingDescription(proposal.ranking, proposal.preferenceLabels)}
          </li>
        )}
        {Object.keys(labels).length === 0 && !proposal.assignmentType && (
          <li>All active {kind}s in your scope</li>
        )}
      </ul>
    </>
  )
}

export function shortlistProposal(
  intent: Awaited<ReturnType<typeof interpretShortlistRequest>>
): VimoProposal {
  return {
    assignmentType: intent.assignment_type ?? undefined,
    minHours: intent.min_hours ?? undefined,
    maxHours: intent.max_hours ?? undefined,
    skill:
      intent.skill_id && intent.skill_name
        ? { id: intent.skill_id, name: intent.skill_name }
        : undefined,
    method: intent.method ?? undefined,
    capacity: intent.capacity ?? undefined,
    waitlistCapacity: intent.waitlist_capacity ?? undefined,
    ranking: intent.ranking,
    preferences: intent.preferences,
    preferenceLabels: intent.preference_labels,
    reviewRequested: intent.review_requested,
    additionalCriteria: intent.additional_criteria,
    additionalLabels: intent.additional_labels,
    needsInput: intent.needs_input,
    allowUnfiltered: intent.allow_unfiltered,
  }
}

export type ShortlistChatHandle = {
  submit: (text: string) => boolean
}

export function VimoShortlistSearch({
  id,
  kind,
  onApply,
  selection,
  existingRun,
  onChat,
  onClose,
  embedded = false,
  initialRequest = "",
  chatRef,
  onComposerState,
  hideInitialTurn = false,
  history,
  initialProposal,
  shownRunId,
  initialClarification,
  initialUnresolved = false,
  initialPreview,
  onGeneralRequest,
  allowEvidenceRanking,
}: ShortlistSearch & {
  onChat?: () => void
  onClose?: () => void
  embedded?: boolean
  initialRequest?: string
  chatRef?: Ref<ShortlistChatHandle>
  onComposerState?: (state: {
    busy: boolean
    disabled: boolean
    active: boolean
  }) => void
  hideInitialTurn?: boolean
  history?: ShortlistChatHistory
  initialProposal?: VimoProposal
  shownRunId?: string
  initialClarification?: ShortlistClarification
  initialUnresolved?: boolean
  initialPreview?: SelectionPolicy
  onGeneralRequest?: (text: string) => boolean
  allowEvidenceRanking?: boolean
}) {
  const [input, setInput] = useState(initialRequest)
  const composerId = useId()
  const [unresolved, setUnresolved] = useState(initialUnresolved)
  const [startedAt, setStartedAt] = useState<number>()
  const busy = startedAt !== undefined
  const [proposal, setProposal] = useState<VimoProposal | null>(
    initialProposal ?? null
  )
  const [clarification, setClarification] =
    useState<ShortlistClarification | null>(initialClarification ?? null)
  const [turns, setTurns] = useState<Turn[]>([])
  const [completedRun, setRun] = useState<SelectionRun>()
  const [originalRun] = useState(
    existingRun?.id === shownRunId ? undefined : existingRun
  )
  const [initialHistoryId] = useState(() => crypto.randomUUID())
  const run = completedRun ?? existingRun
  const [reviewMethod, setReviewMethod] = useState<
    SelectionRun["method"] | "draft" | null
  >(
    initialPreview || (initialProposal?.reviewRequested && !initialUnresolved)
      ? "draft"
      : null
  )
  const [resumePreview, setResumePreview] = useState(initialPreview)
  const selectionReview = useRef<SelectionReviewHandle>(null)
  const reviewing = reviewMethod !== null
  const pending = useRef<AbortController | null>(null)
  const composer = useRef<HTMLTextAreaElement>(null)
  const chatEnd = useRef<HTMLDivElement>(null)
  const initialStarted = useRef(false)
  const [failedTurn, setFailedTurn] = useState<{
    request: string
    answer?: ClarificationAnswers
    answerLabel?: string
    initial: boolean
    message: string
  }>()
  const example =
    kind === "coordinator"
      ? "Find cluster coordinators with at least 20 verified hours."
      : selection
        ? "Pick two volunteers with at least 20 verified hours."
        : "Find volunteers with at least 20 verified hours."

  useEffect(
    () => () => {
      pending.current?.abort()
      pending.current = null
      initialStarted.current = false
    },
    []
  )
  useEffect(() => {
    chatEnd.current?.scrollIntoView?.({ block: "nearest" })
  }, [turns, proposal, clarification, run, reviewing, busy])

  const find = useCallback(
    async (
      answer?: ClarificationAnswers,
      answerLabel?: string,
      text?: string,
      initial = false,
      retry = false
    ) => {
      const requestText = answer
        ? clarification?.request
        : (text ?? input).trim()
      if (pending.current || !requestText) return
      const answers = answer ? { ...clarification?.answers, ...answer } : {}
      if (!answer) {
        setInput("")
      }
      if (!retry && !history && (!answer || answerLabel))
        setTurns((current) => {
          const content = answerLabel ?? requestText
          const last = current.at(-1)
          if (
            embedded &&
            !answer &&
            content === initialRequest &&
            last?.role === "user" &&
            last.content === content
          )
            return current
          return [
            ...current,
            {
              role: "user",
              content,
              hidden:
                hideInitialTurn &&
                !answer &&
                content === initialRequest &&
                current.length === 0,
            },
          ]
        })
      const controller = new AbortController()
      pending.current = controller
      setFailedTurn(undefined)
      setStartedAt(performance.now())
      try {
        const reference = history?.reference(
          initial && !retry ? initialHistoryId : undefined
        )
        const intent = await interpretShortlistRequest(
          id,
          kind,
          requestText,
          controller.signal,
          answers,
          ...(embedded
            ? [
                {
                  conversational: true,
                  unresolved_followup: unresolved,
                  pending_request: clarification?.request,
                  pending_question: clarification?.question,
                  history: reference,
                  hide_history_prompt: initial && hideInitialTurn,
                  reply_text: answerLabel,
                  draft: proposal
                    ? {
                        criteria: proposalCriteria(proposal),
                        allow_unfiltered: proposal.allowUnfiltered,
                        ranking: proposal.ranking,
                        preferences: proposal.preferences,
                        waitlist_capacity: proposal.waitlistCapacity,
                        ...(proposal.method
                          ? {
                              method: proposal.method,
                              capacity: proposal.capacity ?? null,
                            }
                          : {}),
                      }
                    : undefined,
                },
              ]
            : [])
        )
        if (controller.signal.aborted) return
        if (intent.outcome === "general") {
          if (!history) setTurns((current) => current.slice(0, -1))
          if (!onGeneralRequest?.(requestText)) setInput(requestText)
          return
        }
        if (reference) history?.saved(reference)
        if (intent.outcome === "inform") {
          const reply = intent.reply
          if (!history && reply)
            setTurns((current) => [
              ...current,
              { role: "assistant", content: reply },
            ])
          return
        }
        setReviewMethod(null)
        setResumePreview(undefined)
        const unresolvedIntent = intent.outcome !== "match"
        const question =
          intent.question ?? "Please clarify the shortlist criteria."
        setUnresolved(unresolvedIntent)
        const accepted = unresolvedIntent
          ? undefined
          : shortlistProposal(intent)
        if (!history)
          setTurns((current) => [
            ...current,
            {
              role: "assistant",
              content: unresolvedIntent
                ? question
                : (intent.reply ?? intent.question ?? ""),
              proposal: accepted,
            },
          ])
        if (intent.outcome !== "match") {
          setClarification({
            request: requestText,
            amount: intent.hours_to_clarify,
            skills: intent.skill_options ?? [],
            chooseCatalogSkill: !!intent.choose_catalog_skill,
            answers,
            question,
          })
          return
        }
        setClarification(null)
        setProposal(accepted ?? null)
        if (intent.review_requested && selection && !intent.needs_input)
          setReviewMethod("draft")
      } catch (error) {
        if (!controller.signal.aborted) {
          setFailedTurn({
            request: requestText,
            answer,
            answerLabel,
            initial,
            message:
              error instanceof ApiError
                ? error.message
                : "Couldn't complete that request.",
          })
        }
      } finally {
        if (pending.current === controller) {
          pending.current = null
          if (!controller.signal.aborted) setStartedAt(undefined)
        }
      }
    },
    [
      clarification,
      embedded,
      hideInitialTurn,
      history,
      id,
      initialHistoryId,
      initialRequest,
      input,
      kind,
      onGeneralRequest,
      proposal,
      selection,
      unresolved,
    ]
  )

  const retryTurn = useCallback(() => {
    if (!failedTurn) return
    void find(
      failedTurn.answer,
      failedTurn.answerLabel,
      failedTurn.request,
      failedTurn.initial,
      true
    )
  }, [failedTurn, find])

  const submitCriteria = useCallback(
    (value = input) => {
      if (
        busy ||
        (run && !selection) ||
        !value.trim() ||
        value.trim().length > 2000
      )
        return false
      const isRetry = /^(?:please )?(?:retry|try again)[.!]?$/i.test(
        value.trim()
      )
      if (failedTurn && isRetry) {
        retryTurn()
        return true
      }
      if (selectionReview.current?.submit(value.trim())) {
        setInput("")
        return true
      }
      if (clarification && isRetry) {
        setInput("")
        void find(clarification.answers, value.trim())
        return true
      }
      if (clarification?.amount) {
        const text = value.trim().toLowerCase()
        const option = hourOptions.find(
          ([, label]) =>
            text === label.toLowerCase() ||
            text === `${label.toLowerCase()} ${clarification.amount}` ||
            text === `${label.toLowerCase()} ${clarification.amount} hours`
        )
        if (option) {
          setInput("")
          void find(
            { hours_bound: option[0] },
            `${option[1]} ${clarification.amount} hours`
          )
          return true
        }
      }
      void find(undefined, undefined, value)
      return true
    },
    [busy, clarification, failedTurn, find, input, retryTurn, run, selection]
  )

  useImperativeHandle(chatRef, () => ({ submit: submitCriteria }), [
    submitCriteria,
  ])
  useEffect(() => {
    onComposerState?.({ busy, disabled: false, active: !run || !!selection })
  }, [busy, onComposerState, run, selection])
  useEffect(
    () => () =>
      onComposerState?.({ busy: false, disabled: false, active: false }),
    [onComposerState]
  )
  useEffect(() => {
    if (
      embedded &&
      initialRequest &&
      !initialStarted.current &&
      (!run || selection)
    ) {
      // Let React finish the mount before starting an admitted request.
      const timer = window.setTimeout(() => {
        initialStarted.current = true
        void find(undefined, undefined, initialRequest, true)
      }, 0)
      return () => window.clearTimeout(timer)
    }
  }, [embedded, find, initialRequest, run, selection])

  const criteria = proposalCriteria(proposal)
  const criteriaLabels = proposalLabels(proposal)
  const canReview =
    !!selection &&
    !!proposal &&
    (!embedded || (!!proposal.method && !proposal.needsInput))
  const showCurrentProposal =
    !!proposal && !reviewing && !busy && (!clarification || canReview)
  const needsSelectionInput =
    !!selection &&
    !!proposal?.needsInput &&
    !unresolved &&
    !clarification &&
    (!proposal.method || proposal.method === "ranked") &&
    (Object.keys(criteria).length > 0 || proposal.allowUnfiltered)

  return (
    <section
      aria-label="Vimo shortlist search"
      className="flex min-h-0 flex-1 flex-col"
    >
      {!embedded && (
        <div className="flex h-11 shrink-0 items-center justify-between gap-2 border-b bg-card/70 px-3">
          <h2 className="truncate text-sm font-semibold">
            Vimo · Shortlisting
          </h2>
          <div className="flex items-center gap-1">
            <Button type="button" variant="ghost" size="sm" onClick={onChat}>
              Back to Vimo
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              onClick={onClose}
              aria-label="Close Vimo"
            >
              <X />
            </Button>
          </div>
        </div>
      )}
      {!turns.length &&
      !run &&
      !proposal &&
      !clarification &&
      !busy &&
      embedded ? null : !turns.length && !run && !embedded ? (
        <div className="flex min-h-0 flex-1 [scrollbar-width:none] flex-col items-center justify-center overflow-y-auto px-4 py-6 text-center sm:px-7 [&::-webkit-scrollbar]:hidden">
          <VimoIcon className="size-12" />
          <h3 className="mt-2 text-2xl font-medium tracking-tight">
            Who are you looking for?
          </h3>
          <p className="mt-3 max-w-sm text-sm leading-6 text-muted-foreground">
            {selection
              ? "Describe who qualifies and how many places you have."
              : "Describe the criteria for this shortlist."}
          </p>
          <Button
            type="button"
            variant="outline"
            className="mt-5 h-auto py-2 text-left font-normal whitespace-normal"
            onClick={() => {
              setInput(example)
              composer.current?.focus()
            }}
          >
            {example}
          </Button>
        </div>
      ) : (
        <div
          className={
            embedded
              ? "min-w-0 space-y-3 pt-3"
              : "min-h-0 flex-1 [scrollbar-width:none] space-y-3 overflow-y-auto px-4 py-4 sm:px-7 [&::-webkit-scrollbar]:hidden"
          }
        >
          <div
            role="log"
            aria-label="Shortlist conversation"
            className="grid gap-3 text-sm"
          >
            {originalRun && (
              <SelectionChatResult
                key={originalRun.id}
                id={id}
                run={originalRun}
              />
            )}
            {turns.map((turn, index) =>
              turn.role === "result" ? (
                <SelectionChatResult key={turn.run.id} id={id} run={turn.run} />
              ) : turn.hidden ? null : (
                <div
                  key={index}
                  className={
                    turn.role === "user"
                      ? "max-w-[85%] justify-self-end rounded-2xl bg-muted px-4 py-2 wrap-anywhere"
                      : "min-w-0 space-y-2 wrap-anywhere"
                  }
                >
                  {turn.content && (
                    <p>
                      <span className="sr-only">
                        {turn.role === "user" ? "You: " : "Vimo: "}
                      </span>
                      {turn.content}
                    </p>
                  )}
                  {turn.proposal &&
                    !(showCurrentProposal && index === turns.length - 1) && (
                      <div className="space-y-2 rounded-lg border p-3">
                        <ProposedCriteria
                          proposal={turn.proposal}
                          kind={kind}
                          selection={!!selection}
                        />
                      </div>
                    )}
                </div>
              )
            )}
          </div>
          {busy && (
            <VimoReply>
              <VimoThinking startedAt={startedAt} />
            </VimoReply>
          )}
          {!busy && failedTurn && (
            <VimoReply>
              <div role="alert" className="space-y-2">
                <p className="wrap-anywhere">{failedTurn.message}</p>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={retryTurn}
                >
                  Retry shortlist request
                </Button>
              </div>
            </VimoReply>
          )}
          {!busy && clarification?.chooseCatalogSkill && (
            <div className="max-w-sm">
              <SkillPicker
                catalog
                value=""
                name=""
                onChange={(id, name) => {
                  void find({ skill_choice: id }, name)
                }}
              />
            </div>
          )}
          {!busy &&
            clarification &&
            (clarification.amount || clarification.skills.length > 0) && (
              <div
                role="group"
                aria-label={clarification.question}
                className="flex flex-wrap gap-2"
              >
                {clarification.amount &&
                  hourOptions.map(([value, label]) => (
                    <Button
                      key={value}
                      type="button"
                      onClick={() =>
                        void find(
                          { hours_bound: value },
                          `${label} ${clarification.amount} hours`
                        )
                      }
                      variant="outline"
                      size="sm"
                    >
                      {label} {clarification.amount} hours
                    </Button>
                  ))}
                {clarification.skills.map((skill) => (
                  <Button
                    key={skill.id}
                    type="button"
                    onClick={() =>
                      void find({ skill_choice: skill.id }, skill.name)
                    }
                    variant="outline"
                    size="sm"
                  >
                    {skill.name}
                  </Button>
                ))}
              </div>
            )}
          {proposal && showCurrentProposal && (
            <div className="space-y-2 rounded-lg border p-3 text-sm">
              <ProposedCriteria
                proposal={proposal}
                kind={kind}
                selection={!!selection}
              />
              {canReview && unresolved && (
                <p className="text-muted-foreground">
                  Your latest change is unresolved. Review will use the criteria
                  shown here.
                </p>
              )}
              <div className="flex flex-wrap gap-2">
                {onApply && (
                  <Button
                    type="button"
                    size="sm"
                    variant={selection ? "outline" : "default"}
                    onClick={() => {
                      onApply?.(proposal)
                      onClose?.()
                    }}
                  >
                    Apply filters
                  </Button>
                )}
                {canReview && (
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => setReviewMethod("draft")}
                  >
                    {unresolved
                      ? "Review current criteria"
                      : "Review selection"}
                  </Button>
                )}
                {needsSelectionInput && (
                  <>
                    {!proposal.method && (
                      <Button
                        type="button"
                        size="sm"
                        onClick={() => setReviewMethod("all")}
                      >
                        Review all eligible volunteers
                      </Button>
                    )}
                    <Button
                      type="button"
                      size="sm"
                      variant={proposal.method ? "default" : "outline"}
                      onClick={() => setReviewMethod("ranked")}
                    >
                      {!proposal.method
                        ? "Rank for limited places"
                        : proposal.capacity === undefined
                          ? "Enter number of places"
                          : "Set ranking priorities"}
                    </Button>
                  </>
                )}
              </div>
              {kind === "volunteer" && !selection && (
                <p className="text-muted-foreground">
                  Choose an active volunteer shortlist to run a selection.
                </p>
              )}
            </div>
          )}
          {selection && proposal && reviewing && (
            <div className="rounded-lg border p-3 text-sm">
              <AutoSelection
                key={`${selection.version}:${reviewMethod}:${JSON.stringify(proposal)}`}
                inline
                id={id}
                version={selection.version}
                previousRunId={run?.id}
                history={history}
                reviewRef={selectionReview}
                allowEvidenceRanking={allowEvidenceRanking}
                restoredPolicy={
                  resumePreview?.version === selection.version
                    ? resumePreview
                    : reviewMethod === "draft" &&
                        proposal.method &&
                        proposal.method !== "draw" &&
                        !unresolved &&
                        (proposal.method === "all" || proposal.capacity)
                      ? {
                          version: selection.version,
                          ...(run ? { previous_run_id: run.id } : {}),
                          criteria,
                          method: proposal.method,
                          capacity: proposal.capacity ?? null,
                          waitlist_capacity: proposal.waitlistCapacity,
                          ranking: proposal.ranking ?? [],
                          ...(proposal.preferences
                            ? { preferences: proposal.preferences }
                            : {}),
                          rationale: "",
                        }
                      : undefined
                }
                criteria={criteria}
                criteriaLabels={criteriaLabels}
                draft={
                  reviewMethod === "draft"
                    ? proposal
                    : reviewMethod === "ranked"
                      ? { ...proposal, method: "ranked" }
                      : { method: reviewMethod ?? undefined }
                }
                disabled={false}
                onDismissDraft={() => {
                  setReviewMethod(null)
                  setResumePreview(undefined)
                }}
                onApplied={(result) => {
                  setRun(result)
                  setProposal(null)
                  setReviewMethod(null)
                  setResumePreview(undefined)
                  if (!history)
                    setTurns((current) => [
                      ...current,
                      { role: "result", run: result },
                    ])
                  selection.onApplied(result)
                }}
              />
            </div>
          )}
          <div ref={chatEnd} />
        </div>
      )}
      {!embedded && (!run || selection) && (
        <form
          id={composerId}
          className={
            embedded ? "shrink-0 p-3" : "shrink-0 px-4 pt-3 pb-4 sm:px-7"
          }
          onSubmit={(event) => {
            event.preventDefault()
            const submitter = (event.nativeEvent as SubmitEvent).submitter
            if (submitter instanceof HTMLButtonElement) {
              const { name, value } = submitter
              if (name === "skill_choice") {
                void find(
                  { skill_choice: value },
                  clarification?.skills.find((skill) => skill.id === value)
                    ?.name
                )
                return
              }
              if (
                name === "hours_bound" &&
                (value === "minimum" ||
                  value === "exact" ||
                  value === "maximum")
              ) {
                const label = hourOptions.find(
                  ([option]) => option === value
                )?.[1]
                void find(
                  { hours_bound: value },
                  `${label} ${clarification?.amount} hours`
                )
                return
              }
            }
            submitCriteria()
          }}
        >
          <InputGroup className="rounded-2xl bg-card! opacity-100!">
            <InputGroupTextarea
              ref={composer}
              value={input}
              maxLength={2000}
              disabled={busy}
              aria-label="Shortlist criteria"
              placeholder={
                clarification
                  ? "Reply or revise your criteria..."
                  : "Describe who to find..."
              }
              className="px-4 pt-4 text-base leading-6 md:text-sm"
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey &&
                  !event.nativeEvent.isComposing
                ) {
                  event.preventDefault()
                  submitCriteria()
                }
              }}
            />
            <InputGroupAddon
              align="block-end"
              className="justify-end px-3 pb-3"
            >
              <Button type="submit" size="sm" disabled={busy || !input.trim()}>
                <ArrowUp /> Send
              </Button>
            </InputGroupAddon>
          </InputGroup>
        </form>
      )}
    </section>
  )
}
