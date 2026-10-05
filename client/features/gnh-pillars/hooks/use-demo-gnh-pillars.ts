"use client"

import { useEffect, useState } from "react"
import {
  getDemoGnhPillars,
  GNH_PILLARS_CHANGED_EVENT,
} from "@/features/gnh-pillars/lib/demo-gnh-pillar-storage"
import type { GnhPillar } from "@/features/gnh-pillars/types/gnh-pillar"

export function useDemoGnhPillars() {
  const [gnhPillars, setGnhPillars] = useState<GnhPillar[] | null>(null)
  useEffect(() => {
    const update = () => setGnhPillars(getDemoGnhPillars())
    update()
    window.addEventListener("storage", update)
    window.addEventListener(GNH_PILLARS_CHANGED_EVENT, update)
    return () => {
      window.removeEventListener("storage", update)
      window.removeEventListener(GNH_PILLARS_CHANGED_EVENT, update)
    }
  }, [])
  return gnhPillars
}
