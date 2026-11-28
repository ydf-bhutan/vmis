"use client"

import { useState } from "react"

/** Controlled fields validate after blur or an attempted submission, then on edits. */
export function useFieldValidation(
  value: string,
  error?: string,
  validate?: (value: string) => string | undefined
) {
  const [visited, setVisited] = useState(false)
  // A submit/server error opts this field into live validation even if it was untouched.
  if (error && !visited) setVisited(true)
  return {
    error: error || (visited ? validate?.(value) : undefined),
    onBlur: () => setVisited(true),
  }
}
