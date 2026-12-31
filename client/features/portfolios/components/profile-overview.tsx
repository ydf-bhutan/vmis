"use client"

import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"

import { BannerPattern } from "@/components/banner-pattern"
import { StatusBadge } from "@/components/ui/status-badge"
import { Badge } from "@/components/ui/badge"
import Link from "next/link"
import { missingCoordinatorProfileFields } from "@/features/registration/lib/coordinator-profile"
import { useState, type ReactNode } from "react"
import {
  ArrowRight,
  Building2,
  Camera,
  CheckCircle2,
  CircleDashed,
  GraduationCap,
  HeartHandshake,
  LockKeyhole,
  Pencil,
  ShieldCheck,
  UserRound,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { UserAvatar } from "@/features/users/components/user-avatar"
import { userDisplayName } from "@/features/users/lib/user-identity"
import { workflowLabel } from "@/features/management/lib/workflow"
import { missingProfileDetails } from "../lib/profile-completion"
import { currentAddress } from "../lib/current-address"
import {
  profileHref,
  volunteerSetupPath,
  type ProfileApplication,
} from "../lib/profile-paths"
import type { Portfolio } from "../types"
import {
  ProfileSection,
  ProfileField as Field,
} from "@/components/profile-section"
import {
  canApplyAsCoordinator as mayApplyAsCoordinator,
  canApplyAsVolunteer,
} from "@/features/registration/lib/participation-step"
import { managesConsent } from "../lib/profile-completion"
import { ProfileRecords } from "@/features/portfolio-records/components/profile-records"
import { useShowsServiceProgress } from "@/features/service-hours/hooks"
import { ProfileServiceHours } from "@/features/service-hours/components/profile-service-hours"
import { MyCertificates } from "@/features/events/components/my-certificates"

function LinkButton({
  href,
  children,
  label,
  primary = false,
  size,
}: {
  href: string
  children: ReactNode
  label?: string
  primary?: boolean
  size?: "default" | "sm"
}) {
  return (
    <Button
      variant={primary ? "default" : "ghost"}
      size={size ?? (primary ? "default" : "sm")}
      nativeButton={false}
      role="link"
      render={<Link href={href} />}
      aria-label={label}
    >
      {children}
    </Button>
  )
}
function displayLabel(value?: string | null) {
  if (!value) return null
  const text = workflowLabel(value)
  return text.charAt(0).toUpperCase() + text.slice(1)
}
function date(value?: string | null) {
  return value
    ? new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeZone: value.length === 10 ? "UTC" : "Asia/Thimphu",
      }).format(new Date(value.length === 10 ? `${value}T00:00:00Z` : value))
    : null
}

