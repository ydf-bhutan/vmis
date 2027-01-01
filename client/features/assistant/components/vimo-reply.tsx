"use client"

import { useEffect, useState, type ReactNode } from "react"
import { Check, LoaderCircle } from "lucide-react"
import { VimoIcon } from "./vimo-icon"

function formatElapsed(ms: number) {
  const seconds = Math.max(0, Math.floor(ms / 1000))
  if (seconds < 60) return `${seconds}s`
  return `${Math.floor(seconds / 60)}m ${seconds % 60}s`
}

function RunningTime({ startedAt }: { startedAt: number }) {
  const [elapsed, setElapsed] = useState(() => performance.now() - startedAt)
  useEffect(() => {
    const timer = window.setInterval(
      () => setElapsed(performance.now() - startedAt),
      250
    )
    return () => window.clearInterval(timer)
  }, [startedAt])
  return (
    <span aria-hidden="true" className="tabular-nums">
      · {formatElapsed(elapsed)}
    </span>
  )
}

export function VimoReply({
  children,
  startedAt,
  durationMs,
}: {
  children: ReactNode
  startedAt?: number
  durationMs?: number
}) {
  return (
    <article aria-label="Assistant response" className="flex min-w-0 gap-3">
      <VimoIcon />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
          <p className="text-sm font-semibold">Vimo</p>
          <span className="text-xs text-muted-foreground tabular-nums">
            {startedAt !== undefined ? (
              <RunningTime startedAt={startedAt} />
            ) : durationMs !== undefined ? (
              <>
                Responded in{" "}
                {durationMs < 1000 ? "<1s" : formatElapsed(durationMs)}
              </>
            ) : null}
          </span>
        </div>
        {children}
      </div>
    </article>
  )
}

const waitingLabels = [
  { after: 0, label: "Reading your message" },
  { after: 4_000, label: "Working on your answer" },
  { after: 20_000, label: "Still working on it" },
  { after: 45_000, label: "This is taking longer than usual" },
]

/** Reassures the user while there is no lookup to name. */
function useWaitingLabel() {
  const [index, setIndex] = useState(0)
  useEffect(() => {
    const timers = waitingLabels
      .slice(1)
      .map(({ after }, position) =>
        window.setTimeout(() => setIndex(position + 1), after)
      )
    return () => timers.forEach((timer) => window.clearTimeout(timer))
  }, [])
  return waitingLabels[index].label
}

/** What Vimo is doing now, below the lookups it has finished. */
export function VimoActivity({
  steps = [],
  composing = false,
  startedAt,
}: {
  steps?: string[]
  composing?: boolean
  startedAt?: number
}) {
  const waiting = useWaitingLabel()
  const finished = composing ? steps : steps.slice(0, -1)
  const current = composing
    ? "Putting your answer together"
    : (steps.at(-1) ?? waiting)
  return (
    <div className="mt-2 space-y-2 text-sm text-muted-foreground">
      {finished.length > 0 && (
        <ul aria-label="Finished steps" className="space-y-2">
          {finished.map((step) => (
            <li key={step} className="flex items-center gap-2">
              <Check aria-hidden="true" className="size-4 shrink-0" />
              {step}
            </li>
          ))}
        </ul>
      )}
      <p role="status" className="flex items-center gap-2">
        <LoaderCircle
          aria-hidden="true"
          className="size-4 shrink-0 animate-spin motion-reduce:animate-none"
        />
        <span
          key={current}
          className="animate-in duration-300 fade-in slide-in-from-bottom-1 motion-reduce:animate-none"
        >
          <span className="vimo-shimmer">{current}…</span>
        </span>
        {startedAt !== undefined && <RunningTime startedAt={startedAt} />}
      </p>
    </div>
  )
}
