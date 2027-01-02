"use client"

import { BannerPattern } from "@/components/banner-pattern"
import { useEffect, useRef, type ReactNode } from "react"
import {
  Building2,
  ClipboardList,
  GraduationCap,
  HeartHandshake,
  ShieldCheck,
  Trophy,
  UserRound,
} from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { StatusBadge } from "@/components/ui/status-badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { PageTitle } from "@/components/page-title"
import { Skeleton } from "@/components/ui/skeleton"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import {
  managementError,
  workflowLabel,
} from "@/features/management/lib/workflow"
import { userDisplayName } from "@/features/users/lib/user-identity"
import { ProfileRecords } from "@/features/portfolio-records/components/profile-records"
import { EventExperience } from "./event-experience"
import { ManageAccountLink } from "./manage-account-link"
import { usePortfolio } from "../hooks"
import type { Portfolio } from "../types"
import { currentAddress } from "../lib/current-address"
import { ProfileField, ProfileSection } from "@/components/profile-section"

function label(value: string) {
  const text = workflowLabel(value)
  return text.charAt(0).toUpperCase() + text.slice(1)
}
function birthDate(value?: string | null) {
  return value
    ? new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeZone: "UTC",
      }).format(new Date(`${value}T00:00:00Z`))
    : null
}

const portfolioColumns =
  "grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_320px]"

export function PortfolioContent({
  data,
  avatarPath,
  participationAction,
  showBlockingReasons = false,
  showAppointments = true,
  children,
  sidebar,
  staffKind,
}: {
  data: Portfolio
  avatarPath: string
  participationAction?: ReactNode
  showBlockingReasons?: boolean
  showAppointments?: boolean
  children?: ReactNode
  sidebar?: ReactNode
  staffKind?: "volunteers" | "coordinators"
}) {
  const p = data.profile
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    heading.current?.focus({ preventScroll: true })
  }, [data.account.id])
  const programme = data.participation
  const name = userDisplayName(data.account)
  const volunteer = data.eligibility.volunteer_role
  const appointments = [
    ...data.organization_assignments,
    ...data.administrative_area_assignments,
  ]
  const reasons = showBlockingReasons ? data.eligibility.blocking_reasons : []
  return (
    <div className="min-w-0 space-y-6">
      <Card className="relative">
        <BannerPattern variant="spaced" />
        <CardContent className="relative flex min-w-0 flex-wrap items-start gap-4">
          <ReviewAvatar
            name={name}
            fileId={data.account.avatar_file_id}
            path={avatarPath}
            className="size-16"
          />
          <div className="min-w-48 flex-1 space-y-2">
            <PageTitle
              ref={heading}
              tabIndex={-1}
              className="[overflow-wrap:anywhere] outline-none"
            >
              {name}
            </PageTitle>
            <p className="text-sm [overflow-wrap:anywhere] text-muted-foreground">
              {data.account.email}
            </p>
            {data.roles.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {data.roles.map((role) => (
                  <Badge
                    variant="secondary"
                    className="max-w-full [overflow-wrap:anywhere] whitespace-normal"
                    key={role.id}
                  >
                    {role.name}
                  </Badge>
                ))}
              </div>
            )}
          </div>
          {staffKind && data.can_view_account && (
            <ManageAccountLink userId={data.account.id} />
          )}
        </CardContent>
      </Card>
      {data.volunteer_hours && (
        <ProfileSection
          title="Service hours"
          icon={Trophy}
          description="The combined total accounts for overlapping participation and coordinator hours."
        >
          <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-2 lg:grid-cols-4">
            <ProfileField
              label="Verified participation hours"
              value={Number(data.volunteer_hours.verified).toLocaleString()}
            />
            <ProfileField
              label="Participation hours pending review"
              value={Number(data.volunteer_hours.pending).toLocaleString()}
            />
            {data.volunteer_hours.coordinator !== undefined && (
              <ProfileField
                label="Verified coordinator hours"
                value={Number(
                  data.volunteer_hours.coordinator
                ).toLocaleString()}
              />
            )}
            {data.volunteer_hours.combined !== undefined && (
              <ProfileField
                label="Combined verified hours"
                value={Number(data.volunteer_hours.combined).toLocaleString()}
              />
            )}
          </dl>
        </ProfileSection>
      )}
      {staffKind && (
        <EventExperience
          key={`${staffKind}:${data.account.id}`}
          kind={staffKind}
          userId={data.account.id}
        />
      )}
      {p?.bio && (
        <ProfileSection title="About" icon={UserRound}>
          <p className="text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
            {p.bio}
          </p>
        </ProfileSection>
      )}
      <div className={portfolioColumns}>
        <div className="min-w-0 space-y-6">
          <ProfileSection title="Personal details" icon={UserRound}>
            <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
              <ProfileField
                label="Date of birth"
                value={birthDate(p?.date_of_birth)}
              />
              <ProfileField
                label="Gender"
                value={p?.gender ? label(p.gender) : null}
              />
              <ProfileField label="Phone number" value={p?.phone} />
              <ProfileField label="Marital status" value={p?.marital_status} />
              <ProfileField
                label="Current address"
                value={currentAddress(data)}
                full
              />
            </dl>
          </ProfileSection>
          <ProfileSection title="Skills & achievements" icon={HeartHandshake}>
            <ProfileRecords
              records={data.profile_records ?? data.approved_records}
            />
          </ProfileSection>
          {children}
        </div>
        <div className="min-w-0 space-y-6">
          <ProfileSection title="Education and experience" icon={GraduationCap}>
            <dl className="space-y-4">
              <ProfileField
                label="Highest qualification"
                value={programme?.qualification}
              />
              <ProfileField
                label="Details"
                value={programme?.education_details}
              />
            </dl>
          </ProfileSection>
          <ProfileSection title="Organization / Institution" icon={Building2}>
            {data.membership ? (
              <div className="space-y-3">
                <p className="text-sm font-medium [overflow-wrap:anywhere]">
                  {data.membership.organization_name}
                </p>
                <StatusBadge>{label(data.membership.status)}</StatusBadge>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">
                No affiliation on file.
              </p>
            )}
          </ProfileSection>
          {(volunteer || reasons.length > 0 || participationAction) && (
            <ProfileSection
              title="Participation requirements"
              icon={ShieldCheck}
            >
              <div className="space-y-4">
                {volunteer && (
                  <>
                    <p className="text-sm">
                      {data.eligibility.eligible_for_participation
                        ? "Participation requirements are complete."
                        : "Some participation requirements need attention."}
                    </p>
                    <dl className="space-y-4">
                      <ProfileField
                        label="Consent"
                        value={
                          data.eligibility.consent_required
                            ? data.eligibility.consent_status
                              ? label(data.eligibility.consent_status)
                              : "Submission needed"
                            : "Not required under the current policy"
                        }
                      />
                      <ProfileField
                        label="Organization / Institution approval"
                        value={
                          data.eligibility.organization_membership_status
                            ? label(
                                data.eligibility.organization_membership_status
                              )
                            : "No active affiliation"
                        }
                      />
                    </dl>
                  </>
                )}
                {reasons.length > 0 && (
                  <ul className="list-disc space-y-1 pl-5 text-sm">
                    {reasons.map((reason) => (
                      <li key={reason}>{workflowLabel(reason)}</li>
                    ))}
                  </ul>
                )}
                {participationAction}
              </div>
            </ProfileSection>
          )}
          {showAppointments && appointments.length > 0 && (
            <ProfileSection
              title="Coordinator appointments"
              icon={ClipboardList}
            >
              <ul className="divide-y">
                {appointments.map((appointment) => (
                  <li
                    key={appointment.id}
                    className="space-y-1 py-3 first:pt-0 last:pb-0"
                  >
                    <p className="text-sm font-medium [overflow-wrap:anywhere]">
                      {appointment.scope_name}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {appointment.is_current
                        ? "Active appointment"
                        : "Previous appointment"}{" "}
                      - {new Date(appointment.started_at).toLocaleDateString()}
                    </p>
                  </li>
                ))}
              </ul>
            </ProfileSection>
          )}
          {sidebar}
        </div>
      </div>
    </div>
  )
}

