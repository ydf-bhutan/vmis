import type { Role } from "@/features/permissions/types/role"

const STORAGE_KEY = "vmis-demo-role-overrides-v1"

export type DemoRoleOverrides = {
  upserts: Role[]
  deletedIds: string[]
}

const EMPTY_OVERRIDES: DemoRoleOverrides = { upserts: [], deletedIds: [] }
const listeners = new Set<() => void>()
let cachedOverrides: DemoRoleOverrides | undefined

export function readDemoRoleOverrides(): DemoRoleOverrides {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY)
    if (!stored) return EMPTY_OVERRIDES
    const parsed: unknown = JSON.parse(stored)
    if (
      parsed &&
      typeof parsed === "object" &&
      "upserts" in parsed &&
      Array.isArray(parsed.upserts) &&
      "deletedIds" in parsed &&
      Array.isArray(parsed.deletedIds)
    ) {
      return parsed as DemoRoleOverrides
    }
  } catch {
    // Use the API or bundled demo catalog when browser storage is unavailable.
  }
  return EMPTY_OVERRIDES
}

export function getDemoRoleOverridesSnapshot(): DemoRoleOverrides {
  if (typeof window === "undefined") return EMPTY_OVERRIDES
  cachedOverrides ??= readDemoRoleOverrides()
  return cachedOverrides
}

export function subscribeToDemoRoleOverrides(listener: () => void) {
  listeners.add(listener)
  const handleStorage = (event: StorageEvent) => {
    if (event.key !== STORAGE_KEY) return
    cachedOverrides = undefined
    listeners.forEach((notify) => notify())
  }
  window.addEventListener("storage", handleStorage)
  return () => {
    listeners.delete(listener)
    window.removeEventListener("storage", handleStorage)
  }
}

export function mergeDemoRoleOverrides(
  roles: Role[],
  overrides: DemoRoleOverrides
): Role[] {
  const deleted = new Set(overrides.deletedIds)
  const merged = roles.filter((role) => !deleted.has(role.id))
  for (const override of overrides.upserts) {
    const index = merged.findIndex((role) => role.id === override.id)
    if (index === -1) merged.push(override)
    else merged[index] = override
  }
  return merged
}

function saveOverrides(overrides: DemoRoleOverrides) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(overrides))
  } catch {
    // Local demo edits stay in memory for this visit if storage is blocked.
  }
  cachedOverrides = overrides
  listeners.forEach((listener) => listener())
}

export function upsertDemoRole(role: Role) {
  const overrides = readDemoRoleOverrides()
  saveOverrides({
    upserts: [...overrides.upserts.filter((item) => item.id !== role.id), role],
    deletedIds: overrides.deletedIds.filter((id) => id !== role.id),
  })
}

export function deleteDemoRole(roleId: string) {
  const overrides = readDemoRoleOverrides()
  saveOverrides({
    upserts: overrides.upserts.filter((role) => role.id !== roleId),
    deletedIds: [...new Set([...overrides.deletedIds, roleId])],
  })
}
