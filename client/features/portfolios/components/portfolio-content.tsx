"use client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import {
  managementError,
  workflowLabel,
} from "@/features/management/lib/workflow"
import { userDisplayName } from "@/features/users/lib/user-identity"
import { usePortfolio } from "../hooks"
import type { Portfolio } from "../types"
import { currentAddress } from "../lib/current-address"
import { ProfileRecords } from "@/features/portfolio-records/components/profile-records"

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
export function PortfolioContent({ data }: { data: Portfolio }) {
  const p = data.profile,
    programme = data.participation
  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-lg font-semibold">
          {userDisplayName(data.account)}
        </h2>
        <div className="mt-2 flex flex-wrap gap-2">
          {data.roles.map((r) => (
            <Badge variant="secondary" key={r.id}>
              {r.name}
            </Badge>
          ))}
        </div>
        <p className="mt-2 text-sm text-muted-foreground">
          Private portfolio. Visible to you and authorized programme staff.
        </p>
      </div>
      {p?.bio && (
        <section className="space-y-2 border-t pt-5">
          <h3 className="font-semibold">About</h3>
          <p className="text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
            {p.bio}
          </p>
        </section>
      )}
      {[
        [
          "Personal and contact details",
          {
            "Date of birth": birthDate(p?.date_of_birth),
            Gender: p?.gender ? label(p.gender) : null,
            "Phone number": p?.phone,
            "Marital status": p?.marital_status,
            "Current address": currentAddress(data),
          },
        ],
        [
          "Education and programme interests",
          {
            "Highest qualification": programme?.qualification,
            "Education and experience": programme?.education_details,
            "Volunteer term": programme?.volunteer_term,
            Interests: programme?.interests.join(", "),
          },
        ],
        [
          "Organization / Institution affiliation",
          {
            Organization: data.membership?.organization_name,
            "Affiliation status": data.membership
              ? workflowLabel(data.membership.status)
              : null,
          },
        ],
      ].map(([title, fields]) => (
        <section key={String(title)} className="border-t pt-5">
          <h3 className="mb-4 font-semibold">{String(title)}</h3>
          <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
            {Object.entries(fields).map(([label, value]) => (
              <div key={label} className="min-w-0">
                <dt className="text-sm text-muted-foreground">{label}</dt>
                <dd className="mt-1 text-sm break-words whitespace-pre-wrap">
                  {value || (
                    <span className="text-muted-foreground">Not provided</span>
                  )}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      ))}
      <section className="space-y-5 border-t pt-5">
        <h3 className="font-semibold">Skills & achievements</h3>
        <ProfileRecords
          records={data.profile_records ?? data.approved_records}
        />
      </section>
      {data.roles.some((r) => r.code === "VOLUNTEER") && (
        <section className="border-t pt-5">
          <h3 className="mb-3 font-semibold">Participation requirements</h3>
          <p className="text-sm">
            {data.eligibility.eligible_for_participation
              ? "Your current participation requirements are complete."
              : "Some participation requirements need attention."}
          </p>
          <dl className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <dt className="text-sm text-muted-foreground">Consent</dt>
              <dd className="mt-1 text-sm">
                {data.eligibility.consent_required
                  ? data.eligibility.consent_status
                    ? workflowLabel(data.eligibility.consent_status)
                    : "Submission needed"
                  : "Not required under the current policy"}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-muted-foreground">
                Organization approval
              </dt>
              <dd className="mt-1 text-sm">
                {data.eligibility.organization_membership_status
                  ? workflowLabel(
                      data.eligibility.organization_membership_status
                    )
                  : "No active affiliation"}
              </dd>
            </div>
          </dl>
        </section>
      )}
      {(data.organization_assignments.length > 0 ||
        data.administrative_area_assignments.length > 0) && (
        <section className="border-t pt-5">
          <h3 className="mb-3 font-semibold">Coordinator appointments</h3>
          {[
            ...data.organization_assignments,
            ...data.administrative_area_assignments,
          ].map((a) => (
            <p key={a.id} className="mt-2 text-sm">
              {a.is_current ? "Active appointment" : "Previous appointment"}{" "}
              {a.scope_name} / {new Date(a.started_at).toLocaleDateString()}
            </p>
          ))}
        </section>
      )}
    </div>
  )
}
export function StaffPortfolio({
  kind,
  userId,
}: {
  kind: "volunteers" | "coordinators"
  userId: string
}) {
  const query = usePortfolio({ kind, userId })
  return (
    <section className="space-y-4">
      <h2 className="font-semibold">Portfolio</h2>
      {query.isPending ? (
        <Skeleton className="h-64 w-full" />
      ) : query.isError ? (
        <div role="alert">
          <p className="text-sm text-destructive">
            {managementError(query.error)}
          </p>
          <Button variant="ghost" onClick={() => void query.refetch()}>
            Try again
          </Button>
        </div>
      ) : (
        query.data && <PortfolioContent data={query.data} />
      )}
    </section>
  )
}
