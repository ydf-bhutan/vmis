"use client"

import type { ReactNode } from "react"
import { usePathname } from "next/navigation"
import { Bell } from "lucide-react"

import { AppSidebar } from "@/features/dashboard/components/app-sidebar"
import { useRoles } from "@/features/permissions/hooks/use-roles"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb"
import { Button } from "@/components/ui/button"
import { Separator } from "@/components/ui/separator"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"

function DashboardHeader() {
  const pathname = usePathname()
  const rolesQuery = useRoles()
  const isCreate = pathname.endsWith("/new")
  const isEdit = pathname.endsWith("/edit")
  const isRolesRoute = pathname.startsWith("/dashboard/roles-permissions")
  const isUsersRoute = pathname.startsWith("/dashboard/users")
  const isResourceCategoriesRoute = pathname.startsWith("/dashboard/resource-categories")
  const isNewUser = pathname.endsWith("/new")
  const userId = isUsersRoute && !isNewUser && pathname !== "/dashboard/users"
    ? pathname.split("/").at(-1)
    : undefined
  const roleId = isEdit ? pathname.split("/").at(-2) : undefined

  const roleName = rolesQuery.data?.find((role) => role.id === roleId)?.name

  const isNewResourceCategory = pathname.endsWith("/new")
  const pageTitle = isUsersRoute
    ? isNewUser ? "Add New User" : userId ? "User Details" : "User Accounts"
    : isResourceCategoriesRoute
      ? isNewResourceCategory
        ? "Add Resource Category"
        : isEdit
          ? "Edit Resource Category"
          : "Resource Category Management"
      : isCreate
        ? "Add Roles & Permissions"
        : isEdit
          ? roleName || "Edit Role"
          : isRolesRoute
            ? "Roles & Permissions"
            : "Dashboard"

  return (
    <header className="sticky top-0 z-20 flex h-[72px] shrink-0 items-center justify-between border-b border-border bg-card px-4 md:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <SidebarTrigger aria-label="Toggle sidebar" className="-ml-1" />
        <Separator orientation="vertical" className="h-5" />
        <Breadcrumb className="min-w-0">
          <BreadcrumbList className="flex-nowrap gap-2 text-[13px]">
            <BreadcrumbItem className="hidden sm:inline-flex">
              <BreadcrumbLink render={<a href="/dashboard" />}>
                VMIS
              </BreadcrumbLink>
            </BreadcrumbItem>
            {isRolesRoute ? (
              <>
                <BreadcrumbSeparator className="hidden sm:inline-flex" />
                <BreadcrumbItem className="hidden sm:inline-flex">
                  {isCreate || isEdit ? (
                    <BreadcrumbLink
                      render={<a href="/dashboard/roles-permissions" />}
                    >
                      Roles &amp; Permissions
                    </BreadcrumbLink>
                  ) : (
                    <BreadcrumbPage>Roles &amp; Permissions</BreadcrumbPage>
                  )}
                </BreadcrumbItem>
              </>
            ) : null}
            {isUsersRoute ? (
              <>
                <BreadcrumbSeparator className="hidden sm:inline-flex" />
                <BreadcrumbItem className="hidden sm:inline-flex">
                  {isNewUser || userId ? (
                    <BreadcrumbLink render={<a href="/dashboard/users" />}>
                      User Accounts
                    </BreadcrumbLink>
                  ) : (
                    <BreadcrumbPage>User Accounts</BreadcrumbPage>
                  )}
                </BreadcrumbItem>
                {isNewUser || userId ? (
                  <>
                    <BreadcrumbSeparator />
                    <BreadcrumbItem><BreadcrumbPage>{pageTitle}</BreadcrumbPage></BreadcrumbItem>
                  </>
                ) : null}
              </>
            ) : null}
            {isResourceCategoriesRoute ? (
              <>
                <BreadcrumbSeparator className="hidden sm:inline-flex" />
                <BreadcrumbItem className="hidden sm:inline-flex">
                  {isNewResourceCategory || isEdit ? (
                    <BreadcrumbLink render={<a href="/dashboard/resource-categories" />}>
                      Resource Category Management
                    </BreadcrumbLink>
                  ) : (
                    <BreadcrumbPage>Resource Category Management</BreadcrumbPage>
                  )}
                </BreadcrumbItem>
                {isNewResourceCategory || isEdit ? (
                  <>
                    <BreadcrumbSeparator />
                    <BreadcrumbItem><BreadcrumbPage>{pageTitle}</BreadcrumbPage></BreadcrumbItem>
                  </>
                ) : null}
              </>
            ) : null}
            {isRolesRoute && (isCreate || isEdit) ? (
              <>
                <BreadcrumbSeparator />
                <BreadcrumbItem>
                  <BreadcrumbPage>{pageTitle}</BreadcrumbPage>
                </BreadcrumbItem>
              </>
            ) : pathname === "/dashboard" ? (
              <>
                <BreadcrumbSeparator className="hidden sm:inline-flex" />
                <BreadcrumbItem>
                  <BreadcrumbPage>Dashboard</BreadcrumbPage>
                </BreadcrumbItem>
              </>
            ) : null}
          </BreadcrumbList>
        </Breadcrumb>
      </div>
      <div className="flex items-center gap-2">
        <Avatar className="size-7">
          <AvatarFallback className="bg-orange-100 text-[10px] text-orange-800 dark:bg-orange-950 dark:text-orange-100">
            VM
          </AvatarFallback>
        </Avatar>
        <Button variant="ghost" size="icon-sm" aria-label="Notifications">
          <Bell className="size-4" />
        </Button>
      </div>
    </header>
  )
}

export function DashboardShell({ children }: { children: ReactNode }) {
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
