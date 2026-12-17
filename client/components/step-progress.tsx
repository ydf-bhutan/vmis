"use client"

import { Check } from "lucide-react"

import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

export type ProgressStep = { id?: string; label: string }

type StepProgressProps = {
  /** Accessible name for the navigation landmark, such as "Event form progress". */
  label: string
  steps: readonly ProgressStep[]
  /** Index of the step being shown, or -1 when none is (for example on a review screen). */
  current: number
  onSelect: (index: number) => void
  disabled?: boolean
  isStepDisabled?: (index: number) => boolean
  /** Steps shown as done. Defaults to the steps before the current one. */
  isStepComplete?: (index: number) => boolean
  /** Show a check mark instead of the number on completed steps. */
  checkCompleted?: boolean
  /** Name the current step under the markers on narrow screens. Turn off when the page already shows it. */
  showCurrentStep?: boolean
  className?: string
}

/**
 * Numbered progress for multi-step forms.
 *
 * Wide containers show every step's label. Narrow ones, such as phones, show
 * only the numbered markers and name the current step underneath, so labels
 * never squeeze into or overlap each other. Widths come from the container,
 * not the viewport, so it also adapts inside dialogs and side panels.
 */
export function StepProgress({
  label,
  steps,
  current,
  onSelect,
  disabled = false,
  isStepDisabled,
  isStepComplete = (index) => index < current,
  checkCompleted = false,
  showCurrentStep = true,
  className,
}: StepProgressProps) {
  const active = steps[current]
  return (
    <nav
      aria-label={label}
      className={cn(
        "@container rounded-lg border bg-card px-3 py-4 sm:px-6 sm:py-5",
        className
      )}
    >
      <ol className="flex items-center">
        {steps.map((step, index) => {
          const complete = isStepComplete(index)
          const reached = complete || index === current
          return (
            <li
              key={step.id ?? step.label}
              className="flex min-w-0 flex-1 items-center last:flex-none"
            >
              <Button
                type="button"
                variant="ghost"
                aria-label={step.label}
                aria-current={index === current ? "step" : undefined}
                disabled={disabled || Boolean(isStepDisabled?.(index))}
                onClick={() => onSelect(index)}
                className="h-auto min-w-0 shrink-0 gap-2.5 rounded-full p-1.5 whitespace-normal disabled:opacity-100 @2xl:shrink @2xl:rounded-md @2xl:px-2 @2xl:text-left"
              >
                <span
                  aria-hidden="true"
                  className={cn(
                    "grid size-7 shrink-0 place-items-center rounded-full text-xs font-semibold",
                    reached
                      ? "bg-primary-button text-primary-button-foreground"
                      : "bg-muted text-muted-foreground",
                    index === current &&
                      "ring-2 ring-primary-button/30 ring-offset-2 ring-offset-card"
                  )}
                >
                  {complete && checkCompleted ? (
                    <Check className="size-3.5" strokeWidth={2.5} />
                  ) : (
                    index + 1
                  )}
                </span>
                <span
                  aria-hidden="true"
                  className={cn(
                    "hidden min-w-0 text-sm leading-snug @2xl:inline",
                    reached
                      ? "font-semibold text-primary-text"
                      : "font-medium text-muted-foreground"
                  )}
                >
                  {step.label}
                </span>
              </Button>
              {index < steps.length - 1 && (
                <span
                  aria-hidden="true"
                  className={cn(
                    "mx-1.5 h-px min-w-3 flex-1 @2xl:mx-4",
                    complete ? "bg-primary-button" : "bg-border"
                  )}
                />
              )}
            </li>
          )
        })}
      </ol>
      {active && showCurrentStep && (
        <p aria-hidden="true" className="mt-3 text-sm @2xl:hidden">
          <span className="text-muted-foreground">
            Step {current + 1} of {steps.length}:{" "}
          </span>
          <span className="font-semibold text-primary-text">
            {active.label}
          </span>
        </p>
      )}
    </nav>
  )
}
