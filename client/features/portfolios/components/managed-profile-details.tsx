"use client"

import {
  Building2,
  ClipboardList,
  GraduationCap,
  HeartHandshake,
  NotebookText,
  UserRound,
} from "lucide-react"
import { ProfileField, ProfileSection } from "@/components/profile-section"
import { StatusBadge } from "@/components/ui/status-badge"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import { formatDay, workflowLabel } from "@/features/management/lib/workflow"
import { ProfileRecords } from "@/features/portfolio-records/components/profile-records"
import { currentAddress } from "../lib/current-address"
import type { Portfolio } from "../types"

function label(value?: string | null) {
  if (!value) return null
  const text = workflowLabel(value)
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export function ManagedProfileDetails({ data }: { data: Portfolio }) {
  const countries = useCountryOptions()
  const p = data.profile
  return (
    <>
      <ProfileSection title="Personal details" icon={UserRound}>
        <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
          <ProfileField label="Phone number" value={p?.phone} />
          <ProfileField
            label="Date of birth"
            value={p?.date_of_birth ? formatDay(p.date_of_birth) : null}
          />
          <ProfileField label="Gender" value={label(p?.gender)} />
          <ProfileField label="Marital status" value={p?.marital_status} />
          <ProfileField
            label="Nationality"
            value={
              countries.data?.find(
                (country) => country.id === p?.nationality_country_id
              )?.name
            }
          />
          {(p?.cid || p?.cid_status) && (
            <ProfileField
              label="CID number"
              value={p.cid_status === "NO_CID" ? "No CID" : p.cid}
            />
          )}
          <ProfileField
            label="Current address"
            value={currentAddress(data)}
            full
          />
        </dl>
      </ProfileSection>
      <ProfileSection title="Education and experience" icon={GraduationCap}>
        <dl className="space-y-5">
          <ProfileField
            label="Highest qualification"
            value={data.participation?.qualification}
          />
          <ProfileField
            label="Details"
            value={data.participation?.education_details}
          />
        </dl>
      </ProfileSection>
      <ProfileSection title="Skills & achievements" icon={HeartHandshake}>
        <ProfileRecords
          records={data.profile_records ?? data.approved_records}
        />
      </ProfileSection>
      <ProfileSection title="About" icon={NotebookText}>
        <p className="text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
          {p?.bio || (
            <span className="text-muted-foreground">Not added yet</span>
          )}
        </p>
      </ProfileSection>
    </>
  )
}

export function ManagedProfileSidebar({ data }: { data: Portfolio }) {
  const appointments = [
    ...data.organization_assignments,
    ...data.administrative_area_assignments,
  ]
  return (
    <>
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
      {appointments.length > 0 && (
        <ProfileSection title="Coordinator appointments" icon={ClipboardList}>
          <ul className="divide-y">
            {appointments.map((row) => (
              <li key={row.id} className="space-y-1 py-3 first:pt-0 last:pb-0">
                <p className="text-sm font-medium [overflow-wrap:anywhere]">
                  {row.scope_name}
                </p>
                <p className="text-xs text-muted-foreground">
                  {row.is_current ? "Since " : "Previous appointment, from "}
                  {formatDay(row.started_at)}
                </p>
              </li>
            ))}
          </ul>
        </ProfileSection>
      )}
    </>
  )
}
