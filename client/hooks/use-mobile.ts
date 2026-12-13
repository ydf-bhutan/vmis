import * as React from "react"

export const SIDEBAR_DRAWER_QUERY = "(width < 64rem)"

export function useIsMobile() {
  return React.useSyncExternalStore(
    (onStoreChange) => {
      const mql = window.matchMedia(SIDEBAR_DRAWER_QUERY)
      mql.addEventListener("change", onStoreChange)
      return () => mql.removeEventListener("change", onStoreChange)
    },
    () => window.matchMedia(SIDEBAR_DRAWER_QUERY).matches,
    () => false
  )
}
