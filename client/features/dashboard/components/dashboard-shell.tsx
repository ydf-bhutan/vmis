"use client"

import { useState, type ReactNode } from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { AuthGate } from "@/features/auth/components/auth-gate"
import { isTransientApiError } from "@/lib/api/http"
import { Skeleton } from "@/components/ui/skeleton"
import { NotificationBell } from "@/features/notifications/components/notification-bell"
import {
  AssistantDockLayout,
  AssistantLauncher,
} from "@/features/assistant/components/assistant-launcher"
import { AssistantSessionProvider } from "@/features/assistant/components/assistant-session"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { DashboardFeedbackPrompt } from "@/features/feedback/components/dashboard-feedback-prompt"
import { AnnouncementBanner } from "@/features/announcements/components/announcement-banner"
import {
  publicCoordinatorDirectoryRoute,
  publicCoordinatorProfileBase,
} from "@/features/public-coordinators/lib/routes"
import {
  shortlistDetailBase,
  shortlistListRoute,
  shortlistWorkspace,
} from "@/features/volunteer-shortlisting/lib/routes"

import { AppSidebar } from "@/features/dashboard/components/app-sidebar"
import { vimoPermissions } from "@/features/dashboard/lib/navigation"
import { DashboardSessionPending } from "./dashboard-session-pending"
import { NavigationSearch, NavigationSearchProvider } from "./navigation-search"
import { CatalogNavigation } from "./catalog-navigation"
import { DashboardRouteGate } from "@/features/permissions/components/dashboard-route-gate"
import type { ServiceHoursOverview } from "@/features/service-hours/api"
import { BadgeCelebrationDialog } from "@/features/service-hours/components/badge-celebration-dialog"
import { ServiceProgressLink } from "@/features/service-hours/components/service-progress-link"
import { BannerPattern } from "@/components/banner-pattern"
import { SeasonalEffects } from "@/features/seasonal-effects/seasonal-effects"
import { useRoles } from "@/features/permissions/hooks/use-roles"
import {
  useAcknowledgeBadgeCelebration,
  useMyServiceHours,
  useShowsServiceProgress,
} from "@/features/service-hours/hooks"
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
  href?: string
  add?: string
  edit?: string
  details?: string
  reports?: string
}

