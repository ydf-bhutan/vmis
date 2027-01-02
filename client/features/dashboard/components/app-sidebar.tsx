"use client"

import { useState } from "react"
import Image from "next/image"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { ChevronRight, X } from "lucide-react"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSkeleton,
  SidebarMenuSub,
  SidebarMenuSubButton,
  SidebarMenuSubItem,
  SidebarRail,
  useSidebar,
} from "@/components/ui/sidebar"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { NavUser } from "./nav-user"
import { NavigationSearch } from "./navigation-search"
import { useNavigation } from "../hooks/use-navigation"
import { useNavigationPreferences } from "../hooks/use-navigation-preferences"
import { useUnreadCount } from "@/features/notifications/hooks/use-notifications"
import { navigationItemActive, type NavigationGroup } from "../lib/navigation"

const activeStyle =
  "data-active:bg-orange-50 data-active:font-medium data-active:text-orange-800 dark:data-active:bg-sidebar-accent dark:data-active:text-primary-text"

function NavigationSection({
  group,
  pathname,
  savedOpen,
  remember,
}: {
  group: NavigationGroup
  pathname: string
  savedOpen?: boolean
  remember: (group: string, open: boolean) => void
}) {
  const { state, isMobile, setOpenMobile } = useSidebar()
  const active = group.items.some((item) =>
    navigationItemActive(pathname, item)
  )
  const [choice, setChoice] = useState<{
    pathname: string
    open: boolean | null
  }>({ pathname, open: null })
  if (choice.pathname !== pathname) {
    setChoice({ pathname, open: null })
  }
  const open =
    (choice.pathname === pathname ? choice.open : null) ??
    (active || savedOpen === true)
  const Icon = group.icon
  const closeMobile = () => setOpenMobile(false)

  if (state === "collapsed" && !isMobile)
    return (
      <SidebarMenuItem>
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <SidebarMenuButton
                isActive={active}
                aria-label={group.label}
                title={group.label}
                className={activeStyle}
              />
            }
          >
            <Icon />
            <span>{group.label}</span>
          </DropdownMenuTrigger>
          <DropdownMenuContent
            side="right"
            align="start"
            sideOffset={8}
            className="w-64"
          >
            <DropdownMenuGroup>
              <DropdownMenuLabel>{group.label}</DropdownMenuLabel>
              {group.items.map((item) => (
                <DropdownMenuItem
                  key={item.href}
                  render={<Link href={item.href} />}
                  aria-current={
                    navigationItemActive(pathname, item) ? "page" : undefined
                  }
                >
                  <item.icon />
                  <span>{item.label}</span>
                </DropdownMenuItem>
              ))}
            </DropdownMenuGroup>
          </DropdownMenuContent>
        </DropdownMenu>
      </SidebarMenuItem>
    )

  return (
    <Collapsible
      open={open}
      onOpenChange={(next) => {
        setChoice({ pathname, open: next })
        remember(group.id, next)
      }}
      className="group/navigation-section"
      render={<SidebarMenuItem />}
    >
      <CollapsibleTrigger
        render={
          <SidebarMenuButton
            isActive={active}
            className={`text-[0.8125rem] ${activeStyle}`}
          />
        }
      >
        <Icon />
        <span>{group.label}</span>
        <ChevronRight className="ml-auto size-3.5 transition-transform group-data-open/navigation-section:rotate-90 motion-reduce:transition-none" />
      </CollapsibleTrigger>
      <CollapsibleContent>
        <SidebarMenuSub className="my-1 gap-0.5">
          {group.items.map((item) => (
            <SidebarMenuSubItem key={item.href}>
              <SidebarMenuSubButton
                render={<Link href={item.href} />}
                onClick={closeMobile}
                isActive={navigationItemActive(pathname, item)}
                aria-current={
                  navigationItemActive(pathname, item) ? "page" : undefined
                }
                className={`h-auto min-h-7 py-1 text-[0.8125rem] [&>span:last-child]:overflow-visible [&>span:last-child]:text-clip [&>span:last-child]:whitespace-normal ${activeStyle}`}
              >
                <span className="min-w-0 leading-snug break-words">
                  {item.label}
                </span>
              </SidebarMenuSubButton>
            </SidebarMenuSubItem>
          ))}
        </SidebarMenuSub>
      </CollapsibleContent>
    </Collapsible>
  )
}

