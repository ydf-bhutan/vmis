"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import { Badge } from "@/components/ui/badge"
import Link from "next/link"
import { useState, type ReactNode } from "react"
import {
  ArrowRight,
  Building2,
  Camera,
  CheckCircle2,
  CircleDashed,
  ClipboardList,
  GraduationCap,
  HeartHandshake,
  LockKeyhole,
  Pencil,
  ShieldCheck,
  UserRound,
  type LucideIcon,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { UserAvatar } from "@/features/users/components/user-avatar"
import { userDisplayName } from "@/features/users/lib/user-identity"
import { workflowLabel } from "@/features/management/lib/workflow"
import { missingProfileDetails } from "../lib/profile-completion"
import { currentAddress } from "../lib/current-address"
import { profileHref, type ProfileApplication } from "../lib/profile-paths"
import type { Portfolio } from "../types"
import { ProfileRecords } from "@/features/portfolio-records/components/profile-records"
import { ProfileServiceHours } from "@/features/service-hours/components/profile-service-hours"

function LinkButton({
  href,
  children,
  label,
  primary = false,
}: {
  href: string
  children: ReactNode
  label?: string
  primary?: boolean
}) {
  return (
    <Button
      variant={primary ? "default" : "ghost"}
      size={primary ? "default" : "sm"}
      nativeButton={false}
      role="link"
      render={<Link href={href} />}
      aria-label={label}
    >
      {children}
    </Button>
  )
}
function ProfileSection({
  title,
  description,
  icon: Icon,
  edit,
  children,
}: {
  title: string
  description?: string
  icon: LucideIcon
  edit?: string
  children: ReactNode
}) {
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>
          <h2 className="flex items-center gap-2">
            <Icon
              className="size-4 shrink-0 text-muted-foreground"
              aria-hidden
            />
            {title}
          </h2>
        </CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
        {edit && (
          <CardAction>
            <LinkButton href={edit} label={`Edit ${title.toLowerCase()}`}>
              <Pencil />
              Edit
            </LinkButton>
          </CardAction>
        )}
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  )
}
function Field({
  label,
  value,
  full = false,
}: {
  label: string
  value?: ReactNode
  full?: boolean
}) {
  return (
    <div className={full ? "min-w-0 sm:col-span-2" : "min-w-0"}>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="mt-1 text-sm [overflow-wrap:anywhere] whitespace-pre-wrap">
        {value || <span className="text-muted-foreground">Not added yet</span>}
      </dd>
    </div>
  )
}
function Tags({ values }: { values: string[] }) {
  const [expanded, setExpanded] = useState(false)
  if (!values.length)
    return <span className="text-muted-foreground">Not added yet</span>
  return (
    <div className="flex flex-wrap items-start gap-1.5">
      {(expanded ? values : values.slice(0, 8)).map((value, i) => (
        <Badge
          variant="secondary"
          className="max-w-full [overflow-wrap:anywhere] whitespace-normal"
          key={`${i}-${value}`}
        >
          {value}
        </Badge>
      ))}
      {values.length > 8 && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-expanded={expanded}
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? "Show less" : "Show all"}
        </Button>
      )}
    </div>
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
  const p = data.profile,
    programme = data.participation
  const [historyOpen, setHistoryOpen] = useState(false)
  const editable = data.account.permissions.includes("profile.update")
  const volunteer = data.roles.some((r) => r.code === "VOLUNTEER")
  const coordinator =
    application ||
    data.roles.some((r) =>
      ["APPLICANT", "CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"].includes(
        r.code
      )
    )
  const missing = missingProfileDetails(data)
  const appointments = [
    ...data.organization_assignments,
    ...data.administrative_area_assignments,
  ]
  const currentAppointments = appointments.filter((a) => a.is_current)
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
      <Card>
        <CardContent className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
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
      {volunteer && <ProfileServiceHours />}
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
      {(((volunteer || coordinator) && missing.length > 0) || application) && (
        <Card className="bg-muted/35">
          <CardContent className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <h2 className="font-semibold">
                {missing.length
                  ? "Complete your profile"
                  : "Your profile is ready"}
              </h2>
              <p className="mt-1 text-sm leading-6 text-muted-foreground">
                {missing.length
                  ? `Complete your ${missing.map((item) => item.label).join(", ")} step by step. You can edit each section afterwards.`
                  : "Your personal and organization / institution details are saved."}
                {application &&
                  ` Then continue your ${application === "cluster" ? "cluster" : "dzongkhag"} coordinator application.`}
              </p>
            </div>
            {editable && missing.length ? (
              <LinkButton primary href={profileHref("complete", application)}>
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
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="min-w-0 space-y-6">
          <ProfileSection
            title="Personal details"
            description="Your contact information and current address."
            icon={UserRound}
            edit={editable ? personalHref : undefined}
          >
            <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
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
            title="Experience & interests"
            description="Your education, strengths and interests."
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
              <Field
                label="Interests"
                value={<Tags values={programme?.interests ?? []} />}
              />
            </dl>
          </ProfileSection>
          <ProfileSection
            title="Skills & achievements"
            description="Your skills, certificates and achievements."
            icon={CheckCircle2}
          >
            <ProfileRecords
              records={data.profile_records ?? data.approved_records}
            />
            {editable && (
              <div className="mt-5 border-t pt-3">
                <LinkButton href="/dashboard/my-skills-achievements">
                  Manage skills & achievements <ArrowRight />
                </LinkButton>
              </div>
            )}
          </ProfileSection>
          {(volunteer || programme?.volunteer_term) && (
            <ProfileSection
              title="Participation"
              description="Your volunteer term and availability."
              icon={HeartHandshake}
              edit={editable ? programmeHref : undefined}
            >
              <dl className="space-y-5">
                <Field
                  label="Volunteer term"
                  value={programme?.volunteer_term}
                />
              </dl>
            </ProfileSection>
          )}
        </div>
        <div className="min-w-0 space-y-6">
          <ProfileSection title="Organization / Institution" icon={Building2}>
            <div className="space-y-4">
              {data.membership ? (
                <>
                  <p className="font-medium [overflow-wrap:anywhere]">
                    {data.membership.organization_name}
                  </p>
                  <StatusBadge>
                    {displayLabel(data.membership.status)}
                  </StatusBadge>
                  <p className="text-sm leading-6 text-muted-foreground">
                    Your affiliation follows the organization / institution
                    approval process.
                  </p>
                </>
              ) : data.organization_setup?.pending_request_id ? (
                <div className="space-y-2">
                  <p className="font-medium [overflow-wrap:anywhere]">
                    {data.organization_setup.pending_request_name}
                  </p>
                  <StatusBadge>Organization request pending review</StatusBadge>
                </div>
              ) : (
                <p className="text-sm leading-6 text-muted-foreground">
                  {volunteer
                    ? "Connect with your organization / institution to complete your participation requirements."
                    : "Your organization / institution affiliation will appear here when one is on file."}
                </p>
              )}
              {data.account.permissions.includes("profile.read") && (
                <LinkButton href={organizationsHref}>
                  {editable
                    ? "Manage organizations / institutions"
                    : "View organizations / institutions"}
                  <ArrowRight />
                </LinkButton>
              )}
            </div>
          </ProfileSection>
          {volunteer && (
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
          {(coordinator || appointments.length > 0) && (
            <ProfileSection
              title="Coordinator appointments"
              icon={ClipboardList}
            >
              <div className="space-y-4">
                {currentAppointments.length ? (
                  <ol className="ml-1 space-y-5 border-l border-border pl-5">
                    {currentAppointments.map((a) => (
                      <li key={a.id} className="relative min-w-0 space-y-1">
                        <span
                          aria-hidden="true"
                          className="absolute top-1 left-[-1.55rem] size-2.5 rounded-full border-2 border-primary bg-background"
                        />
                        <p className="text-sm leading-5 font-semibold [overflow-wrap:anywhere]">
                          {a.scope_name}
                        </p>
                        <p className="text-xs leading-5 text-muted-foreground">
                          Active since {date(a.started_at)}
                        </p>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="text-sm leading-6 text-muted-foreground">
                    {appointments.length
                      ? "You have no current coordinator appointment."
                      : "An approved appointment will appear here."}
                  </p>
                )}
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
                <LinkButton
                  href={
                    application
                      ? `/dashboard/my-coordinator-applications/${application}`
                      : "/dashboard/my-coordinator-applications"
                  }
                >
                  My applications
                  <ArrowRight />
                </LinkButton>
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
