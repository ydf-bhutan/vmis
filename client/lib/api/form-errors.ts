import type { ZodError } from "zod"
import { ApiError } from "./http"

export function zodFieldErrors(error: ZodError): Record<string, string> {
  const fields: Record<string, string> = {}
  for (const issue of error.issues) {
    const name = String(issue.path[0] ?? "form")
    fields[name] ??= issue.message
  }
  return fields
}

export function apiFieldErrors(
  error: unknown,
  aliases: Record<string, string> = {}
): Record<string, string> {
  if (!(error instanceof ApiError)) return {}
  const fields: Record<string, string> = {}
  for (const issue of error.validationErrors) {
    const name = issue.loc
      .filter((part): part is string => typeof part === "string")
      .at(-1)
    if (name && name !== "body")
      fields[aliases[name] ?? name] ??= issue.msg.replace(/^Value error, /, "")
  }
  return fields
}

export function focusFormError(
  fields: Record<string, string>,
  root: ParentNode = document
) {
  function focus(attempt: number) {
    const scope = root.querySelector('[role="tabpanel"]:not([hidden])') ?? root
    for (const name of Object.keys(fields)) {
      const escaped =
        typeof CSS !== "undefined" && CSS.escape
          ? CSS.escape(name)
          : name.replace(/[^a-zA-Z0-9_-]/g, "")
      const group = scope.querySelector<HTMLElement>(
        `[data-field-name="${escaped}"]`
      )
      const target =
        group?.querySelector<HTMLElement>(
          'input:not([type="file"]):not([type="hidden"]), textarea, [role="combobox"], button'
        ) ??
        scope.querySelector<HTMLElement>(
          `[name="${escaped}"], [id="${escaped}"]`
        )
      if (!target) continue
      if (!target.matches(":disabled")) target.focus()
      // Mutation errors may render before their pending/disabled state settles.
      if (target.ownerDocument.activeElement !== target && attempt < 3)
        requestAnimationFrame(() => focus(attempt + 1))
      return
    }
  }
  requestAnimationFrame(() => focus(0))
}
