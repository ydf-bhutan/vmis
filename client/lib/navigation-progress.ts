/** Tracks the one in-flight page transition, fed by the router and read by the top bar. */
export type NavigationState = {
  id: number
  pending: boolean
  /** The new route has rendered; its first data may still be loading. */
  committed: boolean
}

const idle: NavigationState = { id: 0, pending: false, committed: false }
let state = idle
let currentUrl: string | null = null
const listeners = new Set<() => void>()

function update(next: NavigationState) {
  state = next
  listeners.forEach((listener) => listener())
}

/** Path and query only: a hash change does not load a new page. */
function urlKey(href: string) {
  const url = new URL(href, "http://local")
  const path = url.pathname.replace(/\/+$/, "") || "/"
  return `${path}?${new URLSearchParams(url.search)}`
}

export function startNavigation(href: string) {
  if (urlKey(href) === currentUrl) {
    // Going back to the page still on screen cancels the pending transition.
    if (state.pending) update({ ...state, committed: true })
    return
  }
  update({ id: state.id + 1, pending: true, committed: false })
}

export function commitNavigation(href: string) {
  currentUrl = urlKey(href)
  if (state.pending && !state.committed) update({ ...state, committed: true })
}

export function endNavigation() {
  if (state.pending) update({ ...state, pending: false })
}

export function subscribeToNavigation(listener: () => void) {
  listeners.add(listener)
  return () => void listeners.delete(listener)
}

export const getNavigationState = () => state
export const getServerNavigationState = () => idle
