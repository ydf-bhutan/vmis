"use client"
import { StatusBadge } from "@/components/ui/status-badge"
import { ReviewAvatar } from "@/features/management/components/review-avatar"

import Link from "next/link"
import { useState } from "react"
import { UsersRound } from "lucide-react"
import { Button } from "@/components/ui/button"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { useMemberships } from "../hooks/use-memberships"
import { OrganizationChoice } from "@/features/management/components/management-selectors"
import {
  ManagementPage,
  FilterBar,
  ManagementPagination,
  Choice,
  QueryState,
  RecordsTable,
  TableRow,
  TableCell,
  SearchField,
} from "@/features/management/components/workflow-ui"
import { formatDate } from "@/features/management/lib/workflow"
import { ReviewRecordLink } from "@/features/management/components/review-record-link"
import { membershipLabel } from "../api/owner-api"

export function MembershipsPage({
  organizationId,
  organizationName,
}: {
  organizationId?: string
  organizationName?: string
}) {
  return (
    <PermissionGate permissions="organizations.memberships.read_scoped">
      <MembershipList
        organizationId={organizationId}
        organizationName={organizationName}
      />
    </PermissionGate>
  )
}

function MembershipList({
  organizationId,
  organizationName,
}: {
  organizationId?: string
  organizationName?: string
}) {
  const access = usePermissions()
  const [status, setStatus] = useState(organizationId ? "ACTIVE" : "PENDING")
  const [search, setSearch] = useState("")
  const [organization, setOrganization] = useState<{
    id: string
    name: string
  } | null>(
    organizationId
      ? {
          id: organizationId,
          name: organizationName || "Selected Organization / Institution",
        }
      : null
  )
  const [page, setPage] = useState(1)
  const debounced = useDebouncedSearch(search.trim())
  const query = useMemberships({
    status,
    search: debounced,
    organization_id: organization?.id,
    page,
    page_size: 20,
  })
  const hasFilters = Boolean(
    search.trim() || status !== "PENDING" || organization || page > 1
  )
  function clear() {
    setSearch("")
    setStatus("PENDING")
    setOrganization(null)
    setPage(1)
  }
  return (
    <ManagementPage
      title={
        organizationId
          ? "Organization / Institution members"
          : "Membership requests"
      }
      description={
        organizationId
          ? "Manage active memberships and review affiliation requests for this Organization / Institution."
          : "Review and decide on Organization / Institution affiliation requests."
      }
    >
      <FilterBar
        activeCount={
          [search.trim(), status !== "PENDING", organization].filter(Boolean)
            .length
        }
        onClear={clear}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        advanced={
          access.can(
            ["organizations.read", "organizations.read_scoped"],
            "any"
          ) ? (
            <OrganizationChoice
              searchInDropdown
              value={organization}
              onChange={(next) => {
                setOrganization(next)
                setPage(1)
              }}
            />
          ) : undefined
        }
      >
        <SearchField
          label="Search applicants"
          value={search}
          onChange={(value) => {
            setSearch(value)
            setPage(1)
          }}
        />
        <Choice
          label="Status"
          value={status}
          onChange={(value) => {
            setStatus(value)
            setPage(1)
          }}
          options={[
            { value: "PENDING", label: "Awaiting review" },
            { value: "REVISION_REQUIRED", label: "Changes requested" },
            { value: "REJECTED", label: "Rejected" },
            { value: "ACTIVE", label: "Active memberships" },
            { value: "LEFT", label: "Withdrawn / left" },
            { value: "INACTIVE", label: "Inactive" },
            { value: "REMOVED", label: "Removed" },
          ]}
        />
      </FilterBar>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
        emptyIcon={UsersRound}
        emptyTitle={
          hasFilters ? "No matching memberships" : "No requests awaiting review"
        }
        emptyMessage={
          hasFilters
            ? "Try another search or clear your filters."
            : "Organization / Institution join requests will appear here for review."
        }
        emptyAction={
          hasFilters ? (
            <Button variant="outline" onClick={clear}>
              Clear filters
            </Button>
          ) : undefined
        }
      >
        <RecordsTable
          headers={[
            "Applicant",
            "Organization / Institution",
            "Submitted",
            "Status",
            "Action",
          ]}
          footer={
            <ManagementPagination
              page={page}
              pageSize={20}
              totalItems={query.data?.meta.total_items ?? 0}
              onPageChange={setPage}
            />
          }
        >
          {query.data?.data.map((row) => (
            <TableRow key={row.id}>
              <TableCell>
                <div className="flex items-center gap-3">
                  <ReviewAvatar
                    name={row.applicant_name || "Volunteer"}
                    fileId={row.avatar_file_id}
                    path={`/api/v1/coordinator/organization-memberships/${encodeURIComponent(row.id)}/avatar-url`}
                  />
                  <div className="min-w-0">
                    <Link
                      href={`/dashboard/organization-memberships/${row.id}`}
                      className="font-medium hover:text-primary-text"
                    >
                      {row.applicant_name}
                    </Link>
                    <p className="text-xs text-muted-foreground">
                      {row.applicant_email}
                    </p>
                  </div>
                </div>
              </TableCell>
              <TableCell>{row.organization_name}</TableCell>
              <TableCell>{formatDate(row.created_at)}</TableCell>
              <TableCell>
                <StatusBadge>{membershipLabel(row)}</StatusBadge>
              </TableCell>
              <TableCell>
                <ReviewRecordLink
                  name={row.applicant_name}
                  href={`/dashboard/organization-memberships/${encodeURIComponent(row.id)}`}
                />
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
    </ManagementPage>
  )
}
