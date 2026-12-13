"use client"

import { useEffect, useId, useRef, useState } from "react"
import { useQueryClient } from "@tanstack/react-query"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { useSidebar } from "@/components/ui/sidebar"
import { useAssistantSession } from "@/features/assistant/components/assistant-session"
import { ApiError } from "@/lib/api/http"
import { FeedbackFaceRating } from "./feedback-face-rating"
import { feedbackKeys, useFeedbackForm, useSubmitFeedback } from "../hooks"
import {
  promptStorageKey,
  readPromptState,
  sessionIdleMs,
  snoozePrompt,
  trackPromptVisit,
} from "../prompt-state"
import type { FeedbackForm, FeedbackHandoff } from "../types"

const editable =
  'input, textarea, select, [contenteditable="true"], [role="textbox"]'
const overlay =
  '[aria-modal="true"], [role="alertdialog"], [role="menu"], [role="listbox"]'

export function DashboardFeedbackPrompt({
  accountId,
  celebrationOpen,
}: {
  accountId: string
  celebrationOpen: boolean
}) {
  const pathname = usePathname().replace(/\/+$/, "")
  const { openAssistant } = useAssistantSession()
  const { openMobile } = useSidebar()
  if (pathname !== "/dashboard") return null

  return (
    <DashboardFeedbackVisit
      accountId={accountId}
      blocked={celebrationOpen || openAssistant || openMobile}
    />
  )
}

function DashboardFeedbackVisit({
  accountId,
  blocked,
}: {
  accountId: string
  blocked: boolean
}) {
  const form = useFeedbackForm()
  const currentForm =
    form.isFetchedAfterMount && !form.isError ? form.data : undefined
  const [offeredForm, setOfferedForm] = useState<FeedbackForm>()
  const [hidden, setHidden] = useState(false)
  const [overlayOpen, setOverlayOpen] = useState(false)
  const [submitted, setSubmitted] = useState(false)
  const blockedRef = useRef(blocked)
  const formRef = useRef(currentForm)
  useEffect(() => {
    blockedRef.current = blocked
    formRef.current = currentForm
  }, [blocked, currentForm])

  const eligible = Boolean(currentForm && !currentForm.has_submitted)
  useEffect(() => {
    if (!eligible) return
    let disposed = false
    let newVisit = true
    let offered = false
    let checking = false
    let activeFor = 0
    let lastTick = performance.now()
    let lastActivity = lastTick
    let lastAction = -Infinity

    function activity(event: Event) {
      const now = performance.now()
      if (now - lastActivity >= sessionIdleMs) activeFor = 0
      lastActivity = now
      if (event.type === "pointerdown" || event.type === "keydown")
        lastAction = now
    }

    function isBlocked() {
      return blockedRef.current || Boolean(document.querySelector(overlay))
    }

    function canShow() {
      return (
        !disposed &&
        !document.hidden &&
        document.hasFocus() &&
        !isBlocked() &&
        !document.activeElement?.matches(editable) &&
        performance.now() - lastAction >= 2500
      )
    }

    async function tick() {
      const now = performance.now()
      const elapsed = now - lastTick
      lastTick = now
      setOverlayOpen(isBlocked())
      if (
        document.hidden ||
        !document.hasFocus() ||
        now - lastActivity >= 60_000
      )
        return
      if (!isBlocked()) activeFor += Math.min(elapsed, 1000)
      const latest = formRef.current
      if (!latest || checking) return
      checking = true
      const show = await trackPromptVisit(
        accountId,
        latest.version,
        activeFor,
        newVisit,
        () => !offered && canShow()
      )
      checking = false
      newVisit = false
      if (show && !disposed) {
        offered = true
        setOfferedForm(latest)
      }
    }

    const activityEvents = [
      "pointerdown",
      "keydown",
      "scroll",
      "focus",
    ] as const
    for (const name of activityEvents)
      window.addEventListener(name, activity, true)
    const timer = window.setInterval(() => void tick(), 1000)
    return () => {
      disposed = true
      window.clearInterval(timer)
      for (const name of activityEvents)
        window.removeEventListener(name, activity, true)
    }
  }, [accountId, eligible])

  useEffect(() => {
    if (!offeredForm) return
    function sync(event: StorageEvent) {
      if (event.key !== promptStorageKey(accountId)) return
      const state = readPromptState(accountId)
      if (
        state.submittedVersion === offeredForm?.version ||
        (state.snoozedUntil ?? 0) > Date.now()
      )
        setHidden(true)
    }
    window.addEventListener("storage", sync)
    return () => window.removeEventListener("storage", sync)
  }, [accountId, offeredForm])

  useEffect(() => {
    if (!submitted) return
    const timer = window.setTimeout(() => setHidden(true), 5500)
    return () => window.clearTimeout(timer)
  }, [submitted])

  if (
    !offeredForm ||
    hidden ||
    (!submitted &&
      currentForm?.has_submitted &&
      currentForm.id === offeredForm.id)
  )
    return null

  return (
    <FeedbackInvitation
      accountId={accountId}
      form={offeredForm}
      changed={Boolean(form.data && form.data.id !== offeredForm.id)}
      hidden={blocked || overlayOpen}
      submitted={submitted}
      onSubmitted={() => setSubmitted(true)}
      onDismiss={() => {
        if (!submitted) void snoozePrompt(accountId)
        setHidden(true)
      }}
    />
  )
}