const dashboardPages: DashboardPage[] = [
  {
    route: shortlistWorkspace("coordinator").detailBase,
    href: shortlistWorkspace("coordinator").listRoute,
    title: "Coordinator shortlists",
    add: "Create shortlist",
    details: "Shortlist",
    edit: "Edit shortlist",
  },
  {
    route: shortlistDetailBase,
    href: shortlistListRoute,
    title: "Shortlists",
    add: "Create shortlist",
    details: "Shortlist",
    edit: "Edit shortlist",
  },
  { route: "/dashboard/assistant-settings", title: "Vimo Settings" },
  { route: "/dashboard/audit-log-settings", title: "Audit Log Settings" },
  { route: "/dashboard/email-settings", title: "Email Settings" },
  { route: "/dashboard/feedback", title: "Feedback" },
  {
    route: publicCoordinatorProfileBase,
    href: publicCoordinatorDirectoryRoute,
    title: "Public directory",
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
    title: "Onboarding Settings",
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
    details: "Testimonial details",
  },
  {
    route: "/dashboard/resources",
    title: "Resource Library",
    add: "Add Resource",
    edit: "Edit Resource",
  },
  {
    route: "/dashboard/knowledge-base",
    title: "Knowledge Base",
    add: "Add document",
    edit: "Edit document",
    details: "Document",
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
    add: "Add testimonial",
    details: "Testimonial details",
  },
  { route: "/dashboard/assistant", title: "Vimo Assistant" },
  {
    route: "/dashboard/events",
    title: "Manage Events",
    add: "Add Event",
    edit: "Edit Event",
    details: "Event Details",
    reports: "Event Report",
  },
  {
    route: "/dashboard/volunteer-events",
    title: "Discover Events",
    details: "Event Details",
  },
  { route: "/dashboard/volunteer-progress", title: "Service Progress" },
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
    route: "/dashboard/volunteer-applications",
    title: "Volunteer Applications",
    details: "Volunteer Application",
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
    add: "Invite User",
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

function DashboardHeader({
  ready,
  canUseVimo,
  showsServiceProgress,
  serviceHours,
}: {
  ready: boolean
  canUseVimo: boolean
  showsServiceProgress: boolean
  serviceHours?: ServiceHoursOverview
}) {
  const { data: user } = useCurrentUser()
  const pathname = usePathname().replace(/\/+$/, "") || "/"

  const page = dashboardPages.find(
    (item) => pathname === item.route || pathname.startsWith(`${item.route}/`)
  )

  const isCreate = Boolean(page) && pathname.endsWith("/new")
  const isEdit = Boolean(page) && pathname.endsWith("/edit")
  const isNested = Boolean(page) && pathname !== page?.route
  const rolesQuery = useRoles(
    ready &&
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
  const eventSubpage =
    /^\/dashboard\/events\/([^/]+)\/(edit|participants)(\/[^/]+)?$/.exec(
      pathname
    )
  const eventParentCrumbs = eventSubpage
    ? [
        {
          href: `/dashboard/events/${eventSubpage[1]}`,
          label: "Event Details",
        },
        ...(eventSubpage[3]
          ? [
              {
                href: `/dashboard/events/${eventSubpage[1]}/participants`,
                label: "Participants",
              },
            ]
          : []),
      ]
    : []
  const nestedTitle =
    (/^\/dashboard\/volunteer-events\/[^/]+\/feedback$/.test(pathname)
      ? "Event feedback"
      : undefined) ??
    (pathname.startsWith("/dashboard/my-organizations/memberships/")
      ? "Membership details"
      : undefined) ??
    (pathname === "/dashboard/knowledge-base/try"
      ? "Try a question"
      : undefined) ??
    (/^\/dashboard\/knowledge-base\/[^/]+\/text$/.test(pathname)
      ? "Edit text"
      : undefined) ??
    (pathname.startsWith("/dashboard/knowledge-base/guides")
      ? "Platform guides"
      : undefined) ??
    profileEditorTitle ??
    (eventSubpage?.[2] === "participants"
      ? eventSubpage[3]
        ? "Participant Details"
        : "Participants"
      : undefined) ??
    (applicationKind === "cluster" || applicationKind === "dzongkhag"
      ? `${applicationKind === "cluster" ? "Cluster" : "Dzongkhag"} Coordinator Application`
      : page?.route === "/dashboard/events" &&
          pathname === "/dashboard/events/reports"
        ? (page.reports ?? `${sectionTitle} Reports`)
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
                : pathname === "/dashboard/settings/appearance"
                  ? "Appearance"
                  : (page?.details ?? `${sectionTitle} Details`))

  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between gap-2 border-b border-sidebar-border bg-sidebar px-3 text-sidebar-foreground sm:px-4 md:px-6">
      <BannerPattern variant="bar" />
      <div className="relative flex min-w-0 flex-1 items-center gap-2 sm:gap-3">
        <SidebarTrigger
          aria-label="Toggle sidebar"
          className="-ml-1 shrink-0"
        />

        <Separator
          orientation="vertical"
          className="my-auto hidden h-4 shrink-0 sm:block"
        />

        <CatalogNavigation
          nestedContext={isNested ? nestedTitle : undefined}
          parentCrumbs={eventParentCrumbs}
        >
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
                    render={<Link href={page.href ?? page.route} />}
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
                  <BreadcrumbSeparator className="max-sm:hidden" />
                  <BreadcrumbItem className="min-w-0 max-sm:hidden">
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

      <div className="relative flex shrink-0 items-center gap-0.5 sm:gap-1.5">
        {ready ? (
          <>
            <NavigationSearch compact />
            {showsServiceProgress && (
              <ServiceProgressLink
                data={serviceHours}
                current={pathname === "/dashboard/volunteer-progress"}
              />
            )}
            {canUseVimo && <AssistantLauncher />}
            <NotificationBell />
          </>
        ) : (
          <>
            <Skeleton className="size-8 rounded-lg pointer-coarse:size-9" />
            {showsServiceProgress && (
              <Skeleton className="size-8 rounded-lg lg:w-20 max-lg:pointer-coarse:size-9" />
            )}
            {pathname !== "/dashboard/assistant" && (
              <Skeleton className="size-8 rounded-lg sm:w-24 max-sm:pointer-coarse:size-9" />
            )}
            <Skeleton className="size-8 rounded-lg pointer-coarse:size-9" />
          </>
        )}
      </div>
    </header>
  )
}

export function DashboardShell({ children }: { children: ReactNode }) {
  const pathname = usePathname().replace(/\/+$/, "") || "/dashboard"
  const page = dashboardPages.find(
    (item) => pathname === item.route || pathname.startsWith(`${item.route}/`)
  )
  const sectionTitle =
    page?.title ?? formatRouteName(pathname.split("/")[2] ?? "dashboard")
  const pendingTitle = pathname.endsWith("/new")
    ? (page?.add ?? `Add ${sectionTitle}`)
    : pathname.endsWith("/edit")
      ? (page?.edit ?? `Edit ${sectionTitle}`)
      : sectionTitle
  const currentUser = useCurrentUser()
  const user =
    !currentUser.error || isTransientApiError(currentUser.error)
      ? currentUser.data
      : undefined
  const [workspaceSession, setWorkspaceSession] = useState({
    ownerId: user?.id,
    revision: 0,
  })
  if (workspaceSession.ownerId !== user?.id) {
    // The initial pending shell has no private state to reset. Discard the
    // previous assistant and page state when an admitted account changes.
    setWorkspaceSession({
      ownerId: user?.id,
      revision: workspaceSession.revision + (workspaceSession.ownerId ? 1 : 0),
    })
  }
  const canReadServiceHours = Boolean(user?.permissions.includes("hours.read"))
  const serviceHoursQuery = useMyServiceHours(canReadServiceHours)
  const showsServiceProgress = useShowsServiceProgress()
  const acknowledgeBadge = useAcknowledgeBadgeCelebration()
  const [dismissedCelebration, setDismissedCelebration] = useState<{
    userId: string
    awardId: string
  } | null>(null)
  const celebration = canReadServiceHours
    ? serviceHoursQuery.data?.badges.find(
        (badge) =>
          badge.celebration_pending &&
          !(
            dismissedCelebration?.userId === user?.id &&
            dismissedCelebration?.awardId === badge.id
          )
      )
    : undefined
  const dismissCelebration = () => {
    if (!celebration || !user || acknowledgeBadge.isPending) return
    setDismissedCelebration({ userId: user.id, awardId: celebration.id })
    acknowledgeBadge.mutate(celebration.id)
  }

  return (
    <SidebarProvider defaultOpen>
      <NavigationSearchProvider>
        <AppSidebar ready={Boolean(user)} />
        <SidebarInset className="min-w-0 bg-background">
          <SeasonalEffects />
          <AssistantSessionProvider
            key={workspaceSession.revision}
            ownerId={user?.id}
          >
            <BadgeCelebrationDialog
              badge={celebration}
              saving={acknowledgeBadge.isPending}
              onDismiss={dismissCelebration}
            />
            <DashboardHeader
              ready={Boolean(user)}
              canUseVimo={vimoPermissions.some((code) =>
                user?.permissions.includes(code)
              )}
              showsServiceProgress={showsServiceProgress}
              serviceHours={serviceHoursQuery.data}
            />
            <AuthGate
              pendingFallback={
                <DashboardSessionPending
                  pathname={pathname}
                  title={pendingTitle}
                />
              }
            >
              <AssistantDockLayout>
                <AnnouncementBanner />
                <DashboardRouteGate>{children}</DashboardRouteGate>
              </AssistantDockLayout>
            </AuthGate>
            {user?.permissions.includes("feedback.submit") && (
              <DashboardFeedbackPrompt
                key={user.id}
                accountId={user.id}
                celebrationOpen={Boolean(celebration)}
              />
            )}
          </AssistantSessionProvider>
        </SidebarInset>
      </NavigationSearchProvider>
    </SidebarProvider>
  )
}
