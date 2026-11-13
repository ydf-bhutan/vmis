"use client"

import type { ReactNode } from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { NotificationBell } from "@/features/notifications/components/notification-bell"
import { AssistantLauncher } from "@/features/assistant/components/assistant-launcher"
import { AssistantSessionProvider } from "@/features/assistant/components/assistant-session"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"

import { AppSidebar } from "@/features/dashboard/components/app-sidebar"
import { NavigationSearch, NavigationSearchProvider } from "./navigation-search"
import { CatalogNavigation } from "./catalog-navigation"
import { DashboardRouteGate } from "@/features/permissions/components/dashboard-route-gate"
import { useRoles } from "@/features/permissions/hooks/use-roles"
import { UserAccountMenu } from "@/features/users/components/user-account-menu"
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
    route: "/dashboard/public-coordinators",
    title: "Public Coordinator Directory",
    details: "Public profile",
  },
  {
    route: "/dashboard/my-public-coordinator-profile",
    title: "My public coordinator profile",
  },
  {
    route: "/dashboard/portfolio-review-settings",
    title: "Skills & Achievement Verification",
  },
  {
    route: "/dashboard/my-skills-achievements",
    title: "My Skills & Achievements",
    add: "Add submission",
    edit: "Update submission",
    details: "Submission details",
  },
  {
    route: "/dashboard/skills-achievements-review",
    title: "Skills & Achievements Review",
    details: "Review submission",
  },
  {
    route: "/dashboard/achievement-categories",
    title: "Achievement Categories",
    add: "Add category",
    edit: "Edit category",
  },
  {
    route: "/dashboard/onboarding-settings",
    title: "Membership & Consent Settings",
  },
  {
    route: "/dashboard/my-organizations",
    title: "My Organizations / Institutions",
    details: "Organization / Institution request",
  },
  {
    route: "/dashboard/profile",
    title: "My profile",
    edit: "Personal details",
  },
  { route: "/dashboard/participation-setup", title: "My profile" },
  {
    route: "/dashboard/my-coordinator-applications",
    title: "My Coordinator Applications",
  },
  { route: "/dashboard/catalogs", title: "Categories & Frameworks" },
  {
    route: "/dashboard/testimonials/mine",
    title: "My Testimonials",
    details: "Testimonial Details",
  },
  {
    route: "/dashboard/resources",
    title: "Resource Library",
    add: "Add Resource",
    edit: "Edit Resource",
  },
  {
    route: "/dashboard/announcements",
    title: "Announcements",
    add: "Create Announcement",
    edit: "Edit Announcement",
    details: "View Announcement",
  },
  {
    route: "/dashboard/testimonials",
    title: "Testimonials",
    details: "Testimonial Details",
  },
  { route: "/dashboard/assistant", title: "Vimo Assistant" },
  {
    route: "/dashboard/events",
    title: "Manage Events",
    add: "Add Event",
    edit: "Edit Event",
    details: "Event Details",
  },
  { route: "/dashboard/notifications", title: "Notifications" },
  {
    route: "/dashboard/badge-rules",
    title: "Badge and Milestone Rule Management",
    add: "Add Badge and Milestone Rule",
    edit: "Edit Badge and Milestone Rule",
  },
  {
    route: "/dashboard/occupations",
    title: "Occupation Management",
    add: "Add Occupation",
    edit: "Edit Occupation",
  },
  {
    route: "/dashboard/event-types",
    title: "Event Type Management",
    add: "Add Event Type",
    edit: "Edit Event Type",
  },
  {
    route: "/dashboard/skills",
    title: "Skills Management",
    add: "Add Skill",
    edit: "Edit Skill",
  },
  {
    route: "/dashboard/settings",
    title: "Account Settings",
    edit: "Change username",
    details: "Security",
  },
  { route: "/dashboard/qualifications", title: "Qualifications" },
  {
    route: "/dashboard/organizations",
    title: "Organization / Institution Management",
    add: "Add Organization / Institution",
    edit: "Edit Organization / Institution",
    details: "Organization / Institution Details",
  },
  {
    route: "/dashboard/organization-requests",
    title: "Organization / Institution Registration Requests",
    details: "Organization / Institution Request",
  },
  {
    route: "/dashboard/coordinator-applications",
    title: "Coordinator Applications",
    details: "Coordinator Application",
  },
  {
    route: "/dashboard/coordinators",
    title: "Coordinators",
    add: "Add Coordinator",
    details: "Coordinator Details",
  },
  {
    route: "/dashboard/volunteer-consents",
    title: "Consent Verification",
    details: "Consent Review",
  },
  {
    route: "/dashboard/organization-memberships",
    title: "Membership Requests",
  },
  {
    route: "/dashboard/volunteers",
    title: "Volunteers",
    details: "Volunteer Profile",
  },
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
    title: "Organization / Institution Type",
    add: "Add Organization / Institution Type",
    edit: "Edit Organization / Institution Type",
    details: "Organization / Institution Type Details",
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
  const { data: user } = useCurrentUser()
  const pathname = usePathname().replace(/\/+$/, "") || "/"

  const page = dashboardPages.find(
    (item) => pathname === item.route || pathname.startsWith(`${item.route}/`)
  )

  const isCreate = Boolean(page) && pathname.endsWith("/new")
  const isEdit = Boolean(page) && pathname.endsWith("/edit")
  const isNested = Boolean(page) && pathname !== page?.route
  const rolesQuery = useRoles(
    page?.route === "/dashboard/roles-permissions" &&
      isEdit &&
      Boolean(user?.permissions.includes("roles.read"))
  )
  const isAnnouncementView =
    page?.route === "/dashboard/announcements" &&
    isNested &&
    !isCreate &&
    !isEdit

  const roleId =
    page?.route === "/dashboard/roles-permissions" && isEdit
      ? pathname.split("/").at(-2)
      : undefined

  const roleName = rolesQuery.data?.find((role) => role.id === roleId)?.name

  const sectionTitle =
    page?.title ??
    (pathname === "/dashboard"
      ? "Dashboard"
      : formatRouteName(pathname.split("/")[2] ?? "dashboard"))

  const applicationKind =
    page?.route === "/dashboard/my-coordinator-applications"
      ? pathname.split("/").at(-1)
      : undefined
  const profileEditorTitle = pathname.startsWith("/dashboard/profile/")
    ? (
        {
          edit: "Personal details",
          complete: "Complete your profile",
          organization: "Join Organization / Institution",
          programme: "Experience & involvement",
          identity: "Edit name",
          photo: "Profile photo",
          participation: "Guardian consent",
        } as Record<string, string>
      )[pathname.split("/").at(-1) ?? ""]
    : undefined
  const nestedTitle =
    (pathname.startsWith("/dashboard/my-organizations/memberships/")
      ? "Membership details"
      : undefined) ??
    profileEditorTitle ??
    (applicationKind === "cluster" || applicationKind === "dzongkhag"
      ? `${applicationKind === "cluster" ? "Cluster" : "Dzongkhag"} Coordinator Application`
      : isCreate
        ? (page?.add ?? `Add ${sectionTitle}`)
        : isEdit
          ? roleName
            ? `Edit ${roleName}`
            : (page?.edit ?? `Edit ${sectionTitle}`)
          : pathname === "/dashboard/settings/avatar"
            ? "Profile photo"
            : pathname === "/dashboard/settings/volunteer"
              ? "Volunteer preferences"
              : (page?.details ?? `${sectionTitle} Details`))

  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between gap-2 border-b border-sidebar-border bg-sidebar px-3 text-sidebar-foreground sm:px-4 md:px-6">
      <div className="flex min-w-0 flex-1 items-center gap-2 sm:gap-3">
        <SidebarTrigger
          aria-label="Toggle sidebar"
          className="-ml-1 shrink-0"
        />

        <Separator orientation="vertical" className="h-5 shrink-0" />

        <CatalogNavigation>
          <Breadcrumb className="min-w-0 flex-1">
            <BreadcrumbList className="flex-nowrap gap-2 sm:gap-3">
              {isAnnouncementView ? (
                <>
                  <BreadcrumbItem className="min-w-0">
                    <BreadcrumbLink
                      render={<Link href="/dashboard" />}
                      className="truncate"
                    >
                      VMIS
                    </BreadcrumbLink>
                  </BreadcrumbItem>
                  <BreadcrumbSeparator />
                </>
              ) : null}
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

              {isNested &&
              pathname !== "/dashboard/my-organizations/organization" ? (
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
        </CatalogNavigation>
      </div>

      <div className="flex shrink-0 items-center gap-1 sm:gap-2">
        <NavigationSearch compact />
        <AssistantLauncher />
        {user && <UserAccountMenu user={user} />}

        <NotificationBell />
      </div>
    </header>
  )
}

export function DashboardShell({ children }: { children: ReactNode }) {
  const { data: user } = useCurrentUser()
  return (
    <AssistantSessionProvider key={user?.id ?? "signed-out"}>
      <SidebarProvider defaultOpen>
        <NavigationSearchProvider>
          <AppSidebar />

          <SidebarInset className="min-w-0 bg-background">
            <DashboardHeader />
            <div className="min-w-0 flex-1">
              <DashboardRouteGate>{children}</DashboardRouteGate>
            </div>
          </SidebarInset>
        </NavigationSearchProvider>
      </SidebarProvider>
    </AssistantSessionProvider>
  )
}
