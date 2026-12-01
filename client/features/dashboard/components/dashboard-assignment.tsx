"use client"

import { useQuery } from "@tanstack/react-query"
import { MapPin } from "lucide-react"
import type { ReactNode } from "react"
import {
  myCoordinatorAreas,
  myOrganizations,
  organizationOwnerKey,
} from "@/features/organization-memberships/api/owner-api"
import {
  DashboardData,
  DashboardLink,
  DashboardPanel,
} from "./dashboard-overview"

export function DashboardAssignment({
  accountId,
  district,
  children,
}: {
  accountId: string
  district: boolean
  children: ReactNode
}) {
  const query = useQuery({
    queryKey: [
      ...organizationOwnerKey(accountId),
      "dashboard-assignment",
      district,
    ],
    queryFn: async ({ signal }) => {
      if (district) {
        const result = await myCoordinatorAreas(1, signal)
        return { assignments: result.data, more: result.meta.total_pages > 1 }
      }
      const result = await myOrganizations(1, {}, signal)
      return {
        assignments: result.data
          .filter((row) => row.coordinator)
          .map((row) => ({
            id: row.organization_id,
            name: row.organization_name,
          })),
        more: result.meta.total_pages > 1,
      }
    },
  })
  const assignments = query.data?.assignments ?? []
  const noAssignments =
    query.isSuccess && !assignments.length && !query.data.more
  return (
    <>
      <DashboardPanel
        title={
          district
            ? "Assigned Dzongkhags"
            : "Assigned Organizations / Institutions"
        }
        icon={MapPin}
        action={
          <DashboardLink href="/dashboard/my-organizations">
            View assignments
          </DashboardLink>
        }
      >
        <DashboardData query={query}>
          {assignments.length ? (
            <ul className="flex flex-wrap gap-x-5 gap-y-2 text-sm font-medium">
              {assignments.slice(0, 4).map(({ id, name }) => (
                <li key={id} className="max-w-full break-words">
                  {name}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">
              {noAssignments
                ? "You have no current assignments."
                : "Open your assignments to see the full list."}
            </p>
          )}
        </DashboardData>
      </DashboardPanel>
      {!query.isPending && !noAssignments && children}
    </>
  )
}
