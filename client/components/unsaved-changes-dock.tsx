"use client"

import { useState, type ReactNode } from "react"
import { cn } from "cn"

import { Button } from "@/components/ui/button"

/**
 * Save buttons for editing. Use them through `FormActions`, as the last item
 * inside the form. They float at the bottom of the screen once something
 * changed.
 */
export function UnsavedChangesDock({
  open,
  contentBelow = false,
  detail,
  extra,
  secondary,
  submitLabel,
  submitValue,
  disabled = false,
  pending = false,
  onSave,
  onDiscard,
  onSubmitClick,
}: {
  open: boolean
  /** More content follows the form, so the page leaves room for the dock. */
  contentBelow?: boolean
  detail?: ReactNode
  /** Another action, always shown at the end of the form. */
  extra?: ReactNode
  /** A second way to save, such as saving and publishing. */
  secondary?: ReactNode
  submitLabel: string
  submitValue?: string
  disabled?: boolean
  pending?: boolean
  onSave?: () => void
  onDiscard: () => void
  onSubmitClick?: () => void
}) {
  // Nothing to animate until the dock has been shown.
  const [shown, setShown] = useState(open)
  if (open && !shown) setShown(true)
  return (
    <div
      data-slot="unsaved-changes-dock"
      className={cn(
        "pointer-events-none z-20 flex justify-center",
        // Keeps the end of the form clear of the dock.
        // Its buttons can stack on narrow phones, which makes it taller.
        !contentBelow &&
          (secondary
            ? "min-h-32 sm:min-h-12"
            : "min-h-14 max-[359px]:min-h-22 sm:min-h-12")
      )}
    >
      {extra && <div className="pointer-events-auto ml-auto">{extra}</div>}
      <div
        role="group"
        aria-label="Unsaved changes"
        inert={!open}
        className={cn(
          "fixed bottom-[calc(env(safe-area-inset-bottom)+1rem)] flex w-[calc(var(--page-width,100vw)-2.5rem)] max-w-xl items-center justify-between gap-3 rounded-xl border bg-popover py-2 pr-2 pl-4 text-popover-foreground shadow-xl lg:max-w-[min(36rem,calc(var(--page-width,100vw_-_var(--sidebar-width,0px))-2.5rem))]",
          shown &&
            "transition-[opacity,translate,scale] duration-300 ease-out motion-reduce:transition-none",
          secondary &&
            "max-w-2xl lg:max-w-[min(42rem,calc(var(--page-width,100vw_-_var(--sidebar-width,0px))-2.5rem))]",
          open
            ? "pointer-events-auto translate-y-0 scale-100 opacity-100"
            : "translate-y-6 scale-95 opacity-0"
        )}
      >
        <div className="min-w-0 text-sm sm:flex sm:items-baseline sm:gap-2">
          <p className="leading-5 font-medium">Unsaved changes</p>
          {detail && (
            <p className="hidden truncate text-muted-foreground tabular-nums sm:block">
              {detail}
            </p>
          )}
        </div>
        <div
          className={cn(
            "flex flex-wrap justify-end gap-1 sm:gap-2",
            !secondary && "min-[360px]:shrink-0"
          )}
        >
          <Button
            type="button"
            variant="ghost"
            disabled={pending}
            onClick={onDiscard}
          >
            Discard
          </Button>
          {secondary}
          <Button
            type={onSave ? "button" : "submit"}
            value={submitValue}
            loading={pending}
            // Also stops Enter from submitting a form with nothing to save.
            disabled={!open || pending || disabled}
            onClick={() => {
              onSave?.()
              onSubmitClick?.()
            }}
            className="bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
          >
            {submitLabel}
          </Button>
        </div>
      </div>
    </div>
  )
}
