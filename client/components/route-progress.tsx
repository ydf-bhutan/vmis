"use client"

import { Suspense, useEffect, useState, useSyncExternalStore } from "react"
import { usePathname, useSearchParams } from "next/navigation"
import { useIsFetching } from "@tanstack/react-query"
import {
  commitNavigation,
  endNavigation,
  getNavigationState,
  getServerNavigationState,
  subscribeToNavigation,
} from "@/lib/navigation-progress"

/** Faster transitions than this show nothing, so the bar never just flashes. */
const SHOW_AFTER = 120
/** How long data must stay idle, so one request leading to another counts. */
const SETTLE = 150
const DATA_LIMIT = 8_000
const NAVIGATION_LIMIT = 30_000

function Bar() {
  const pathname = usePathname()
  const search = useSearchParams().toString()
  const { id, pending, committed } = useSyncExternalStore(
    subscribeToNavigation,
    getNavigationState,
    getServerNavigationState
  )
  // First loads only: background refreshes of data already on screen don't count.
  const loading = useIsFetching({
    predicate: (query) => query.state.data === undefined,
  })
  const [value, setValue] = useState<number | null>(null)

  useEffect(() => {
    commitNavigation(`${pathname}?${search}`)
  }, [pathname, search])

  useEffect(() => {
    if (!pending) return
    let trickle: number | undefined
    const show = window.setTimeout(() => {
      setValue(0.15)
      trickle = window.setInterval(
        () => setValue((now) => now && now + (0.9 - now) * 0.08),
        200
      )
    }, SHOW_AFTER)
    const limit = window.setTimeout(endNavigation, NAVIGATION_LIMIT)
    return () => {
      window.clearTimeout(show)
      window.clearTimeout(limit)
      window.clearInterval(trickle)
    }
  }, [id, pending])

  useEffect(() => {
    if (!pending || !committed) return
    const jump = window.setTimeout(() =>
      setValue((now) => now && Math.max(now, 0.7))
    )
    const limit = window.setTimeout(endNavigation, DATA_LIMIT)
    return () => {
      window.clearTimeout(jump)
      window.clearTimeout(limit)
    }
  }, [id, pending, committed])

  useEffect(() => {
    if (!pending || !committed || loading) return
    const settle = window.setTimeout(endNavigation, SETTLE)
    return () => window.clearTimeout(settle)
  }, [id, pending, committed, loading])

  useEffect(() => {
    if (pending) return
    const fill = window.setTimeout(() => setValue((now) => now && 1))
    const hide = window.setTimeout(() => setValue(null), 250)
    return () => {
      window.clearTimeout(fill)
      window.clearTimeout(hide)
    }
  }, [pending])

  if (value === null) return null
  return (
    <div
      role="progressbar"
      aria-label="Loading page"
      className="pointer-events-none fixed inset-x-0 top-0 z-[100] h-[3px]"
    >
      <div
        className="h-full origin-left bg-primary transition-transform duration-200 ease-out motion-reduce:transition-none"
        style={{ transform: `scaleX(${value})` }}
      />
    </div>
  )
}

export function RouteProgress() {
  return (
    <Suspense fallback={null}>
      <Bar />
    </Suspense>
  )
}
