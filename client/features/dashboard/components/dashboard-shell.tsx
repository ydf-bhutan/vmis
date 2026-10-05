"use client"

import type { ReactNode } from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Bell } from "lucide-react"

import { AppSidebar } from "@/features/dashboard/components/app-sidebar"
import { useRoles } from "@/features/permissions/hooks/use-roles"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb"
import { Separator } from "@/components/ui/separator"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"

type DashboardPage = {
  route: string
  title: string
  add?: string
  edit?: string
  details?: string
}

const dashboardPages: DashboardPage[] = [
  {
    route: "/dashboard/roles-permissions",
    title: "Roles & Permissions",
    add: "Add Roles & Permissions",
    edit: "Edit Role",
    details: "Role Details",
  },
  {
    route: "/dashboard/users",
    title: "User Accounts",
    add: "Add New User",
    edit: "Edit User",
    details: "User Details",
  },
  {
    route: "/dashboard/audit-logs",
    title: "Audit Logs",
    details: "Audit Event Details",
  },
  {
    route: "/dashboard/sdgs",
    title: "SDGs",
    add: "Add SDG",
    edit: "Edit SDG",
    details: "SDG Details",
  },
  {
    route: "/dashboard/gnh-pillars",
    title: "GNH Pillars",
    add: "Add GNH Pillar",
    edit: "Edit GNH Pillar",
    details: "GNH Pillar Details",
  },
  {
    route: "/dashboard/focus-areas",
    title: "Focus Areas",
    add: "Add Focus Area",
    edit: "Edit Focus Area",
    details: "Focus Area Details",
  },
  {
    route: "/dashboard/organization-types",
    title: "Organization Type Management",
    add: "Add Organization Type",
    edit: "Edit Organization Type",
    details: "Organization Type Details",
  },
  {
    route: "/dashboard/resource-categories",
    title: "Resource Category Management",
    add: "Add Resource Category",
    edit: "Edit Resource Category",
    details: "Resource Category Details",
  },
]

function formatRouteName(segment: string) {
  return segment
    .split("-")
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ")
}

function DashboardHeader() {
  const pathname = usePathname().replace(/\/+$/, "") || "/"
  const rolesQuery = useRoles()

  const page = dashboardPages.find(
    (item) =>
      pathname === item.route ||
      pathname.startsWith(`${item.route}/`)
  )

  const isCreate = Boolean(page) && pathname.endsWith("/new")
  const isEdit = Boolean(page) && pathname.endsWith("/edit")
  const isNested = Boolean(page) && pathname !== page?.route

  const roleId =
    page?.route === "/dashboard/roles-permissions" && isEdit
      ? pathname.split("/").at(-2)
      : undefined

  const roleName = rolesQuery.data?.find(
    (role) => role.id === roleId
  )?.name

  const sectionTitle =
    page?.title ??
    (pathname === "/dashboard"
      ? "Dashboard"
      : formatRouteName(pathname.split("/")[2] ?? "dashboard"))

  const nestedTitle = isCreate
    ? page?.add ?? `Add ${sectionTitle}`
    : isEdit
      ? roleName
        ? `Edit ${roleName}`
        : page?.edit ?? `Edit ${sectionTitle}`
      : page?.details ?? `${sectionTitle} Details`

  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between border-b border-border bg-background/95 px-4 backdrop-blur supports-backdrop-filter:bg-background/80 md:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <SidebarTrigger
          aria-label="Toggle sidebar"
          className="-ml-1"
        />

        <Separator orientation="vertical" className="h-5" />

        <Breadcrumb className="min-w-0">
          <BreadcrumbList className="flex-nowrap gap-2 text-[13px]">
            <BreadcrumbItem className="min-w-0">
              {isNested && page ? (
                <BreadcrumbLink
                  render={<Link href={page.route} />}
                  className="truncate"
                >
                  {sectionTitle}
                </BreadcrumbLink>
              ) : (
                <BreadcrumbPage className="truncate">
                  {sectionTitle}
                </BreadcrumbPage>
              )}
            </BreadcrumbItem>

            {isNested ? (
              <>
                <BreadcrumbSeparator />
                <BreadcrumbItem className="min-w-0">
                  <BreadcrumbPage className="truncate">
                    {nestedTitle}
                  </BreadcrumbPage>
                </BreadcrumbItem>
              </>
            ) : null}
          </BreadcrumbList>
        </Breadcrumb>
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
