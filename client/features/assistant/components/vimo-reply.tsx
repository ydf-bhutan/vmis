"use client"

import { useEffect, useState, type ReactNode } from "react"
import { LoaderCircle } from "lucide-react"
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

export function VimoThinking({
  startedAt,
  label = "Thinking",
}: {
  startedAt?: number
  label?: string
}) {
  return (
    <p
      role="status"
      className="mt-2 flex items-center gap-2 text-sm text-muted-foreground"
    >
      <LoaderCircle
        aria-hidden="true"
        className="size-4 animate-spin motion-reduce:animate-none"
      />
      {label}…{startedAt !== undefined && <RunningTime startedAt={startedAt} />}
    </p>
  )
}
