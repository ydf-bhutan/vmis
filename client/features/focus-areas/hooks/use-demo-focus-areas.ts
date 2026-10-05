"use client"

import { useEffect, useState } from "react"
import {
  getDemoFocusAreas,
  FOCUS_AREAS_CHANGED_EVENT,
} from "@/features/focus-areas/lib/demo-focus-area-storage"
import type { FocusArea } from "@/features/focus-areas/types/focus-area"

export function useDemoFocusAreas() {
  const [focusAreas, setFocusAreas] = useState<FocusArea[] | null>(null)
  useEffect(() => {
    const update = () => setFocusAreas(getDemoFocusAreas())
    update()
    window.addEventListener("storage", update)
    window.addEventListener(FOCUS_AREAS_CHANGED_EVENT, update)
    return () => {
      window.removeEventListener("storage", update)
      window.removeEventListener(FOCUS_AREAS_CHANGED_EVENT, update)
    }
  }, [])
  return focusAreas
}
