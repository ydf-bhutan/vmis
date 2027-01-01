"use client"
import {
  StatusCards,
  useStatusCounts,
} from "@/features/management/components/status-cards"
import Link from "next/link"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { ReviewRecordLink } from "@/features/management/components/review-record-link"
import { ShieldCheck } from "lucide-react"
import { ConsentReviewPage } from "./consent-review-page"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { consentKeys, useConsents } from "../hooks/use-volunteer-consents"
import {
  ManagementPage,
  FilterBar,
  ManagementPagination as DataTablePagination,
  SearchField,
  Choice,
  QueryState,
  RecordsTable,
  TableRow,
  TableCell,
  WorkflowStatus,
  SubmittedDates,
  submittedRange,
} from "@/features/management/components/workflow-ui"
import { OrganizationChoice } from "@/features/management/components/management-selectors"
import {
  formatDate,
  reviewLabel,
  type ConsentMode,
} from "@/features/management/lib/workflow"
const statuses = ["PENDING", "REVISION_REQUIRED", "VERIFIED", "REJECTED"]
const statusOptions = [
  { value: "all", label: "Status" },
  ...statuses.map((value) => ({ value, label: reviewLabel(value) })),
]

export function VolunteerConsentsPage({
  initialSearch = "",
}: {
  initialSearch?: string
}) {
  return (
    <PermissionGate
      permissions={[
        "volunteers.consents.read_all",
        "volunteers.consents.read_scoped",
      ]}
      mode="any"
    >
      <ConsentList initialSearch={initialSearch} />
    </PermissionGate>
  )
}
function ConsentList({ initialSearch }: { initialSearch: string }) {
  const access = usePermissions(),
    mode: ConsentMode = access.can("volunteers.consents.read_all")
      ? "admin"
      : "coordinator"
  const [search, setSearch] = useState(initialSearch),
    [status, setStatus] = useState(initialSearch ? "" : "PENDING"),
    [organization, setOrganization] = useState<{
      id: string
      name: string
    } | null>(null),
    [page, setPage] = useState(1),
    [selected, setSelected] = useRecordRoute("/dashboard/volunteer-consents"),
    [from, setFrom] = useState(""),
    [to, setTo] = useState("")
  const term = useDebouncedValue(search.trim()),
    query = useConsents(mode, {
      volunteer_search: term,
      status,
      organization_id: organization?.id,
      page,
      page_size: 20,
      ...submittedRange(from, to),
    })
  const counts = useStatusCounts(
    consentKeys.all,
    `/api/v1/${mode}/volunteer-consents/summary`
  )
  function clear() {
    setSearch("")
    setStatus("")
    setOrganization(null)
    setFrom("")
    setTo("")
    setPage(1)
  }
  if (selected)
    return (
      <ConsentReviewPage
        key={selected}
        mode={mode}
        id={selected}
        onClose={() => setSelected("")}
      />
    )
  const hasFilters = Boolean(
    [search.trim(), status, organization?.id, from, to].filter(Boolean)
      .length || page > 1
  )
  return (
    <ManagementPage
      title="Consent Verification"
      description={
        mode === "admin"
          ? "Review parent or guardian consent and help volunteers get ready to participate."
          : "Review consent for volunteers in your assigned organizations / institutions."
      }
    >
      <StatusCards
        label="Consent forms by status"
        className="mb-6"
        counts={counts}
        statuses={statuses}
        options={statusOptions}
        value={status}
        cleared=""
        onChange={(value) => {
          setStatus(value)
          setPage(1)
        }}
      />
      <FilterBar
        activeCount={
          [search.trim(), status, organization?.id, from, to].filter(Boolean)
            .length
        }
        onClear={clear}
        onRefresh={() => {
          void query.refetch()
          void counts.refetch()
        }}
        refreshing={query.isFetching || counts.isFetching}
        advanced={
          <>
            <OrganizationChoice
              searchInDropdown
              value={organization}
              onChange={(next) => {
                setOrganization(next)
                setPage(1)
              }}
            />
            <SubmittedDates
              from={from}
              to={to}
              onChange={(start, end) => {
                setFrom(start)
                setTo(end)
                setPage(1)
              }}
            />
          </>
        }
        primaryControl={
          <SearchField
            label="Search Volunteers"
            value={search}
            onChange={(next) => {
              setSearch(next)
              setPage(1)
            }}
          />
        }
      >
        <Choice
          label="Status"
          value={status || "all"}
          onChange={(next) => {
            setStatus(next === "all" ? "" : next)
            setPage(1)
          }}
          options={statusOptions}
        />
      </FilterBar>
      <QueryState
        emptyIcon={ShieldCheck}
        emptyTitle={hasFilters ? "No matching records" : "No consent forms yet"}
        emptyMessage={
          hasFilters
            ? status === "PENDING"
              ? "No consent forms are waiting for verification."
              : "No consent forms match the selected filters."
            : "Submitted consent forms will appear here for review."
        }
        emptyAction={
          hasFilters ? (
            <Button variant="outline" onClick={clear}>
              Clear Filters
            </Button>
          ) : null
        }
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length}
      >
        <RecordsTable
          headers={[
            "Volunteer consent",
            "Organization / Institution",
            "Submitted",
            "Status",
            "Actions",
          ]}
          footer={
            <DataTablePagination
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
                <div className="flex min-w-0 items-center gap-3">
                  <ReviewAvatar
                    name={row.volunteer_name || "Volunteer"}
                    fileId={row.avatar_file_id}
                    path={`/api/v1/${mode}/volunteer-consents/${encodeURIComponent(row.id)}/avatar-url`}
                  />
                  <div className="min-w-0">
                    <Link
                      href={`/dashboard/volunteer-consents/${encodeURIComponent(row.id)}`}
                      className="font-medium hover:text-primary-text"
                    >
                      {row.volunteer_name || "Review volunteer consent"}
                    </Link>
                    {row.volunteer_email && (
                      <p className="text-xs [overflow-wrap:anywhere] text-muted-foreground">
                        {row.volunteer_email}
                      </p>
                    )}
                  </div>
                </div>
              </TableCell>
              <TableCell>
                {row.organization_name ||
                  (row.organization_id
                    ? organization?.id === row.organization_id
                      ? organization.name
                      : "View in details"
                    : "Independent volunteer")}
              </TableCell>
              <TableCell className="whitespace-nowrap">
                {formatDate(row.submitted_at)}
              </TableCell>
              <TableCell>
                <WorkflowStatus status={row.status} />
              </TableCell>
              <TableCell>
                <ReviewRecordLink
                  name={row.volunteer_name || "volunteer consent"}
                  href={`/dashboard/volunteer-consents/${encodeURIComponent(row.id)}`}
                />
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
    </ManagementPage>
  )
}
