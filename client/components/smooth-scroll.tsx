"use client"

import { useEffect, useState, type ReactNode } from "react"
import { usePathname } from "next/navigation"
import { ReactLenis } from "lenis/react"

export function SmoothScroll({ children }: { children: ReactNode }) {
  const pathname = usePathname()
  const [enabled, setEnabled] = useState(false)

  useEffect(() => {
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)")
    const syncPreference = () => setEnabled(!preference.matches)

    syncPreference()
    preference.addEventListener("change", syncPreference)
    return () => preference.removeEventListener("change", syncPreference)
  }, [])

  return (
    <>
      {enabled && !pathname.startsWith("/dashboard") && (
        <ReactLenis root options={{ autoRaf: true }} />
      )}
      {children}
    </>
  )
}
