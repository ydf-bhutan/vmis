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
  SidebarMenuSub,
  SidebarMenuSubButton,
  SidebarMenuSubItem,
  SidebarRail,
  useSidebar,
} from "@/components/ui/sidebar"
import { Button } from "@/components/ui/button"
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
import { navigationItemActive, type NavigationGroup } from "../lib/navigation"

const activeStyle =
  "data-active:bg-orange-50 data-active:font-medium data-active:text-orange-800 dark:data-active:bg-orange-950/40 dark:data-active:text-orange-200"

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
            className={`text-[13px] ${activeStyle}`}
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
                className={`h-auto min-h-7 py-1 text-[13px] [&>span:last-child]:overflow-visible [&>span:last-child]:text-clip [&>span:last-child]:whitespace-normal ${activeStyle}`}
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

export function AppSidebar() {
  const pathname = usePathname().replace(/\/+$/, "") || "/"
  const { groups, primary, accountId } = useNavigation()
  const { preferences, remember } = useNavigationPreferences(accountId)
  const { isMobile, setOpenMobile } = useSidebar()
  return (
    <Sidebar collapsible="icon" className="border-r border-border bg-card">
      <SidebarHeader className="h-14 justify-center border-b border-border px-3 group-data-[collapsible=icon]:px-2">
        <div className="flex min-w-0 items-center gap-2">
          <Link
            href="/dashboard"
            onClick={() => setOpenMobile(false)}
            className="flex min-w-0 flex-1 items-center gap-2.5 overflow-hidden"
            aria-label="VMIS Dashboard"
          >
            <Image
              src="/logo-no-bg.png"
              alt=""
              width={40}
              height={40}
              className="size-9 shrink-0 object-contain group-data-[collapsible=icon]:size-7"
            />
            <span className="min-w-0 leading-tight group-data-[collapsible=icon]:hidden">
              <span className="block text-sm font-semibold">VMIS</span>
              <span className="block truncate text-[11px] text-muted-foreground">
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
      <SidebarContent className="gap-0 px-2 py-3">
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
                  onClick={() => setOpenMobile(false)}
                  isActive={navigationItemActive(pathname, item)}
                  aria-current={
                    navigationItemActive(pathname, item) ? "page" : undefined
                  }
                  className={`text-[13px] ${activeStyle}`}
                >
                  <item.icon />
                  <span>{item.label}</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
            ))}
          </SidebarMenu>
        </SidebarGroup>
        <SidebarGroup className="px-0 py-2">
          <SidebarGroupLabel className="px-2 text-[10px] tracking-wider uppercase">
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
      </SidebarContent>
      <SidebarFooter className="border-t border-border p-2">
        <NavUser />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
