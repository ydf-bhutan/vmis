"use client"

import { useEffect, useRef, type ReactNode } from "react"
import { toast } from "sonner"

import { UnsavedChangesDock } from "@/components/unsaved-changes-dock"
import { UnsavedChangesGuard } from "@/components/unsaved-changes-guard"
import type { FormChanges } from "@/hooks/use-form-changes"

const DISCARD_TOAST = "form-changes-discarded"

/** Brings the first error into view; the dock can be far away from it. */
function revealProblem(form: HTMLFormElement | null | undefined) {
  const problem = [
    ...(form?.querySelectorAll<HTMLElement>(
      '[aria-invalid="true"], [role="alert"]'
    ) ?? []),
  ].find(
    (element) =>
      element.getAttribute("role") !== "alert" || element.textContent?.trim()
  )
  if (!problem) return
  const { top, bottom } = problem.getBoundingClientRect()
  if (top < 80 || bottom > window.innerHeight - 96)
    problem.scrollIntoView?.({ block: "center" })
}

/**
 * The actions at the end of a form. Editing a saved record or settings shows
 * floating dock once something changed; adding a record shows `children`, the
 * page's ordinary buttons. Both ask before unsaved work is lost.
 */
export function FormActions({
  changes,
  editing = true,
  pending = false,
  saved = false,
  submitLabel = "Save Changes",
  onSave,
  children,
  ...dock
}: {
  changes: FormChanges
  editing?: boolean
  pending?: boolean
  /** Set once saved when the page navigates away afterwards. */
  saved?: boolean
  submitLabel?: string
  /** Saves directly, for editors that are not inside a form element. */
  onSave?: () => void
  contentBelow?: boolean
  submitValue?: string
  disabled?: boolean
  detail?: ReactNode
  secondary?: ReactNode
  extra?: ReactNode
  children?: ReactNode
}) {
  const marker = useRef<HTMLSpanElement>(null)
  const wasPending = useRef(false)
  const unsaved = changes.dirty && !saved

  // Undo is only offered while the form still holds the restored values.
  useEffect(() => {
    if (changes.dirty) toast.dismiss(DISCARD_TOAST)
  }, [changes.dirty])
  useEffect(() => () => void toast.dismiss(DISCARD_TOAST), [])

  useEffect(() => {
    if (wasPending.current && !pending && !saved)
      revealProblem(marker.current?.closest("form"))
    wasPending.current = pending
  }, [pending, saved])

  function discard() {
    const undo = changes.discard()
    // The dock hides itself, so keep keyboard focus on the form.
    const form = marker.current?.closest("form")
    if (form) {
      form.tabIndex = -1
      form.style.outline = "none"
      form.focus({ preventScroll: true })
    }
    if (!undo) return
    toast("Changes discarded.", {
      id: DISCARD_TOAST,
      duration: 8000,
      action: { label: "Undo", onClick: undo },
    })
  }

  return (
    <>
      <span ref={marker} hidden />
      {editing ? (
        <UnsavedChangesDock
          {...dock}
          open={unsaved}
          submitLabel={submitLabel}
          pending={pending}
          onSave={onSave}
          onDiscard={discard}
          onSubmitClick={() =>
            // Validation messages appear after the submit handler has run.
            window.setTimeout(() =>
              revealProblem(marker.current?.closest("form"))
            )
          }
        />
      ) : (
        children
      )}
      <UnsavedChangesGuard when={unsaved} />
    </>
  )
}
