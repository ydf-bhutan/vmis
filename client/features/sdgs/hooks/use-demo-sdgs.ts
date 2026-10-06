"use client"

import { useEffect, useState } from "react"
import {
  getDemoSdgs,
  SDGS_CHANGED_EVENT,
} from "@/features/sdgs/lib/demo-sdg-storage"
import type { Sdg } from "@/features/sdgs/types/sdg"

export function useDemoSdgs() {
  const [sdgs, setSdgs] = useState<Sdg[] | null>(null)
  useEffect(() => {
    const update = () => setSdgs(getDemoSdgs())
    update()
    window.addEventListener("storage", update)
    window.addEventListener(SDGS_CHANGED_EVENT, update)
    return () => {
      window.removeEventListener("storage", update)
      window.removeEventListener(SDGS_CHANGED_EVENT, update)
    }
  }, [])
  return sdgs
}
