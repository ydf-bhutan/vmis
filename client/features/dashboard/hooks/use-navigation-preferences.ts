"use client"

import { useCallback, useMemo, useSyncExternalStore } from "react"

const changeEvent = "vmis:navigation-preferences"
const serverSnapshot = () => "{}"

export function useNavigationPreferences(accountId?: string) {
  const key = accountId ? `vmis.navigation.groups:${accountId}` : undefined
  const subscribe = useCallback((notify: () => void) => {
    window.addEventListener("storage", notify)
    window.addEventListener(changeEvent, notify)
    return () => {
      window.removeEventListener("storage", notify)
      window.removeEventListener(changeEvent, notify)
    }
  }, [])
  const getSnapshot = useCallback(() => {
    try {
      return key ? (localStorage.getItem(key) ?? "{}") : "{}"
    } catch {
      return "{}"
    }
  }, [key])
  const raw = useSyncExternalStore(subscribe, getSnapshot, serverSnapshot)
  const preferences = useMemo<Record<string, boolean>>(() => {
    try {
      const value: unknown = JSON.parse(raw)
      return value && typeof value === "object" && !Array.isArray(value)
        ? Object.fromEntries(
            Object.entries(value).filter(
              ([, open]) => typeof open === "boolean"
            )
          )
        : {}
    } catch {
      return {}
    }
  }, [raw])
  const remember = (group: string, open: boolean) => {
    if (!key) return
    try {
      localStorage.setItem(
        key,
        JSON.stringify({ ...preferences, [group]: open })
      )
      window.dispatchEvent(new Event(changeEvent))
    } catch {
      /* Navigation remains usable when browser storage is unavailable. */
    }
  }
  return { preferences, remember }
}
