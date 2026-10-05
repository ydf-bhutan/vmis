import { demoGnhPillars } from "@/features/gnh-pillars/data/demo-gnh-pillars"
import { cleanDescription } from "@/features/gnh-pillars/lib/description"
import type {
  GnhPillar,
  GnhPillarInput,
} from "@/features/gnh-pillars/types/gnh-pillar"

const STORAGE_KEY = "vmis.demo-gnh-pillars.v1"
export const GNH_PILLARS_CHANGED_EVENT = "vmis-demo-gnh-pillars-changed"

function isGnhPillar(value: unknown): value is GnhPillar {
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

export function getDemoGnhPillars(): GnhPillar[] {
  if (typeof window === "undefined") return demoGnhPillars
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY)
    if (!stored) return demoGnhPillars
    const parsed: unknown = JSON.parse(stored)
    return Array.isArray(parsed) && parsed.every(isGnhPillar)
      ? parsed
      : demoGnhPillars
  } catch {
    return demoGnhPillars
  }
}

function persist(gnhPillars: GnhPillar[]) {
  // Let writes fail visibly instead of showing a success toast for unsaved work.
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(gnhPillars))
  window.dispatchEvent(new Event(GNH_PILLARS_CHANGED_EVENT))
}

export function saveDemoGnhPillar(
  input: GnhPillarInput,
  id?: string
): GnhPillar {
  const gnhPillars = getDemoGnhPillars()
  const existing = gnhPillars.find((item) => item.id === id)
  if (id && !existing)
    throw new Error(
      "This GNH pillar no longer exists. Return to the list and try again."
    )
  const name = input.name.trim()
  const description = cleanDescription(input.descriptionHtml)
  if (!name || name.length > 120)
    throw new Error("Enter a pillar name with 1–120 characters.")
  if (!description.text || description.text.length > 5000)
    throw new Error("Enter a description with 1–5,000 characters.")
  if (
    gnhPillars.some(
      (item) => item.id !== id && item.name.toLowerCase() === name.toLowerCase()
    )
  )
    throw new Error("A pillar with this name already exists.")
  const item: GnhPillar = {
    id: existing?.id ?? crypto.randomUUID(),
    number:
      existing?.number ??
      Math.max(0, ...gnhPillars.map((goal) => goal.number)) + 1,
    name,
    description: description.text,
    descriptionHtml: description.html,
  }
  persist(
    existing
      ? gnhPillars.map((goal) => (goal.id === id ? item : goal))
      : [...gnhPillars, item]
  )
  return item
}

export function deleteDemoGnhPillar(id: string) {
  persist(getDemoGnhPillars().filter((item) => item.id !== id))
}
