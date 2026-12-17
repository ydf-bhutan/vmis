"use client"

import { useLayoutEffect } from "react"
import { usePathname } from "next/navigation"
import { useQuery } from "@tanstack/react-query"
import { getCurrentUser } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import {
  isDashboardPath,
  paintAppearance,
  recallAppearance,
  rememberAppearance,
} from "../lib/appearance"

/** Keeps the page in step with the account, the device theme and other tabs. */
export function AppearanceSync() {
  const active = isDashboardPath(usePathname() ?? "")
  // Watches the signed-in user other components load; never requests it.
  const { data: account } = useQuery({
    queryKey: userQueryKeys.current(),
    queryFn: ({ signal }) => getCurrentUser(signal),
    enabled: false,
    select: (user) => user.appearance ?? null,
  })

  useLayoutEffect(() => {
    if (account !== undefined) rememberAppearance(account)
  }, [account])

  useLayoutEffect(() => {
    const paint = () => paintAppearance(active ? recallAppearance() : null)
    paint()
    if (!active) return
    const device = window.matchMedia("(prefers-color-scheme: dark)")
    device.addEventListener("change", paint)
    window.addEventListener("storage", paint)
    return () => {
      device.removeEventListener("change", paint)
      window.removeEventListener("storage", paint)
    }
  }, [account, active])

  return null
}
