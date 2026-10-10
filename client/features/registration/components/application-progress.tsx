import { Check } from "lucide-react"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

type ApplicationProgressProps = {
  steps: readonly { id: string; label: string }[]
  current: number
  review: boolean
  onChange: (step: number) => void
  ariaLabel?: string
  disabled?: boolean
  minimumStep?: number
}

export function ApplicationProgress({
  steps,
  current,
  review,
  onChange,
  ariaLabel = "Application progress",
  disabled = false,
  minimumStep = 0,
}: ApplicationProgressProps) {
  return (
    <nav
      aria-label={ariaLabel}
      className="mb-5 rounded-xl border bg-muted/35 px-2 py-3"
    >
      <ol className="flex items-start">
        {steps.map((step, index) => (
          <li
            key={step.id}
            className="relative flex min-w-0 flex-1 flex-col items-center gap-2 text-center"
          >
            {index < steps.length - 1 && (
              <span
                aria-hidden="true"
                className={cn(
                  "absolute top-4 left-[calc(50%+20px)] h-px w-[calc(100%-40px)]",
                  index < current || review ? "bg-primary-text" : "bg-border"
                )}
              />
            )}
            <Button
              type="button"
              variant={index < current || review ? "default" : "outline"}
              size="icon"
              aria-label={step.label}
              disabled={
                disabled || index < minimumStep || (index > current && !review)
              }
              aria-current={index === current && !review ? "step" : undefined}
              onClick={() => onChange(index)}
              className={cn(
                "relative rounded-full disabled:opacity-100",
                index === current && !review
                  ? "border-primary-text text-primary-text"
                  : index < current || review
                    ? undefined
                    : "text-muted-foreground"
              )}
            >
              <span className="grid size-full place-items-center text-sm">
                {index < current || review ? (
                  <Check aria-hidden="true" />
                ) : (
                  index + 1
                )}
              </span>
            </Button>
            <span className="hidden w-full text-sm sm:block">{step.label}</span>
          </li>
        ))}
      </ol>
      <p className="mt-3 text-center text-sm sm:hidden">
        {review ? "Review" : steps[current].label}
        <span className="text-muted-foreground">
          {" "}
          · Step {current + 1} of {steps.length}
        </span>
      </p>
    </nav>
  )
}
