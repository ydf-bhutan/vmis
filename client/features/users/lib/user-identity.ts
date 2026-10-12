import type { User } from "../types/user"

export function userDisplayName(
  user?: Pick<
    User,
    "full_name" | "first_name" | "middle_name" | "last_name" | "username"
  >
) {
  return (
    user?.full_name?.trim() ||
    [user?.first_name, user?.middle_name, user?.last_name]
      .filter(Boolean)
      .join(" ")
      .trim() ||
    user?.username ||
    "My account"
  )
}

export function userInitials(name: string) {
  return (
    name
      .split(/[\s._-]+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase())
      .join("") || "VM"
  )
}
