"use client"
import { Inbox } from "lucide-react"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import type { LocationSummary } from "@/features/locations/types"
import {
  useOrganizationRequests,
  useOrganizationRequest,
  useReviewOrganizationRequest,
} from "../hooks/use-organization-requests"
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
  ActionMenu,
  RecordPage,
  DetailFields,
  RelatedPerson,
  WorkflowHistory,
  DocumentAction,
  ReviewActions,
  SubmittedDates,
  submittedRange,
} from "@/features/management/components/workflow-ui"
import {
  OrganizationTypeChoice,
  TypeName,
  LocationFilter,
  LocationName,
  OrganizationChoice,
} from "@/features/management/components/management-selectors"
import {
  formatDate,
  reviewStatuses,
  workflowLabel,
} from "@/features/management/lib/workflow"
export function OrganizationRequestsPage() {
  return (
    <PermissionGate
      permissions={[
        "organizations.requests.read_all",
        "organizations.requests.read_scoped",
      ]}
      mode="any"
    >
      <RequestList />
    </PermissionGate>
  )
}
function RequestList() {
  const [search, setSearch] = useState(""),
    [status, setStatus] = useState("PENDING"),
    [type, setType] = useState(""),
    [location, setLocation] = useState<LocationSummary | null>(null),
    [page, setPage] = useState(1),
    [selected, setSelected] = useRecordRoute(
      "/dashboard/organization-requests"
    ),
    [from, setFrom] = useState(""),
    [to, setTo] = useState("")
  const term = useDebouncedValue(search.trim()),
    query = useOrganizationRequests({
      search: term,
      status,
      organization_type_id: type,
      location_id: location?.id,
      page,
      page_size: 20,
      ...submittedRange(from, to),
    })
  function clear() {
    setSearch("")
    setStatus("")
    setType("")
    setLocation(null)
    setFrom("")
    setTo("")
    setPage(1)
  }
  if (selected)
    return (
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
        <OrganizationRequestDetails
          id={selected}
          onClose={() => setSelected("")}
        />
      </main>
    )
  const hasFilters = Boolean(
    [search.trim(), status, type, location?.id, from, to].filter(Boolean)
      .length || page > 1
  )
  return (
    <ManagementPage
      title="Organization Registration Requests"
      description="Review requests to add schools, colleges, youth groups, and other organizations to VMIS."
    >
      <FilterBar
        activeCount={
          [search.trim(), status, type, location?.id, from, to].filter(Boolean)
            .length
        }
        onClear={clear}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        total={query.data?.meta.total_items}
        noun="requests"
        advanced={
          <>
            <LocationFilter
              value={location}
              onChange={(next) => {
                setLocation(next)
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
      >
        <SearchField
          label="Search requests"
          value={search}
          onChange={(next) => {
            setSearch(next)
            setPage(1)
          }}
        />
        <Choice
          label="Status"
          value={status || "all"}
          onChange={(next) => {
            setStatus(next === "all" ? "" : next)
            setPage(1)
          }}
          options={[
            { value: "all", label: "All statuses" },
            ...reviewStatuses.map((value) => ({
              value,
              label: workflowLabel(value),
            })),
          ]}
        />
        <OrganizationTypeChoice
          value={type}
          all
          onChange={(next) => {
            setType(next)
            setPage(1)
          }}
        />
      </FilterBar>
      <QueryState
        emptyIcon={Inbox}
        emptyTitle={
          hasFilters ? "No matching records" : "No organization requests yet"
        }
        emptyMessage={
          hasFilters
            ? "No organization requests match the selected filters."
            : "Submitted organization requests will appear here for review."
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
          headers={["Organization", "Type", "Submitted", "Status", "Actions"]}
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
                <Button
                  variant="link"
                  className="h-auto p-0 text-left whitespace-normal"
                  onClick={() => setSelected(row.id)}
                >
                  {row.organization_name}
                </Button>
              </TableCell>
              <TableCell>
                <TypeName id={row.organization_type_id} />
              </TableCell>
              <TableCell className="whitespace-nowrap">
                {formatDate(row.submitted_at)}
              </TableCell>
              <TableCell>
                <WorkflowStatus status={row.status} />
              </TableCell>
              <TableCell>
                <ActionMenu
                  name={row.organization_name}
                  actions={[
                    { label: "Review", run: () => setSelected(row.id) },
                  ]}
                />
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
    </ManagementPage>
  )
}
export function OrganizationRequestDetails({
  id,
  onClose,
}: {
  id: string
  onClose: () => void
}) {
  const query = useOrganizationRequest(id),
    mutation = useReviewOrganizationRequest(),
    access = usePermissions(),
    [existing, setExisting] = useState<{ id: string; name: string } | null>(
      null
    )
  const row = query.data
  return (
    <RecordPage
      title="Organization Registration Request"
      description="Review the organization, supporting document, and submission history."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
      >
        {row && (
          <div className="space-y-6">
            <DetailFields
              fields={[
                [
                  "Applicant",
                  <RelatedPerson key="applicant" id={row.applicant_user_id} />,
                ],
                ["Organization", row.organization_name],
                ["Type", <TypeName key="type" id={row.organization_type_id} />],
                ["Registration number", row.registration_number],
                ["Organization email", row.email],
                ["Organization phone", row.phone],
                ["Address", row.address_text],
                [
                  "Location",
                  <LocationName key="location" id={row.location_id} />,
                ],
                ["Submitted", formatDate(row.submitted_at)],
                ["Status", <WorkflowStatus key="status" status={row.status} />],
                ["Reviewed", formatDate(row.reviewed_at)],
                [
                  "Reviewed by",
                  row.reviewed_by_user_id ? (
                    <RelatedPerson
                      key="reviewer"
                      id={row.reviewed_by_user_id}
                    />
                  ) : (
                    "—"
                  ),
                ],
                ["Latest comment", row.review_comment],
              ]}
            />
            <DocumentAction
              fileId={row.supporting_file_id}
              path={`/api/v1/organization-registration-requests/${encodeURIComponent(id)}/supporting-document-url`}
              available={Boolean(row.supporting_file_id)}
            />
            <WorkflowHistory actions={row.actions} />
            <ReviewActions
              status={row.status}
              prefix="organizations.requests"
              pending={mutation.isPending}
              description={`Approve ${row.organization_name}? This creates an official organization record, or links the request to the existing organization you select.`}
              mutate={(action, comment) => {
                if (action === "verify")
                  throw new Error("Invalid organization action")
                return mutation.mutateAsync({
                  id,
                  action,
                  comment: comment || undefined,
                  existing_organization_id:
                    action === "approve" ? existing?.id : undefined,
                })
              }}
            >
              {access.can("organizations.read") && (
                <div className="space-y-2">
                  <p className="text-sm text-muted-foreground">
                    Optional: link to an existing organization if this is a
                    duplicate.
                  </p>
                  <OrganizationChoice
                    value={existing}
                    onChange={setExisting}
                    disabled={mutation.isPending}
                  />
                </div>
              )}
            </ReviewActions>
          </div>
        )}
      </QueryState>
    </RecordPage>
  )
}
