"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import {
  ClipboardList,
  LayoutDashboard,
  LogOut,
  Settings,
  UserRound,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { useLogout } from "@/features/auth/hooks/use-logout"
import { UserAvatar } from "@/features/users/components/user-avatar"
import { userDisplayName } from "@/features/users/lib/user-identity"
import type { User } from "@/features/users/types/user"

export function UserAccountMenu({ user }: { user: User }) {
  const router = useRouter()
  const logout = useLogout()
  const name = userDisplayName(user)

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button variant="ghost" size="icon" aria-label="Open account menu" />
        }
      >
        <UserAvatar user={user} className="size-8" />
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="w-64 max-w-[calc(100vw-2rem)]"
      >
        <DropdownMenuGroup>
          <DropdownMenuLabel className="grid gap-1">
            <span className="truncate text-sm font-medium">{name}</span>
            <span className="truncate text-xs font-normal text-muted-foreground">
              {user.email}
            </span>
          </DropdownMenuLabel>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuGroup>
          <DropdownMenuItem render={<Link href="/dashboard" />}>
            <LayoutDashboard /> Dashboard
          </DropdownMenuItem>
          {user.permissions.includes("profile.read") && (
            <DropdownMenuItem render={<Link href="/dashboard/profile" />}>
              <UserRound /> My profile
            </DropdownMenuItem>
          )}

          <DropdownMenuItem render={<Link href="/dashboard/settings" />}>
            <Settings /> Account settings
          </DropdownMenuItem>
          <DropdownMenuItem
            render={<Link href="/dashboard/my-coordinator-applications" />}
          >
            <ClipboardList /> My coordinator applications
          </DropdownMenuItem>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          disabled={logout.isPending}
          onClick={() =>
            logout.mutate(undefined, {
              onSettled: () => router.replace("/login"),
            })
          }
        >
          <LogOut /> {logout.isPending ? "Logging out…" : "Log out"}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
