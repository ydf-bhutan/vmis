"use client"

import Link from "next/link"
import {
  ChevronRight,
  LayoutDashboard,
  Link2,
  Plus,
  UserRound,
} from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { AttendanceCheckInCard } from "@/features/events/components/attendance-qr-scanner"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  canApplyAsCoordinator,
  canApplyAsVolunteer,
} from "@/features/registration/lib/participation-step"
import { ParticipationStatus } from "@/features/registration/components/participation-status"
import { useMyOnboarding } from "@/features/registration/hooks/use-my-onboarding"
import { useRegistrationOptions } from "@/features/registration/hooks/use-registration-options"
import { useShowsServiceProgress } from "@/features/service-hours/hooks"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { DashboardAssignment } from "../components/dashboard-assignment"
import {
  CoordinatorNextStep,
  VolunteerSetup,
} from "../components/dashboard-next-step"
import {
  DashboardPanel,
  LatestAnnouncements,
  ManagedEvents,
  RecentParticipation,
  ReviewQueues,
  ServiceHours,
  UpcomingManagedEvents,
  UpcomingParticipation,
  VolunteerOpportunities,
} from "../components/dashboard-overview"
import { useNavigation } from "../hooks/use-navigation"
import { canReviewOrganizationRequests, reportingRole } from "../lib/navigation"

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
  const showsServiceProgress = useShowsServiceProgress()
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
    canApplyAsVolunteer(user?.role_codes ?? []) &&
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
        organizationReview={canReviewOrganizationRequests(
          new Set(access.permissions),
          options.data?.area_can_review_organizations
        )}
        membershipPolicyPending={options.isPending}
      />
      {managesEvents && <ManagedEvents />}
      {coordinator && managesEvents && <UpcomingManagedEvents />}
    </>
  )
  const showOpportunities = enrolled
    ? showSchedule
    : showSchedule && !role && !onboardingPending
  // Check-in only helps people who can be registered for events.
  const showCheckIn = showSchedule && (enrolled || Boolean(role))
  const showServiceHours = enrolled && showsServiceProgress
  const showProfileLink =
    !enrolled &&
    profile &&
    !onboardingPending &&
    !showSetup &&
    !showParticipationStatus
  const showOrganizationsLink =
    profile && !role && applications.some(({ status }) => status === "APPROVED")
  const showAccount = showProfileLink || showOrganizationsLink
  const hasAside =
    showCheckIn ||
    showServiceHours ||
    showParticipationStatus ||
    showAccount ||
    shortcuts.length > 0

  return (
    <div className="space-y-6">
      {profile &&
        onboarding.data &&
        canApplyAsCoordinator(user?.role_codes ?? []) &&
        (!role || applications.length > 0) && (
          <CoordinatorNextStep applications={applications} />
        )}
      {showSetup && user?.id && (
        <VolunteerSetup
          accountId={user.id}
          offerApplication={applications.length === 0}
        />
      )}

      <div
        className={
          hasAside
            ? "grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem] xl:grid-cols-[minmax(0,1fr)_24rem]"
            : "space-y-6"
        }
      >
        <div className="min-w-0 space-y-6">
          {coordinator && profile && user?.id ? (
            <DashboardAssignment accountId={user.id} district={district}>
              {operations}
            </DashboardAssignment>
          ) : (
            operations
          )}
          {enrolled && showSchedule && <UpcomingParticipation />}
          <LatestAnnouncements />
          {showOpportunities && <VolunteerOpportunities />}
          {enrolled && showSchedule && <RecentParticipation />}
        </div>

        {hasAside && (
          <aside className="min-w-0 space-y-6" aria-label="Your workspace">
            {showCheckIn && <AttendanceCheckInCard />}
            {showServiceHours && <ServiceHours />}
            {showParticipationStatus && <ParticipationStatus />}
            {showAccount && (
              <DashboardPanel
                title="Your profile"
                icon={UserRound}
                description="Keep your personal and contact details up to date."
              >
                <div className="flex flex-wrap gap-2">
                  {showProfileLink && (
                    <Button
                      variant="outline"
                      size="sm"
                      nativeButton={false}
                      role="link"
                      render={<Link href="/dashboard/profile" />}
                    >
                      View my profile
                    </Button>
                  )}
                  {showOrganizationsLink && (
                    <Button
                      variant="outline"
                      size="sm"
                      nativeButton={false}
                      role="link"
                      render={<Link href="/dashboard/my-organizations" />}
                    >
                      View my Organizations / Institutions
                    </Button>
                  )}
                </div>
              </DashboardPanel>
            )}
            {shortcuts.length > 0 && (
              <DashboardPanel title="Quick links" icon={Link2}>
                <ul className="-mx-5 divide-y border-y">
                  {shortcuts.map((item) => (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        className="group flex min-w-0 items-center gap-3 px-5 py-2.5 text-sm transition-colors hover:bg-muted/40 focus-visible:bg-muted/40"
                      >
                        <item.icon
                          className="size-4 shrink-0 text-muted-foreground"
                          aria-hidden="true"
                        />
                        <span className="min-w-0 flex-1">{item.label}</span>
                        <ChevronRight
                          className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5"
                          aria-hidden="true"
                        />
                      </Link>
                    </li>
                  ))}
                </ul>
              </DashboardPanel>
            )}
          </aside>
        )}
      </div>
    </div>
  )
}