function FeedbackInvitation({
  accountId,
  form,
  changed,
  hidden,
  submitted,
  onSubmitted,
  onDismiss,
}: {
  accountId: string
  form: FeedbackForm
  changed: boolean
  hidden: boolean
  submitted: boolean
  onSubmitted: () => void
  onDismiss: () => void
}) {
  const heading = useId()
  const cache = useQueryClient()
  const [rating, setRating] = useState<number>()
  const [requestId] = useState(() => crypto.randomUUID())
  const mutation = useSubmitFeedback(form, onSubmitted)
  const stale =
    changed ||
    (mutation.error instanceof ApiError && mutation.error.status === 409)
  const ratings = form.questions
    .filter((item) => item.is_active && item.question_type === "RATING")
    .sort((left, right) => left.position - right.position)
  const question =
    ratings.find((item) => item.rating_style === "FACES") ??
    ratings.find((item) => item.metric_key === "OVERALL") ??
    ratings.find((item) => item.is_required) ??
    ratings[0]
  const needsMore = form.questions.some(
    (item) => item.is_active && item.is_required && item.id !== question?.id
  )

  function handOff() {
    cache.setQueryData<FeedbackHandoff>(
      [...feedbackKeys, accountId, "handoff"],
      {
        formId: form.id,
        reviewLatest: stale,
        answer:
          !stale && question && rating !== undefined
            ? { questionId: question.id, rating }
            : undefined,
      }
    )
  }

  function send() {
    if (
      !question ||
      rating === undefined ||
      needsMore ||
      stale ||
      mutation.isPending
    )
      return
    mutation.mutate({
      form_version_id: form.id,
      request_id: requestId,
      answers: [{ question_id: question.id, rating_value: rating }],
    })
  }

  return (
    <section
      aria-labelledby={heading}
      hidden={hidden}
      className="fixed right-[max(0.75rem,env(safe-area-inset-right))] bottom-[calc(env(safe-area-inset-bottom)+0.75rem)] left-[max(0.75rem,env(safe-area-inset-left))] z-30 motion-safe:animate-in motion-safe:duration-300 motion-safe:slide-in-from-bottom-4 sm:right-[max(1.5rem,env(safe-area-inset-right))] sm:bottom-[calc(env(safe-area-inset-bottom)+1.5rem)] sm:left-auto sm:w-96 motion-safe:sm:slide-in-from-right-4"
    >
      <Card className="max-h-[75dvh] overflow-y-auto shadow-lg">
        <CardContent className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 id={heading} className="font-heading text-base font-semibold">
              {submitted
                ? "Thank you for your feedback"
                : "Share feedback about VMIS"}
            </h2>
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label="Close feedback invitation"
              onClick={onDismiss}
            >
              <X aria-hidden="true" />
            </Button>
          </div>
          <p
            role="status"
            className={submitted ? "text-muted-foreground" : "sr-only"}
          >
            {submitted ? "Your response has been submitted." : ""}
          </p>
          {!submitted && (
            <>
              {stale ? (
                <p role="status">
                  The feedback form changed. Review the current questions before
                  sending.
                </p>
              ) : question ? (
                <>
                  <p className="break-words">{question.prompt}</p>
                  <FeedbackFaceRating
                    label={question.prompt}
                    rating={rating}
                    onChange={setRating}
                    disabled={mutation.isPending || mutation.isError}
                  />
                  {rating !== undefined && needsMore && (
                    <p className="text-xs text-muted-foreground">
                      A few more answers are required. We’ll bring your rating
                      with you.
                    </p>
                  )}
                  {mutation.isError && (
                    <p role="alert" className="text-sm text-destructive">
                      Your rating is still here. {mutation.error.message} You
                      can try again.
                    </p>
                  )}
                </>
              ) : (
                <p className="text-muted-foreground">
                  How could we improve your experience?
                </p>
              )}
              <div className="flex flex-wrap items-center justify-end gap-1.5">
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="mr-auto"
                  onClick={onDismiss}
                >
                  Not now
                </Button>
                {(stale || !question || rating !== undefined) && (
                  <Button
                    size="sm"
                    variant={
                      !stale && question && !needsMore ? "outline" : "default"
                    }
                    nativeButton={false}
                    role="link"
                    disabled={mutation.isPending}
                    render={
                      <Link
                        href="/dashboard/feedback/respond"
                        onClick={handOff}
                      />
                    }
                  >
                    {stale
                      ? "Review current form"
                      : question
                        ? "Tell us more"
                        : "Give feedback"}
                  </Button>
                )}
                {!stale && question && rating !== undefined && !needsMore && (
                  <Button
                    type="button"
                    size="sm"
                    disabled={mutation.isPending}
                    onClick={send}
                  >
                    {mutation.isPending
                      ? "Sending…"
                      : mutation.isError
                        ? "Retry"
                        : "Send feedback"}
                  </Button>
                )}
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </section>
  )
}
