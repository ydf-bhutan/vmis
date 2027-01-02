"use client"

import { useRouter } from "next/navigation"

import Link from "next/link"
import { UserAvatar } from "@/features/users/components/user-avatar"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from "@/components/ui/sidebar"
import {
  ChevronsUpDownIcon,
  UserRoundIcon,
  Settings2Icon,
  LogOutIcon,
  PaletteIcon,
  FileTextIcon,
  ShieldCheckIcon,
} from "lucide-react"
import { useLogout } from "@/features/auth/hooks/use-logout"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { userDisplayName } from "@/features/users/lib/user-identity"

export function NavUser() {
  const { isMobile, setOpenMobile } = useSidebar()
  const { data: user } = useCurrentUser()
  const name = userDisplayName(user)
  const router = useRouter()
  const logout = useLogout()

  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <SidebarMenuButton size="lg" className="aria-expanded:bg-muted" />
            }
          >
            <UserAvatar user={user} />
            <div className="grid flex-1 text-left text-sm leading-tight">
              <span className="truncate font-medium">{name}</span>
              <span className="truncate text-xs">{user?.email}</span>
            </div>
            <ChevronsUpDownIcon className="ml-auto size-4" />
          </DropdownMenuTrigger>
          <DropdownMenuContent
            className="w-64 max-w-[calc(100vw-2rem)]"
            side={isMobile ? "bottom" : "right"}
            align="end"
            sideOffset={4}
          >
            <DropdownMenuGroup>
              <DropdownMenuLabel className="p-0 font-normal">
                <div className="flex items-center gap-2 px-1 py-1.5 text-left text-sm">
                  <UserAvatar user={user} />
                  <div className="grid flex-1 text-left text-sm leading-tight">
                    <span className="truncate font-medium">{name}</span>
                    <span className="truncate text-xs">{user?.email}</span>
                  </div>
                </div>
              </DropdownMenuLabel>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuGroup>
              {user?.permissions.includes("profile.read") && (
                <DropdownMenuItem
                  render={<Link href="/dashboard/profile" />}
                  onClick={() => setOpenMobile(false)}
                >
                  <UserRoundIcon /> My profile
                </DropdownMenuItem>
              )}

              <DropdownMenuItem
                render={<Link href="/dashboard/settings" />}
                onClick={() => setOpenMobile(false)}
              >
                <Settings2Icon />
                Account settings
              </DropdownMenuItem>
              <DropdownMenuItem
                render={<Link href="/dashboard/settings/appearance" />}
                onClick={() => setOpenMobile(false)}
              >
                <PaletteIcon /> Appearance
              </DropdownMenuItem>
              <DropdownMenuItem
                render={<Link href="/privacy" />}
                onClick={() => setOpenMobile(false)}
              >
                <ShieldCheckIcon /> Privacy policy
              </DropdownMenuItem>
              <DropdownMenuItem
                render={<Link href="/terms" />}
                onClick={() => setOpenMobile(false)}
              >
                <FileTextIcon /> Terms of service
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
              <LogOutIcon />
              {logout.isPending ? "Logging out..." : "Log out"}
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </SidebarMenuItem>
    </SidebarMenu>
  )
}
