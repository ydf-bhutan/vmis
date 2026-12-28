import { useState } from "react"

/** Files have no JSON form, and the order of selected ids carries no meaning. */
function fingerprint(values: unknown) {
  return JSON.stringify(values, (_key, value: unknown) => {
    if (value instanceof File)
      return `${value.name}:${value.size}:${value.lastModified}`
    if (
      Array.isArray(value) &&
      value.every((item): item is string => typeof item === "string")
    )
      return [...value].sort()
    return value
  })
}

export type FormChanges = {
  dirty: boolean
  /** Restores the saved values. May return a function that undoes it. */
  discard: () => (() => void) | void
}

/**
 * Compares a form with the values it opened with. `restore` puts a set of
 * values back into the form's own state, and should also clear its errors.
 */
export function useFormChanges<T>(
  values: T,
  restore: (values: T) => void
): FormChanges & { markSaved: (saved: T) => void } {
  const [saved, setSaved] = useState(values)
  return {
    dirty: fingerprint(values) !== fingerprint(saved),
    discard() {
      restore(saved)
      return () => restore(values)
    },
    markSaved: setSaved,
  }
}
