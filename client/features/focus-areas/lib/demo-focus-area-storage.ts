import { demoFocusAreas } from "@/features/focus-areas/data/demo-focus-areas"
import { cleanDescription } from "@/features/focus-areas/lib/description"
import type {
  FocusArea,
  FocusAreaInput,
} from "@/features/focus-areas/types/focus-area"

const STORAGE_KEY = "vmis.demo-focus-areas.v1"
export const FOCUS_AREAS_CHANGED_EVENT = "vmis-demo-focus-areas-changed"

function isFocusArea(value: unknown): value is FocusArea {
  if (!value || typeof value !== "object") return false
  const item = value as Record<string, unknown>
  return (
    typeof item.id === "string" &&
    typeof item.number === "number" &&
    Number.isInteger(item.number) &&
    item.number > 0 &&
    typeof item.name === "string" &&
    typeof item.description === "string" &&
    typeof item.descriptionHtml === "string"
  )
}

export function getDemoFocusAreas(): FocusArea[] {
  if (typeof window === "undefined") return demoFocusAreas
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY)
    if (!stored) return demoFocusAreas
    const parsed: unknown = JSON.parse(stored)
    return Array.isArray(parsed) && parsed.every(isFocusArea)
      ? parsed
      : demoFocusAreas
  } catch {
    return demoFocusAreas
  }
}

function persist(focusAreas: FocusArea[]) {
  // Let writes fail visibly instead of showing a success toast for unsaved work.
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(focusAreas))
  window.dispatchEvent(new Event(FOCUS_AREAS_CHANGED_EVENT))
}

export function saveDemoFocusArea(
  input: FocusAreaInput,
  id?: string
): FocusArea {
  const focusAreas = getDemoFocusAreas()
  const existing = focusAreas.find((item) => item.id === id)
  if (id && !existing)
    throw new Error(
      "This focus area no longer exists. Return to the list and try again."
    )
  const name = input.name.trim()
  const description = cleanDescription(input.descriptionHtml)
  if (!name || name.length > 120)
    throw new Error("Enter a focus area name with 1–120 characters.")
  if (!description.text || description.text.length > 5000)
    throw new Error("Enter a description with 1–5,000 characters.")
  if (
    focusAreas.some(
      (item) => item.id !== id && item.name.toLowerCase() === name.toLowerCase()
    )
  )
    throw new Error("A focus area with this name already exists.")
  const item: FocusArea = {
    id: existing?.id ?? crypto.randomUUID(),
    number:
      existing?.number ??
      Math.max(0, ...focusAreas.map((goal) => goal.number)) + 1,
    name,
    description: description.text,
    descriptionHtml: description.html,
  }
  persist(
    existing
      ? focusAreas.map((goal) => (goal.id === id ? item : goal))
      : [...focusAreas, item]
  )
  return item
}

export function deleteDemoFocusArea(id: string) {
  persist(getDemoFocusAreas().filter((item) => item.id !== id))
}