export function StaffPortfolio({
  kind,
  userId,
  avatarPath,
  fallback,
  children,
  sidebar,
}: {
  kind: "volunteers" | "coordinators"
  userId: string
  avatarPath: string
  children?: ReactNode
  sidebar?: ReactNode
  fallback?: {
    name: string
    email: string
    fileId?: string | null
    roles: string[]
  }
}) {
  const query = usePortfolio({ kind, userId })
  const supplementaryContent = (children || sidebar) && (
    <div className={portfolioColumns}>
      <div className="min-w-0">{children}</div>
      <div className="min-w-0">{sidebar}</div>
    </div>
  )
  if (query.isPending)
    return (
      <div className="space-y-6">
        <Skeleton className="h-32 w-full" />
        {supplementaryContent}
      </div>
    )
  if (query.isError)
    return (
      <div className="space-y-4">
        {fallback && (
          <Card className="relative">
            <BannerPattern variant="spaced" />
            <CardContent className="relative flex items-center gap-4">
              <ReviewAvatar
                name={fallback.name}
                fileId={fallback.fileId}
                path={avatarPath}
                className="size-16"
              />
              <div className="min-w-0 space-y-2">
                <PageTitle className="[overflow-wrap:anywhere]">
                  {fallback.name}
                </PageTitle>
                <p className="text-sm [overflow-wrap:anywhere] text-muted-foreground">
                  {fallback.email}
                </p>
                <div className="flex flex-wrap gap-2">
                  {fallback.roles.map((role) => (
                    <Badge variant="secondary" key={role}>
                      {label(role)}
                    </Badge>
                  ))}
                </div>
              </div>
            </CardContent>
          </Card>
        )}
        <div role="alert" className="space-y-2">
          <p className="text-sm text-destructive">
            {managementError(query.error)}
          </p>
          <Button variant="outline" onClick={() => void query.refetch()}>
            Try again
          </Button>
        </div>
        {supplementaryContent}
      </div>
    )
  return (
    query.data && (
      <PortfolioContent
        data={query.data}
        avatarPath={avatarPath}
        staffKind={kind}
        showAppointments={kind !== "coordinators"}
        sidebar={sidebar}
      >
        {children}
      </PortfolioContent>
    )
  )
}
