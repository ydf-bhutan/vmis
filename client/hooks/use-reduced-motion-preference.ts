"use client"

import { useSyncExternalStore } from "react"

const query = "(prefers-reduced-motion: reduce)"

function subscribe(listener: () => void) {
  const preference = window.matchMedia(query)
  preference.addEventListener("change", listener)
  return () => preference.removeEventListener("change", listener)
}

function getSnapshot() {
  return window.matchMedia(query).matches
}

function getServerSnapshot(): boolean | null {
  return null
}

export function useReducedMotionPreference() {
  // The first hydrated render matches SSR, then adopts the browser preference.
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot)
}