export function AppSidebar({ ready }: { ready: boolean }) {
  const { isMobile, setOpenMobile } = useSidebar()
  return (
    <Sidebar collapsible="icon" className="border-r border-border bg-card">
      <SidebarHeader className="h-14 shrink-0 justify-center border-b border-border px-3 group-data-[collapsible=icon]:px-2">
        <div className="flex min-w-0 items-center gap-2">
          <Link
            href="/dashboard"
            onClick={() => setOpenMobile(false)}
            className="flex min-w-0 flex-1 items-center gap-2.5 overflow-hidden"
            aria-label="VMIS Dashboard"
          >
            <Image
              src="/images/brand/logo.png"
              alt=""
              width={40}
              height={40}
              className="size-9 shrink-0 object-contain group-data-[collapsible=icon]:size-7 dark:invert"
            />
            <span className="min-w-0 leading-tight group-data-[collapsible=icon]:hidden">
              <span className="block text-sm font-semibold">VMIS</span>
              <span className="block truncate text-[0.6875rem] text-muted-foreground">
                Bhutan Youth Development Fund
              </span>
            </span>
          </Link>
          {isMobile && (
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label="Close navigation"
              onClick={() => setOpenMobile(false)}
            >
              <X />
            </Button>
          )}
        </div>
      </SidebarHeader>
      <SidebarContent className="gap-0 overscroll-contain px-2 py-3">
        {ready ? <WorkspaceNavigation /> : <WorkspaceNavigationPending />}
      </SidebarContent>
      <SidebarFooter className="shrink-0 border-t border-border p-2 pb-[max(0.5rem,env(safe-area-inset-bottom))]">
        {ready ? (
          <NavUser />
        ) : (
          <div
            aria-hidden="true"
            className="flex h-12 items-center gap-2 rounded-md px-2 group-data-[collapsible=icon]:size-8 group-data-[collapsible=icon]:p-0"
          >
            <Skeleton className="size-8 shrink-0 rounded-full" />
            <div className="grid min-w-0 flex-1 gap-1 group-data-[collapsible=icon]:hidden">
              <Skeleton className="h-4 w-24 max-w-full" />
              <Skeleton className="h-3 w-32 max-w-full" />
            </div>
            <Skeleton className="h-4 w-3 shrink-0 group-data-[collapsible=icon]:hidden" />
          </div>
        )}
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}

function WorkspaceNavigationPending() {
  return (
    <div aria-hidden="true">
      <SidebarGroup className="px-0 py-0">
        <SidebarMenuSkeleton
          showIcon
          textWidth="38%"
          className="border border-border bg-background"
        />
      </SidebarGroup>
      <SidebarGroup className="px-0 pt-3 pb-0">
        <SidebarMenu className="gap-1">
          {["44%", "53%"].map((width) => (
            <SidebarMenuItem key={width}>
              <SidebarMenuSkeleton showIcon textWidth={width} />
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      </SidebarGroup>
      <SidebarGroup className="px-0 py-2">
        <SidebarGroupLabel className="px-2 text-[0.625rem] tracking-wider uppercase">
          Workspace
        </SidebarGroupLabel>
        <SidebarMenu className="gap-1">
          {["57%", "43%", "62%", "48%", "54%"].map((width) => (
            <SidebarMenuItem key={width}>
              <SidebarMenuSkeleton showIcon textWidth={width} />
              <Skeleton className="absolute top-3 right-2 size-2 group-data-[collapsible=icon]:hidden" />
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      </SidebarGroup>
    </div>
  )
}

function WorkspaceNavigation() {
  const pathname = usePathname().replace(/\/+$/, "") || "/"
  const { groups, primary, accountId } = useNavigation()
  const { preferences, remember } = useNavigationPreferences(accountId)
  const { setOpenMobile } = useSidebar()
  const unreadCount = useUnreadCount().data ?? 0

  return (
    <>
      <SidebarGroup className="px-0 py-0">
        <NavigationSearch />
      </SidebarGroup>
      <SidebarGroup className="px-0 pt-3 pb-0">
        <SidebarMenu className="gap-1">
          {primary.map((item) => (
            <SidebarMenuItem key={item.href}>
              <SidebarMenuButton
                render={<Link href={item.href} />}
                tooltip={item.label}
                aria-label={
                  item.href === "/dashboard/notifications" && unreadCount
                    ? "Notifications, unread notifications"
                    : undefined
                }
                onClick={() => setOpenMobile(false)}
                isActive={navigationItemActive(pathname, item)}
                aria-current={
                  navigationItemActive(pathname, item) ? "page" : undefined
                }
                className={`text-[0.8125rem] ${activeStyle}`}
              >
                <span className="relative flex size-4 shrink-0 items-center justify-center">
                  <item.icon className="size-4" />
                  {item.href === "/dashboard/notifications" &&
                    unreadCount > 0 && (
                      <span
                        aria-hidden="true"
                        className="absolute -top-0.5 -right-0.5 size-2 rounded-full bg-primary ring-2 ring-sidebar"
                      />
                    )}
                </span>
                <span>{item.label}</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      </SidebarGroup>
      <SidebarGroup className="px-0 py-2">
        <SidebarGroupLabel className="px-2 text-[0.625rem] tracking-wider uppercase">
          Workspace
        </SidebarGroupLabel>
        <SidebarMenu className="gap-1" aria-label="Workspace navigation">
          {groups.map((group) => (
            <NavigationSection
              key={`${accountId}:${group.id}`}
              group={group}
              pathname={pathname}
              savedOpen={preferences[group.id]}
              remember={remember}
            />
          ))}
        </SidebarMenu>
      </SidebarGroup>
    </>
  )
}
