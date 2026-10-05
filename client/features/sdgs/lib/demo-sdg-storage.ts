import { demoSdgs } from "@/features/sdgs/data/demo-sdgs"
import { cleanDescription } from "@/features/sdgs/lib/description"
import type { Sdg, SdgInput } from "@/features/sdgs/types/sdg"

const STORAGE_KEY = "vmis.demo-sdgs.v1"
export const SDGS_CHANGED_EVENT = "vmis-demo-sdgs-changed"

function isSdg(value: unknown): value is Sdg {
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

export function getDemoSdgs(): Sdg[] {
  if (typeof window === "undefined") return demoSdgs
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY)
    if (!stored) return demoSdgs
    const parsed: unknown = JSON.parse(stored)
    return Array.isArray(parsed) && parsed.every(isSdg) ? parsed : demoSdgs
  } catch {
    return demoSdgs
  }
}

function persist(sdgs: Sdg[]) {
  // Let writes fail visibly instead of showing a success toast for unsaved work.
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(sdgs))
  window.dispatchEvent(new Event(SDGS_CHANGED_EVENT))
}

export function saveDemoSdg(input: SdgInput, id?: string): Sdg {
  const sdgs = getDemoSdgs()
  const existing = sdgs.find((item) => item.id === id)
  if (id && !existing)
    throw new Error(
      "This SDG no longer exists. Return to the list and try again."
    )
  const name = input.name.trim()
  const description = cleanDescription(input.descriptionHtml)
  if (!name || name.length > 120)
    throw new Error("Enter an SDG name with 1–120 characters.")
  if (!description.text || description.text.length > 5000)
    throw new Error("Enter a description with 1–5,000 characters.")
  if (
    sdgs.some(
      (item) => item.id !== id && item.name.toLowerCase() === name.toLowerCase()
    )
  )
    throw new Error("An SDG with this name already exists.")
  const item: Sdg = {
    id: existing?.id ?? crypto.randomUUID(),
    number:
      existing?.number ?? Math.max(0, ...sdgs.map((goal) => goal.number)) + 1,
    name,
    description: description.text,
    descriptionHtml: description.html,
  }
  persist(
    existing
      ? sdgs.map((goal) => (goal.id === id ? item : goal))
      : [...sdgs, item]
  )
  return item
}

export function deleteDemoSdg(id: string) {
  persist(getDemoSdgs().filter((item) => item.id !== id))
}
