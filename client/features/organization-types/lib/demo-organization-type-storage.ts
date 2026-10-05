import { demoOrganizationTypes } from "@/features/organization-types/data/demo-organization-types"
import { cleanDescription } from "@/features/organization-types/lib/description"
import type {
  OrganizationType,
  OrganizationTypeInput,
} from "@/features/organization-types/types/organization-type"

const STORAGE_KEY = "vmis.demo-organization-types.v1"
export const ORGANIZATION_TYPES_CHANGED_EVENT =
  "vmis-demo-organization-types-changed"

function isOrganizationType(value: unknown): value is OrganizationType {
  if (!value || typeof value !== "object") return false
  const item = value as Record<string, unknown>
  return (
    typeof item.active === "boolean" &&
    typeof item.id === "string" &&
    typeof item.number === "number" &&
    Number.isInteger(item.number) &&
    item.number > 0 &&
    typeof item.name === "string" &&
    typeof item.description === "string" &&
    typeof item.descriptionHtml === "string"
  )
}

export function getDemoOrganizationTypes(): OrganizationType[] {
  if (typeof window === "undefined") return demoOrganizationTypes
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY)
    if (!stored) return demoOrganizationTypes
    const parsed: unknown = JSON.parse(stored)
    return Array.isArray(parsed) && parsed.every(isOrganizationType)
      ? parsed
      : demoOrganizationTypes
  } catch {
    return demoOrganizationTypes
  }
}

function persist(organizationTypes: OrganizationType[]) {
  // Let writes fail visibly instead of showing a success toast for unsaved work.
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(organizationTypes))
  window.dispatchEvent(new Event(ORGANIZATION_TYPES_CHANGED_EVENT))
}

export function saveDemoOrganizationType(
  input: OrganizationTypeInput,
  id?: string
): OrganizationType {
  const organizationTypes = getDemoOrganizationTypes()
  const existing = organizationTypes.find((item) => item.id === id)
  if (id && !existing)
    throw new Error(
      "This organization type no longer exists. Return to the list and try again."
    )
  const name = input.name.trim()
  const description = cleanDescription(input.descriptionHtml)
  if (!name || name.length > 120)
    throw new Error("Enter a organization type name with 1–120 characters.")
  if (!description.text || description.text.length > 5000)
    throw new Error("Enter a description with 1–5,000 characters.")
  if (
    organizationTypes.some(
      (item) => item.id !== id && item.name.toLowerCase() === name.toLowerCase()
    )
  )
    throw new Error("A organization type with this name already exists.")
  const item: OrganizationType = {
    active: existing?.active ?? true,
    id: existing?.id ?? crypto.randomUUID(),
    number:
      existing?.number ??
      Math.max(0, ...organizationTypes.map((goal) => goal.number)) + 1,
    name,
    description: description.text,
    descriptionHtml: description.html,
  }
  persist(
    existing
      ? organizationTypes.map((goal) => (goal.id === id ? item : goal))
      : [...organizationTypes, item]
  )
  return item
}

export function deleteDemoOrganizationType(id: string) {
  persist(getDemoOrganizationTypes().filter((item) => item.id !== id))
}

export function updateDemoOrganizationTypeStatus(id: string, active: boolean) {
  const items = getDemoOrganizationTypes()
  if (!items.some((item) => item.id === id))
    throw new Error("Organization type not found.")
  persist(items.map((item) => (item.id === id ? { ...item, active } : item)))
}