export function ProfileOverview({
  data,
  application,
}: {
  data: Portfolio
  application?: ProfileApplication
}) {
  const nationalityCountries = useCountryOptions()
  const p = data.profile,
    programme = data.participation
  const [historyOpen, setHistoryOpen] = useState(false)
  const editable = data.account.permissions.includes("profile.update")
  const volunteer = data.eligibility.volunteer_role
  const showsServiceProgress = useShowsServiceProgress()
  const volunteerApplication = data.eligibility.application_status
  const volunteerPending = volunteerApplication === "PENDING"
  const roleCodes = data.roles.map(({ code }) => code)
  const mayVolunteer = canApplyAsVolunteer(roleCodes)
  const administrator = !mayApplyAsCoordinator(roleCodes)
  const showsOwnSkills = data.account.permissions.includes(
    "portfolio_records.manage_own"
  )
  const canApplyAsCoordinator = data.roles.some(({ code }) =>
    ["USER", "VOLUNTEER"].includes(code)
  )
  const coordinator =
    application ||
    data.roles.some((r) =>
      ["USER", "CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"].includes(r.code)
    )
  const missing = application
    ? missingCoordinatorProfileFields(data.profile)
    : missingProfileDetails(data).map((item) => item.label)
  const appointments = [
    ...data.organization_assignments,
    ...data.administrative_area_assignments,
  ]
  const currentOrganizations = data.organization_assignments.filter(
    (a) => a.is_current
  )
  const currentAreas = data.administrative_area_assignments.filter(
    (a) => a.is_current
  )
  const membershipAssignment = currentOrganizations.find(
    (a) =>
      a.organization_id &&
      a.organization_id === data.membership?.organization_id
  )
  const otherOrganizations = currentOrganizations.filter(
    (a) => a.id !== membershipAssignment?.id
  )
  // Administrators manage every Organization / Institution from the directory.
  const showsOrganizations =
    !administrator ||
    Boolean(data.membership) ||
    appointments.length > 0 ||
    Boolean(data.organization_setup?.pending_request_id)
  const otherAppointments = appointments.filter((a) => !a.is_current)
  const ParticipationIcon =
    !data.eligibility.consent_required ||
    data.eligibility.consent_status === "VERIFIED"
      ? CheckCircle2
      : CircleDashed
  const personalHref = profileHref("personal", application),
    programmeHref = profileHref("programme", application)
  const organizationParams = new URLSearchParams()
  if (application) organizationParams.set("application", application)
  if (!data.membership && data.organization_setup?.pending_request_id)
    organizationParams.set("tab", "requests")
  const organizationsHref = `/dashboard/my-organizations${organizationParams.size ? `?${organizationParams}` : ""}`
  return (
    <div className="space-y-6">
      <Card className="relative">
        <BannerPattern variant="descending" />
        <CardContent className="relative flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex min-w-0 items-start gap-4">
            <UserAvatar user={data.account} className="size-16 shrink-0" />
            <div className="min-w-0 space-y-2">
              <h2 className="text-lg font-semibold [overflow-wrap:anywhere]">
                {userDisplayName(data.account)}
              </h2>
              <p className="text-sm [overflow-wrap:anywhere] text-muted-foreground">
                {data.account.email}
              </p>
              <div className="flex flex-wrap gap-2">
                {data.roles.map((r) => (
                  <Badge
                    key={r.id}
                    variant="secondary"
                    className="max-w-full [overflow-wrap:anywhere] whitespace-normal"
                  >
                    {r.name}
                  </Badge>
                ))}
                {data.eligibility.email_verified && (
                  <StatusBadge>Email verified</StatusBadge>
                )}
              </div>
            </div>
          </div>
          {editable && (
            <div className="flex shrink-0 flex-wrap gap-2">
              <LinkButton href={profileHref("identity", application)}>
                <Pencil />
                Edit name
              </LinkButton>
              {data.account.permissions.includes("files.upload") && (
                <LinkButton href={profileHref("photo", application)}>
                  <Camera />
                  Change photo
                </LinkButton>
              )}
            </div>
          )}
        </CardContent>
      </Card>
      {((volunteer && missing.length > 0) || application) && (
        <Card className="relative border-primary/30 bg-accent/50">
          <BannerPattern />
          <CardContent className="relative flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex min-w-0 items-start gap-3">
              <span
                className="flex size-10 shrink-0 items-center justify-center rounded-full bg-primary/15 text-primary-text"
                aria-hidden="true"
              >
                <UserRound className="size-5" />
              </span>
              <div className="min-w-0">
                <h2 className="font-semibold">
                  {missing.length
                    ? "Complete your profile"
                    : "Your profile is ready"}
                </h2>
                <p className="mt-1 text-sm leading-6 text-muted-foreground">
                  {missing.length
                    ? `Complete your ${missing.join(", ")} step by step. You can edit each section afterwards.`
                    : "Your personal and organization / institution details are saved."}
                  {application &&
                    ` Then continue your ${application === "cluster" ? "cluster" : "dzongkhag"} coordinator application.`}
                </p>
              </div>
            </div>
            {editable && missing.length ? (
              <LinkButton
                primary
                href={profileHref(
                  application
                    ? p?.first_name
                      ? "personal"
                      : "identity"
                    : "complete",
                  application
                )}
              >
                Complete details
                <ArrowRight />
              </LinkButton>
            ) : application ? (
              <LinkButton
                primary
                href={`/dashboard/my-coordinator-applications/${application}`}
              >
                Continue application
                <ArrowRight />
              </LinkButton>
            ) : null}
          </CardContent>
        </Card>
      )}
      {editable &&
        !application &&
        ((!volunteer &&
          (mayVolunteer ||
            volunteerPending ||
            volunteerApplication === "REJECTED")) ||
          canApplyAsCoordinator) && (
          <ProfileSection title="Get involved" icon={HeartHandshake}>
            {volunteerPending && (
              <div className="mb-4 space-y-2">
                <StatusBadge>Volunteer application pending</StatusBadge>
                <p className="text-sm text-muted-foreground">
                  We’ll notify you after your application is reviewed.
                </p>
              </div>
            )}
            {volunteerApplication === "REJECTED" && (
              <div className="mb-4 space-y-2">
                <StatusBadge>Volunteer application rejected</StatusBadge>
                {data.eligibility.application_review_comment && (
                  <p className="text-sm break-words whitespace-pre-wrap text-muted-foreground">
                    {data.eligibility.application_review_comment}
                  </p>
                )}
              </div>
            )}
            <div className="flex flex-wrap gap-2">
              {!volunteer && !volunteerPending && mayVolunteer && (
                <LinkButton primary href={volunteerSetupPath}>
                  {volunteerApplication === "REJECTED"
                    ? "Apply again"
                    : "Join as a volunteer"}
                  <ArrowRight aria-hidden="true" />
                </LinkButton>
              )}
              {canApplyAsCoordinator && (
                <LinkButton
                  primary={volunteer}
                  size="default"
                  href="/dashboard/my-coordinator-applications"
                >
                  Apply as a coordinator <ArrowRight aria-hidden="true" />
                </LinkButton>
              )}
            </div>
          </ProfileSection>
        )}
      {showsServiceProgress &&
        (volunteer ||
          data.has_coordinator_contributions ||
          data.roles.some(
            ({ code }) =>
              code === "CLUSTER_COORDINATOR" || code === "DZONGKHAG_COORDINATOR"
          )) && <ProfileServiceHours />}
      {!application && data.account.permissions.includes("profile.read") && (
        <MyCertificates key={data.account.id} accountId={data.account.id} />
      )}
      <ProfileSection
        title="About me"
        description="A short introduction on your profile."
        icon={UserRound}
        edit={editable ? profileHref("bio", application) : undefined}
      >
        {p?.bio ? (
          <p className="[overflow-wrap:anywhere] whitespace-pre-wrap">
            {p.bio}
          </p>
        ) : (
          <p className="text-sm text-muted-foreground">
            {editable
              ? "Add a short introduction to help coordinators and programme staff get to know you."
              : "No bio has been added."}
          </p>
        )}
      </ProfileSection>
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="min-w-0 space-y-6">
          <ProfileSection
            title="Personal details"
            description="Your contact information and current address."
            icon={UserRound}
            edit={editable ? personalHref : undefined}
          >
            <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
              <Field
                label="Nationality (country)"
                value={
                  nationalityCountries.data?.find(
                    (country) => country.id === p?.nationality_country_id
                  )?.name
                }
              />
              {(p?.cid || p?.cid_status) && (
                <Field
                  label="CID number"
                  value={p?.cid_status === "NO_CID" ? "No CID" : p?.cid}
                />
              )}
              <Field label="Date of birth" value={date(p?.date_of_birth)} />
              <Field label="Gender" value={displayLabel(p?.gender)} />
              <Field label="Phone number" value={p?.phone} />
              <Field label="Marital status" value={p?.marital_status} />
              <Field
                label="Current address"
                value={currentAddress(data)}
                full
              />
            </dl>
          </ProfileSection>
          <ProfileSection
            title="Experience & education"
            description="Your education and experience."
            icon={GraduationCap}
            edit={editable ? programmeHref : undefined}
          >
            <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
              <Field
                label="Highest qualification"
                value={programme?.qualification}
              />
              <Field
                label="Education and experience"
                value={programme?.education_details}
                full
              />
            </dl>
          </ProfileSection>
          {showsOwnSkills && (
            <ProfileSection
              title="Skills & achievements"
              description="Your skills, certificates and achievements."
              icon={CheckCircle2}
            >
              <ProfileRecords
                records={data.profile_records ?? data.approved_records}
              />
              <div className="mt-5 border-t pt-3">
                <LinkButton href="/dashboard/my-skills-achievements">
                  Manage skills & achievements <ArrowRight />
                </LinkButton>
              </div>
            </ProfileSection>
          )}
        </div>
        <div className="min-w-0 space-y-6">
          {showsOrganizations && (
            <ProfileSection
              title="Organizations / Institutions"
              icon={Building2}
            >
              <div className="space-y-4">
                {data.membership && (
                  <div className="space-y-2">
                    <p className="text-sm font-semibold [overflow-wrap:anywhere]">
                      {data.membership.organization_name}
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      <Badge variant="secondary">
                        {data.membership.status === "ACTIVE"
                          ? "Member"
                          : "Membership request"}
                      </Badge>
                      {membershipAssignment && (
                        <Badge variant="secondary">Coordinator</Badge>
                      )}
                      <StatusBadge>
                        {displayLabel(data.membership.status)}
                      </StatusBadge>
                    </div>
                    {membershipAssignment && (
                      <p className="text-xs text-muted-foreground">
                        Coordinator since{" "}
                        {date(membershipAssignment.started_at)}
                      </p>
                    )}
                  </div>
                )}
                {otherOrganizations.map((appointment) => (
                  <div key={appointment.id} className="space-y-2">
                    <p className="text-sm font-semibold [overflow-wrap:anywhere]">
                      {appointment.scope_name}
                    </p>
                    <Badge variant="secondary">Coordinator</Badge>
                    <p className="text-xs text-muted-foreground">
                      Active since {date(appointment.started_at)}
                    </p>
                  </div>
                ))}
                {currentAreas.map((appointment) => (
                  <div key={appointment.id} className="space-y-2">
                    <p className="text-sm font-semibold [overflow-wrap:anywhere]">
                      {appointment.scope_name}
                    </p>
                    <Badge variant="secondary">Dzongkhag Coordinator</Badge>
                    <p className="text-xs text-muted-foreground">
                      Active since {date(appointment.started_at)}
                    </p>
                  </div>
                ))}
                {data.organization_setup?.pending_request_id &&
                  !data.membership && (
                    <div className="space-y-2">
                      <p className="text-sm font-medium [overflow-wrap:anywhere]">
                        {data.organization_setup.pending_request_name}
                      </p>
                      <StatusBadge>
                        Organization request pending review
                      </StatusBadge>
                    </div>
                  )}
                {!data.membership &&
                  !currentOrganizations.length &&
                  !currentAreas.length &&
                  !data.organization_setup?.pending_request_id && (
                    <p className="text-sm leading-6 text-muted-foreground">
                      {volunteer
                        ? "Connect with your Organization / Institution to complete your participation requirements."
                        : "Your affiliations and coordinator appointments will appear here."}
                    </p>
                  )}
                {data.account.permissions.includes("profile.read") && (
                  <LinkButton href={organizationsHref}>
                    {editable
                      ? "Manage Organizations / Institutions"
                      : "View Organizations / Institutions"}
                    <ArrowRight />
                  </LinkButton>
                )}
                {(coordinator || appointments.length > 0) && (
                  <div className="space-y-2 border-t pt-3">
                    {otherAppointments.length > 0 && (
                      <div className="space-y-3">
                        <Button
                          variant="ghost"
                          size="sm"
                          type="button"
                          aria-expanded={historyOpen}
                          onClick={() => setHistoryOpen(!historyOpen)}
                        >
                          {historyOpen
                            ? "Hide appointment history"
                            : "View appointment history"}
                        </Button>
                        {historyOpen && (
                          <ol className="ml-1 space-y-5 border-l border-border pl-5">
                            {otherAppointments.map((appointment) => (
                              <li
                                key={appointment.id}
                                className="relative min-w-0 space-y-1"
                              >
                                <span
                                  aria-hidden="true"
                                  className="absolute top-1 left-[-1.55rem] size-2.5 rounded-full border-2 border-muted-foreground bg-background"
                                />
                                <p className="text-sm leading-5 font-semibold [overflow-wrap:anywhere]">
                                  {appointment.scope_name}
                                </p>
                                <p className="text-xs leading-5 text-muted-foreground">
                                  From {date(appointment.started_at)}
                                  {appointment.ended_at
                                    ? ` to ${date(appointment.ended_at)}`
                                    : ""}
                                </p>
                              </li>
                            ))}
                          </ol>
                        )}
                      </div>
                    )}
                    {!administrator && (
                      <LinkButton href="/dashboard/my-coordinator-applications">
                        View coordinator applications <ArrowRight />
                      </LinkButton>
                    )}
                  </div>
                )}
              </div>
            </ProfileSection>
          )}
          {managesConsent(data.eligibility) && (
            <ProfileSection title="Guardian consent" icon={ShieldCheck}>
              <div className="space-y-4">
                <div className="flex items-start gap-2">
                  <ParticipationIcon
                    className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                    aria-hidden
                  />
                  <p className="text-sm leading-6">
                    {data.eligibility.consent_required
                      ? "Submit your guardian consent and follow its review."
                      : "Guardian consent is not required under the current policy."}
                  </p>
                </div>
                <dl className="space-y-4">
                  <Field
                    label="Guardian consent"
                    value={
                      data.eligibility.consent_required
                        ? displayLabel(data.eligibility.consent_status) ||
                          "Submission needed"
                        : "Not required under the current policy"
                    }
                  />
                </dl>
                {data.account.permissions.includes("profile.read") && (
                  <LinkButton href={profileHref("participation", application)}>
                    {editable ? "Manage consent" : "View consent"}
                    <ArrowRight />
                  </LinkButton>
                )}
              </div>
            </ProfileSection>
          )}
          <div className="flex items-start gap-2 px-1 text-xs leading-5 text-muted-foreground">
            <LockKeyhole className="mt-0.5 size-3.5 shrink-0" aria-hidden />
            <p>
              Your profile is private. Only you and authorized programme staff
              can view these details.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
