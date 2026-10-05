"use client"

import type { ReactNode } from "react"
import { usePathname } from "next/navigation"
import { Bell } from "lucide-react"

import { AppSidebar } from "@/features/dashboard/components/app-sidebar"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Separator } from "@/components/ui/separator"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"

const pages = [
  {
    route: "/dashboard/audit-logs",
    title: "Audit Logs",
    detail: "Audit Event Details",
  },
  { route: "/dashboard/sdgs", title: "SDGs", add: "Add SDG", edit: "Edit SDG" },
  {
    route: "/dashboard/gnh-pillars",
    title: "GNH Pillars",
    add: "Add GNH Pillar",
    edit: "Edit GNH Pillar",
  },
  {
    route: "/dashboard/focus-areas",
    title: "Focus Areas",
    add: "Add Focus Area",
    edit: "Edit Focus Area",
  },
  {
    route: "/dashboard/organization-types",
    title: "Organization Type Management",
    add: "Add Organization Type",
    edit: "Edit Organization Type",
  },
  {
    route: "/dashboard/roles-permissions",
    title: "Roles & Permissions",
    add: "Add Roles & Permissions",
    edit: "Edit Role",
  },
  {
    route: "/dashboard/users",
    title: "User Accounts",
    add: "Add New User",
    edit: "Edit User",
    detail: "User Details",
  },
]

function DashboardHeader() {
  const pathname = usePathname().replace(/\/+$/, "")
  const page = pages.find(
    (item) => pathname === item.route || pathname.startsWith(`${item.route}/`)
  )
  const title = page
    ? pathname.endsWith("/new")
      ? (page.add ?? page.title)
      : pathname.endsWith("/edit")
        ? (page.edit ?? page.title)
        : pathname !== page.route
          ? (page.detail ?? page.title)
          : page.title
    : "Dashboard"

  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between border-b border-border bg-background/95 px-4 backdrop-blur supports-backdrop-filter:bg-background/80 md:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <SidebarTrigger
          aria-label="Toggle sidebar"
          className="-ml-1"
        />

        <Separator orientation="vertical" className="h-5" />
        <nav aria-label="Current page" className="min-w-0">
          <span
            aria-current="page"
            className="block truncate text-[13px] font-medium text-foreground"
          >
            {title}
          </span>
        </nav>
      </div>

      <div className="flex shrink-0 items-center gap-2">
        <Avatar className="size-7">
          <AvatarFallback className="bg-accent text-[10px] text-accent-foreground">
            VM
          </AvatarFallback>
        </Avatar>

        <Button
          variant="ghost"
          size="icon-sm"
          aria-label="Notifications"
        >
          <Bell className="size-4" />
        </Button>
      </div>
    </header>
  )
}

export function DashboardShell({
  children,
}: {
  children: ReactNode
}) {
  return (
    <SidebarProvider defaultOpen>
      <AppSidebar />

      <SidebarInset className="min-w-0 bg-background">
        <DashboardHeader />
        <div className="min-w-0 flex-1">{children}</div>
      </SidebarInset>
    </SidebarProvider>
  )
}
