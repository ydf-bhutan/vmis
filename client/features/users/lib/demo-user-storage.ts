import { demoUsers } from "@/features/users/data/demo-users"
import type { ManagedUser, ManagedUserInput } from "@/features/users/types/managed-user"

const STORAGE_KEY = "vmis.demo-managed-users.v1"

export function getDemoUsers(): ManagedUser[] {
  if (typeof window === "undefined") return demoUsers
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY)
    return stored ? JSON.parse(stored) as ManagedUser[] : demoUsers
  } catch {
    return demoUsers
  }
}

function saveDemoUsers(users: ManagedUser[]) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(users))
  window.dispatchEvent(new Event("vmis-demo-users-changed"))
}

export function saveDemoUser(input: ManagedUserInput, id?: string): ManagedUser {
  const users = getDemoUsers()
  const existing = users.find((user) => user.id === id)
  const user: ManagedUser = existing
    ? { ...existing, ...input }
    : { ...input, id: `${Date.now()}`, status: "PENDING", activationSent: "Just now", lastLogin: "Never" }
  saveDemoUsers(existing ? users.map((item) => item.id === id ? user : item) : [user, ...users])
  return user
}

export function updateDemoUserStatus(id: string, active: boolean) {
  saveDemoUsers(getDemoUsers().map((user) => user.id === id ? { ...user, status: active ? "ACTIVE" : "INACTIVE" } : user))
}

export function resendDemoActivation(id: string) {
  saveDemoUsers(getDemoUsers().map((user) => user.id === id ? { ...user, activationSent: "Just now" } : user))
}
