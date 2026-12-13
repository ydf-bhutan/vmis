const second = 1000
export const activeUseMs = 30 * second
const visitGapMs = 30 * second
export const sessionIdleMs = 30 * 60 * second
const snoozeMs = 30 * 24 * 60 * 60 * second

type PromptState = {
  visits?: number
  lastVisitAt?: number
  lastActiveAt?: number
  shown?: boolean
  snoozedUntil?: number
  submittedVersion?: number
}

export function promptStorageKey(accountId: string) {
  return `vmis:feedback-prompt:${accountId}`
}

export function readPromptState(accountId: string): PromptState {
  try {
    return JSON.parse(localStorage.getItem(promptStorageKey(accountId)) ?? "{}")
  } catch {
    return {}
  }
}

async function updatePromptState<T>(
  accountId: string,
  update: (state: PromptState, now: number) => T
): Promise<T | undefined> {
  const key = promptStorageKey(accountId)
  try {
    return await navigator.locks?.request(key, () => {
      const state = readPromptState(accountId)
      const before = JSON.stringify(state)
      const result = update(state, Date.now())
      const after = JSON.stringify(state)
      if (after !== before) localStorage.setItem(key, after)
      return result
    })
  } catch {
    // This optional surface stays quiet if shared browser state is unavailable.
    return undefined
  }
}

export function trackPromptVisit(
  accountId: string,
  version: number,
  activeFor: number,
  newVisit: boolean,
  canShow: () => boolean
) {
  return updatePromptState(accountId, (state, now) => {
    const sessionExpired = now - (state.lastActiveAt ?? 0) >= sessionIdleMs
    if (sessionExpired) state.shown = false
    if (newVisit || sessionExpired) {
      if (now - (state.lastVisitAt ?? 0) >= visitGapMs) {
        state.visits = Math.min(2, (state.visits ?? 0) + 1)
        state.lastVisitAt = now
      }
    }
    if (now - (state.lastActiveAt ?? 0) >= visitGapMs) {
      state.lastActiveAt = now
    }
    const show =
      state.visits === 2 &&
      !state.shown &&
      (state.snoozedUntil ?? 0) <= now &&
      state.submittedVersion !== version &&
      activeFor >= activeUseMs &&
      !sessionExpired &&
      canShow()
    if (show) state.shown = true
    return show
  })
}

export function snoozePrompt(accountId: string) {
  return updatePromptState(accountId, (state, now) => {
    state.snoozedUntil = now + snoozeMs
  })
}

export function recordPromptSubmission(accountId: string, version: number) {
  return updatePromptState(accountId, (state) => {
    state.submittedVersion = Math.max(state.submittedVersion ?? 0, version)
  })
}
