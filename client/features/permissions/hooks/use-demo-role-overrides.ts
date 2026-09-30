import { useSyncExternalStore } from "react"

import {
  getDemoRoleOverridesSnapshot,
  subscribeToDemoRoleOverrides,
} from "@/features/permissions/lib/demo-role-storage"
import type { DemoRoleOverrides } from "@/features/permissions/lib/demo-role-storage"

const EMPTY_OVERRIDES: DemoRoleOverrides = { upserts: [], deletedIds: [] }

export function useDemoRoleOverrides() {
  return useSyncExternalStore(
    subscribeToDemoRoleOverrides,
    getDemoRoleOverridesSnapshot,
    () => EMPTY_OVERRIDES
  )
}
