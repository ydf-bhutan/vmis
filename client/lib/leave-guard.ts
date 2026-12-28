type Guard = (leave: () => void) => void

const guards: Guard[] = []

/** Registers who asks before unsaved work is lost. Returns the cleanup. */
export function registerLeaveGuard(guard: Guard) {
  guards.push(guard)
  return () => {
    guards.splice(guards.indexOf(guard), 1)
  }
}

/**
 * Runs `leave`, first asking the user when the page has unsaved changes. Use it
 * for buttons that close a form or navigate from code; links are covered by
 * `UnsavedChangesGuard` itself.
 */
export function confirmLeave(leave: () => void) {
  const guard = guards.at(-1)
  if (guard) guard(leave)
  else leave()
}
