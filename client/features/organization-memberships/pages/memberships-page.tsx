"use client"
import { StatusBadge } from "@/components/ui/status-badge"
import { ReviewAvatar } from "@/features/management/components/review-avatar"

import Link from "next/link"
import { useState } from "react"
import { UsersRound } from "lucide-react"
import { Button } from "@/components/ui/button"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { membershipKeys, useMemberships } from "../hooks/use-memberships"
import {
  StatusCards,
  useStatusCounts,
} from "@/features/management/components/status-cards"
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
import { formatDate, listQuery } from "@/features/management/lib/workflow"
import { ReviewRecordLink } from "@/features/management/components/review-record-link"
import { reviewedMembershipLabel } from "../api/owner-api"
import { isTransientApiError } from "@/lib/api/http"

const statusOptions = [
  { value: "PENDING", label: "Awaiting review" },
  { value: "REVISION_REQUIRED", label: "Changes requested" },
  { value: "REJECTED", label: "Rejected" },
  { value: "ACTIVE", label: "Active" },
  { value: "LEFT", label: "Withdrawn / left" },
  { value: "INACTIVE", label: "Inactive" },
  { value: "REMOVED", label: "Removed" },
]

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
        key={organizationId}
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
  const defaultStatus = organizationId ? "ACTIVE" : "PENDING"
  const defaultOrganization = organizationId
    ? {
        id: organizationId,
        name: organizationName || "Selected Organization / Institution",
      }
    : null
  const [status, setStatus] = useState(defaultStatus)
  const [search, setSearch] = useState("")
  const [organization, setOrganization] = useState<{
    id: string
    name: string
  } | null>(defaultOrganization)
  const [page, setPage] = useState(1)
  const debounced = useDebouncedSearch(search.trim())
  const searchTerm = search.trim() ? debounced : ""
  const searchPending = search.trim() !== searchTerm
  const query = useMemberships(
    {
      status,
      search: searchTerm,
      organization_id: organization?.id,
      page,
      page_size: 20,
    },
    !searchPending
  )
  const counts = useStatusCounts(
    membershipKeys.all,
    `/api/v1/coordinator/organization-memberships/summary${listQuery({ organization_id: organizationId })}`
  )
  const loading = searchPending || query.isPending
  const refreshError = query.isRefetchError && isTransientApiError(query.error)
  const organizationChanged = organization?.id !== defaultOrganization?.id
  const hasFilters = Boolean(
    search.trim() || status !== defaultStatus || organizationChanged || page > 1
  )
  function clear() {
    setSearch("")
    setStatus(defaultStatus)
    setOrganization(defaultOrganization)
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
      <StatusCards
        label="Memberships by status"
        className="mb-6"
        counts={counts}
        statuses={["PENDING", "REVISION_REQUIRED", "ACTIVE", "REJECTED"]}
        options={statusOptions}
        value={status}
        cleared={defaultStatus}
        onChange={(value) => {
          setStatus(value)
          setPage(1)
        }}
      />
      <FilterBar
        activeCount={
          [search.trim(), status !== defaultStatus, organizationChanged].filter(
            Boolean
          ).length
        }
        onClear={clear}
        onRefresh={() => {
          void query.refetch()
          void counts.refetch()
        }}
        refreshing={searchPending || query.isFetching || counts.isFetching}
        advanced={
          <OrganizationChoice
            searchInDropdown
            value={organization}
            onChange={(next) => {
              setOrganization(next)
              setPage(1)
            }}
          />
        }
        primaryControl={
          <SearchField
            label="Search applicants"
            value={search}
            onChange={(value) => {
              setSearch(value)
              setPage(1)
            }}
          />
        }
      >
        <Choice
          label="Status"
          value={status}
          onChange={(value) => {
            setStatus(value)
            setPage(1)
          }}
          options={statusOptions}
        />
      </FilterBar>
      <QueryState
        error={loading || refreshError ? null : query.error}
        retry={() => void query.refetch()}
        empty={!loading && !query.data?.data.length}
        emptyIcon={UsersRound}
        emptyTitle={
          hasFilters
            ? "No matching memberships"
            : organizationId
              ? "No active memberships"
              : "No requests awaiting review"
        }
        emptyMessage={
          hasFilters
            ? "Try another search or clear your filters."
            : organizationId
              ? "Active members of this Organization / Institution will appear here."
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
          loading={loading}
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
                <StatusBadge>{reviewedMembershipLabel(row)}</StatusBadge>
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
      {refreshError && !loading && (
        <p role="status" className="mt-2 text-sm text-muted-foreground">
          Could not refresh memberships. Use Refresh records to try again.
        </p>
      )}
    </ManagementPage>
  )
}
