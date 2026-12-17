"use client"

import type { CSSProperties } from "react"
import { Clock } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog"
import { StatusBadge } from "@/components/ui/status-badge"
import { BadgeMedallion } from "./badge-medallion"
import { DotPattern } from "./dot-pattern"

type CelebratedBadge = {
  id: string
  name: string
  artwork_url: string | null
  threshold_hours: string | number
}

/** Decorative confetti in theme colours; positions are % of the hero panel. */
const CONFETTI: {
  left: string
  top: string
  className: string
  delay: number
}[] = [
  {
    left: "14%",
    top: "22%",
    className: "size-2 rotate-45 bg-primary",
    delay: 0,
  },
  {
    left: "24%",
    top: "64%",
    className: "size-1.5 rounded-full bg-amber-400",
    delay: 220,
  },
  {
    left: "10%",
    top: "48%",
    className: "h-1 w-3 -rotate-12 rounded-full bg-primary-button/70",
    delay: 420,
  },
  {
    left: "82%",
    top: "20%",
    className: "size-1.5 rounded-full bg-primary-button",
    delay: 120,
  },
  {
    left: "88%",
    top: "52%",
    className: "size-2 rotate-45 bg-amber-400",
    delay: 320,
  },
  {
    left: "74%",
    top: "70%",
    className: "h-1 w-3 rotate-12 rounded-full bg-primary/70",
    delay: 520,
  },
]

export function BadgeCelebrationDialog({
  badge,
  saving,
  onDismiss,
}: {
  badge: CelebratedBadge | undefined
  saving: boolean
  onDismiss: () => void
}) {
  const hours = badge ? Number(badge.threshold_hours) : 0

  return (
    <Dialog
      open={Boolean(badge)}
      onOpenChange={(open) => {
        if (!open) onDismiss()
      }}
    >
      {badge && (
        <DialogContent className="light gap-0 overflow-hidden p-0 text-center sm:max-w-md">
          <div className="relative grid place-items-center overflow-hidden border-b bg-muted/40 px-6 pt-10 pb-8">
            <DotPattern className="[mask-image:radial-gradient(circle_at_center,black,transparent_75%)]" />
            <div
              aria-hidden="true"
              className="absolute top-1/2 left-1/2 size-72 -translate-1/2 rounded-full bg-[radial-gradient(circle,color-mix(in_oklab,var(--primary)_22%,transparent),transparent_65%)]"
            />
            {CONFETTI.map((piece) => (
              <span
                key={`${piece.left}-${piece.top}`}
                aria-hidden="true"
                className={`absolute motion-safe:animate-[badge-confetti_2.4s_ease-in-out_infinite] ${piece.className}`}
                style={
                  {
                    left: piece.left,
                    top: piece.top,
                    animationDelay: `${piece.delay}ms`,
                  } as CSSProperties
                }
              />
            ))}

            <div className="relative motion-safe:animate-in motion-safe:duration-500 motion-safe:fade-in-0 motion-safe:zoom-in-75">
              <span
                aria-hidden="true"
                className="absolute -inset-3 rounded-full border border-primary/25"
              />
              <span
                aria-hidden="true"
                className="absolute -inset-6 rounded-full border border-dashed border-primary/20"
              />
              <BadgeMedallion
                source={badge.artwork_url}
                eager
                className="size-40 bg-card shadow-[0_18px_40px_-18px_var(--primary)] ring-1 ring-primary/25 sm:size-44 [&>img]:p-2"
              />
            </div>
            <div className="relative mt-7">
              <StatusBadge>Badge earned</StatusBadge>
            </div>
          </div>

          <div className="space-y-5 px-6 pt-6 pb-6 sm:px-8">
            <div className="space-y-1.5">
              <DialogTitle className="text-2xl font-semibold tracking-tight">
                Congratulations!
              </DialogTitle>
              <p className="text-lg font-semibold wrap-anywhere text-primary-text">
                {badge.name}
              </p>
            </div>
            <DialogDescription className="mx-auto max-w-sm text-base leading-relaxed">
              Your service hours earned you a new badge. Keep showing up and see
              where your journey takes you.
            </DialogDescription>
            <p className="mx-auto flex w-fit items-center gap-2 rounded-full border bg-muted/40 px-3.5 py-1.5 text-sm font-medium">
              <Clock aria-hidden="true" className="size-4 text-primary-text" />
              <span className="tabular-nums">
                {hours.toLocaleString()}
              </span>{" "}
              service hours reached
            </p>
            <Button
              size="lg"
              className="w-full sm:w-auto sm:min-w-44"
              onClick={onDismiss}
              disabled={saving}
            >
              {saving ? "Saving..." : "Keep going"}
            </Button>
          </div>
        </DialogContent>
      )}
    </Dialog>
  )
}
