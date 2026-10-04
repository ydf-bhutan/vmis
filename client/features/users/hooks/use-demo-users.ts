"use client"

import { useEffect, useState } from "react"
import { getDemoUsers } from "@/features/users/lib/demo-user-storage"
import type { ManagedUser } from "@/features/users/types/managed-user"

export function useDemoUsers() {
  const [users, setUsers] = useState<ManagedUser[] | null>(null)
  useEffect(() => {
    const update = () => setUsers(getDemoUsers())
    update()
    window.addEventListener("storage", update)
    window.addEventListener("vmis-demo-users-changed", update)
    return () => {
      window.removeEventListener("storage", update)
      window.removeEventListener("vmis-demo-users-changed", update)
    }
  }, [])
  return users
}
