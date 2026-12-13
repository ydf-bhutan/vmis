"use client"

import Link from "next/link"
import { ArrowRight, LayoutDashboard, Link2, Plus } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { ParticipationStatus } from "@/features/registration/components/participation-status"
import { useMyOnboarding } from "@/features/registration/hooks/use-my-onboarding"
import { useRegistrationOptions } from "@/features/registration/hooks/use-registration-options"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { DashboardAssignment } from "../components/dashboard-assignment"
import {
  CoordinatorNextStep,
  VolunteerSetup,
} from "../components/dashboard-next-step"
import {
  DashboardLink,
  DashboardPanel,
  ManagedEvents,
  RecentParticipation,
  ReviewQueues,
  ServiceHours,
  UpcomingManagedEvents,
  UpcomingParticipation,
  VolunteerOpportunities,
} from "../components/dashboard-overview"
import { useNavigation } from "../hooks/use-navigation"
import { reportingRole } from "../lib/navigation"

const administrationLinks = [
  "/dashboard/reports",
  "/dashboard/volunteers",
  "/dashboard/coordinators",
  "/dashboard/organizations",
  "/dashboard/users",
  "/dashboard/roles-permissions",
  "/dashboard/catalogs",
  "/dashboard/announcements",
  "/dashboard/event-calendar",
  "/dashboard/organization-memberships",
]

export function DashboardHomePage() {
  const access = usePermissions()
  const { data: user } = useCurrentUser()

  return (
    <main className="mx-auto w-full max-w-[1500px] space-y-6 p-5 sm:p-7 lg:p-8">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b pb-5">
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
      </header>

      {access.isLoading ? (
        <div
          role="status"
          aria-label="Loading dashboard"
          className="text-sm text-muted-foreground"
        >
          Checking workspace access…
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
        <DashboardContent />
      )}
    </main>
  )
}

function DashboardContent() {
  const access = usePermissions()
  const { data: user } = useCurrentUser()
  const navigation = useNavigation()
  const options = useRegistrationOptions()
  const profile = access.can("profile.read")
  const onboarding = useMyOnboarding(profile)
  const volunteer = onboarding.data?.volunteer
  const enrolled = volunteer?.volunteer_role === true
  const volunteerApplication = volunteer?.application_status
  const applications = onboarding.data?.coordinator_applications ?? []
  const role = reportingRole(new Set(user?.role_codes ?? []))
  const district = role === "DZONGKHAG_COORDINATOR"
  const coordinator = district || role === "CLUSTER_COORDINATOR"
  const managesEvents = access.can("events.read")
  const showSchedule = access.can("activities.read")
  const membershipReview =
    options.data?.membership_requires_verification === true
  const showSetup =
    profile &&
    access.can("profile.update") &&
    !role &&
    volunteer &&
    !enrolled &&
    volunteerApplication !== "PENDING" &&
    volunteerApplication !== "REJECTED"
  const showParticipationStatus =
    profile && (enrolled || volunteerApplication || onboarding.isError)
  const onboardingPending = profile && onboarding.isPending
  const scopedLinks = [
    "/dashboard/volunteers",
    "/dashboard/organizations",
    ...(district ? ["/dashboard/coordinators"] : []),
    "/dashboard/reports",
    "/dashboard/reports/documents",
    "/dashboard/event-calendar",
  ]
  const visibleLinks = navigation.searchGroups.flatMap((group) => group.items)
  const shortcuts = (coordinator ? scopedLinks : administrationLinks).flatMap(
    (href) => {
      if (
        href === "/dashboard/announcements" &&
        !access.can("announcements.read")
      )
        return []
      if (membershipReview && href === "/dashboard/organization-memberships")
        return []
      const item = visibleLinks.find((link) => link.href === href)
      return item ? [item] : []
    }
  )

  const operations = (
    <>
      <ReviewQueues
        membershipReview={membershipReview}
        membershipPolicyPending={options.isPending}
      />
      {managesEvents && <ManagedEvents />}
      {coordinator && managesEvents && <UpcomingManagedEvents />}
    </>
  )
  return (
    <div className="space-y-6">
      {coordinator && profile && user?.id ? (
        <DashboardAssignment accountId={user.id} district={district}>
          {operations}
        </DashboardAssignment>
      ) : (
        operations
      )}

      {profile && onboarding.data && (!role || applications.length > 0) && (
        <CoordinatorNextStep applications={applications} />
      )}

      {showSetup && user?.id && (
        <VolunteerSetup
          accountId={user.id}
          offerApplication={applications.length === 0}
        />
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

      {enrolled ? (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <div className="grid gap-5 empty:hidden">
            {showSchedule && <UpcomingParticipation />}
            {access.can("hours.read") && <ServiceHours />}
            {showSchedule && <VolunteerOpportunities />}
            {showSchedule && <RecentParticipation />}
          </div>
          {showParticipationStatus && <ParticipationStatus />}
        </div>
      ) : (
        <>
          {showParticipationStatus && <ParticipationStatus />}
          {showSchedule && !role && !onboardingPending && (
            <VolunteerOpportunities />
          )}
          {profile &&
            !onboardingPending &&
            !showSetup &&
            !showParticipationStatus && (
              <DashboardLink href="/dashboard/profile">
                View my profile
              </DashboardLink>
            )}
        </>
      )}

      {profile &&
        !role &&
        applications.some(({ status }) => status === "APPROVED") && (
          <DashboardLink href="/dashboard/my-organizations">
            View my Organizations / Institutions
          </DashboardLink>
        )}
    </div>
  )
}
