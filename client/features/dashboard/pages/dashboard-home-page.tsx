"use client"

import Link from "next/link"
import { ArrowRight, LayoutDashboard, Link2, Plus } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { cn } from "@/lib/utils"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { ParticipationStatus } from "@/features/registration/components/participation-status"
import { useRegistrationDirectory } from "@/features/registration/hooks/use-registration-directory"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  DashboardPanel,
  ManagedEvents,
  RecentParticipation,
  ReviewQueues,
  ServiceHours,
  UpcomingParticipation,
  VolunteerOpportunities,
} from "../components/dashboard-overview"
import { useNavigation } from "../hooks/use-navigation"

const shortcutRoutes = [
  "/dashboard/users",
  "/dashboard/roles-permissions",
  "/dashboard/volunteers",
  "/dashboard/coordinators",
  "/dashboard/organizations",
  "/dashboard/event-calendar",
  "/dashboard/catalogs",
  "/dashboard/announcements",
  "/dashboard/organization-memberships",
]

export function DashboardHomePage() {
  const access = usePermissions()
  const { data: user } = useCurrentUser()
  const navigation = useNavigation()
  const directory = useRegistrationDirectory()
  const membershipReview =
    directory.data?.policies.membership_requires_verification === true
  const visibleLinks = navigation.searchGroups.flatMap((group) => group.items)
  const shortcuts = shortcutRoutes.flatMap((href) => {
    if (
      href === "/dashboard/announcements" &&
      !access.can("announcements.read")
    )
      return []
    if (membershipReview && href === "/dashboard/organization-memberships")
      return []
    const item = visibleLinks.find((item) => item.href === href)
    return item ? [item] : []
  })

  const managesEvents = access.can("events.read")
  const showSchedule = access.can("activities.read")
  const showProfile = access.can("profile.read")
  const showHours = access.can("hours.read")
  const hasOverview =
    managesEvents ||
    showSchedule ||
    showProfile ||
    showHours ||
    shortcuts.length > 0 ||
    access.can(
      [
        "coordinators.applications.read_all",
        "organizations.requests.read_all",
        "organizations.requests.read_scoped",
        "volunteers.consents.read_all",
        "volunteers.consents.read_scoped",
      ],
      "any"
    ) ||
    (membershipReview && access.can("organizations.memberships.read_scoped"))

  return (
    <main className="mx-auto w-full max-w-[1500px] space-y-6 p-5 sm:p-7 lg:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-5">
        <div>
          <PageTitle icon={LayoutDashboard}>Dashboard</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {user?.first_name?.trim()
              ? `Welcome, ${user.first_name.trim()}.`
              : "Your VMIS workspace"}
          </p>
        </div>
        {!access.isLoading &&
          !access.isError &&
          access.can("events.create") && (
            <Button
              nativeButton={false}
              role="link"
              render={<Link href="/dashboard/events/new" />}
            >
              <Plus aria-hidden="true" /> Create event
            </Button>
          )}
      </div>

      {access.isLoading ? (
        <div role="status" aria-label="Loading dashboard">
          <Skeleton className="h-40 w-full" />
        </div>
      ) : access.isError ? (
        <Alert>
          <AlertTitle>Could not load your workspace access</AlertTitle>
          <AlertDescription>
            <Button variant="outline" onClick={() => void access.refetch()}>
              Try again
            </Button>
          </AlertDescription>
        </Alert>
      ) : (
        <>
          {managesEvents && <ManagedEvents />}
          <ReviewQueues membershipReview={membershipReview} />
          {(showSchedule || showProfile || showHours) && (
            <div
              className={cn(
                "grid items-start gap-5",
                showProfile &&
                  (showSchedule || showHours) &&
                  "lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]"
              )}
            >
              <div className="grid gap-5 empty:hidden">
                {showSchedule && <VolunteerOpportunities />}
                {showSchedule && <UpcomingParticipation />}
                {showHours && <ServiceHours />}
                {showSchedule && <RecentParticipation />}
              </div>
              {showProfile && <ParticipationStatus />}
            </div>
          )}
          {shortcuts.length > 0 && (
            <DashboardPanel title="Quick links" icon={Link2}>
              <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
                {shortcuts.map((item) => (
                  <li key={item.href} className="min-w-0">
                    <Button
                      variant="outline"
                      nativeButton={false}
                      role="link"
                      className="h-auto min-h-9 w-full justify-start text-left whitespace-normal"
                      render={<Link href={item.href} />}
                    >
                      <item.icon aria-hidden="true" />
                      <span className="flex-1">{item.label}</span>
                      <ArrowRight
                        className="text-muted-foreground"
                        aria-hidden="true"
                      />
                    </Button>
                  </li>
                ))}
              </ul>
            </DashboardPanel>
          )}
          {!hasOverview && (
            <p className="text-sm text-muted-foreground">
              There are no dashboard items available for your account.
            </p>
          )}
        </>
      )}
    </main>
  )
}
