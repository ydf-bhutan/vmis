"use client"
import {
  StatusCards,
  useStatusCounts,
} from "@/features/management/components/status-cards"
import Link from "next/link"
import { OrganizationProfileDetails } from "@/features/organizations/components/organization-profile-details"
import { OrganizationAddress } from "@/features/organizations/components/organization-address"
import { OrganizationLogo } from "@/features/organizations/components/organization-logo"

import { Building2, Inbox, UserRound } from "lucide-react"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import {
  Accordion,
  AccordionItem,
  AccordionTrigger,
  AccordionContent,
} from "@/components/ui/accordion"
import { ReviewContent } from "@/features/management/components/review-reason"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useState, type ReactNode } from "react"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { canReviewOrganizationRequests } from "@/features/dashboard/lib/navigation"
import { useRegistrationOptions } from "@/features/registration/hooks/use-registration-options"
import {
  AccessDenied,
  PermissionGate,
} from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import type { LocationSummary } from "@/features/locations/types"
import {
  organizationRequestKeys,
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
  OrganizationChoice,
} from "@/features/management/components/management-selectors"
import {
  formatDate,
  reviewStatuses,
  reviewLabel,
} from "@/features/management/lib/workflow"
const statusOptions = [
  { value: "all", label: "Status" },
  ...reviewStatuses.map((value) => ({ value, label: reviewLabel(value) })),
]

export function OrganizationRequestsPage() {
  return (
    <PermissionGate
      permissions={[
        "organizations.requests.read_all",
        "organizations.requests.read_scoped",
      ]}
      mode="any"
    >
      <AreaReviewGate />
    </PermissionGate>
  )
}

/** Coordinators have nothing to open here while area review is switched off. */
function AreaReviewGate() {
  const access = usePermissions()
  const options = useRegistrationOptions()
  const allowed = canReviewOrganizationRequests(
    new Set(access.permissions),
    options.data?.area_can_review_organizations
  )
  if (!allowed && options.isPending)
    return <Skeleton className="m-5 h-72" aria-label="Loading requests" />
  // If the policy could not be read, the list request reports what happened.
  if (!allowed && !options.isError) return <AccessDenied />
  return <RequestList />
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
  const counts = useStatusCounts(
    organizationRequestKeys.all,
    "/api/v1/admin/organization-registration-requests/summary"
  )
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
      <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
        <OrganizationRequestDetails
          key={selected}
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
      title="Organization / Institution Registration Requests"
      description="Review requests to add schools, colleges, youth groups, and other organizations / institutions to VMIS."
    >
      <StatusCards
        label="Requests by status"
        className="mb-6"
        counts={counts}
        statuses={["PENDING", "REVISION_REQUIRED", "APPROVED", "REJECTED"]}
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
          [search.trim(), status, type, location?.id, from, to].filter(Boolean)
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
        primaryControl={
          <SearchField
            label="Search requests"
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
          hasFilters
            ? "No matching records"
            : "No organization / institution requests yet"
        }
        emptyMessage={
          hasFilters
            ? "No organization / institution requests match the selected filters."
            : "Submitted organization / institution requests will appear here for review."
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
            "Organization / Institution",
            "Type",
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
                <Button
                  variant="ghost"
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
    <CatalogEditorSection
      title="Review organization / institution request"
      description="Review the organization / institution and supporting document, then record your decision."
      icon={Building2}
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
            <section className="space-y-4 rounded-xl border bg-card p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <OrganizationLogo
                    fileId={row.logo_file_id}
                    path={`/api/v1/organization-registration-requests/${encodeURIComponent(id)}/logo-url`}
                  />
                  <div className="min-w-0 space-y-1">
                    <h2 className="text-base font-semibold [overflow-wrap:anywhere]">
                      {row.organization_name}
                    </h2>
                    <p className="text-sm text-muted-foreground">
                      <TypeName id={row.organization_type_id} />
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Submitted {formatDate(row.submitted_at)}
                    </p>
                  </div>
                </div>
                <WorkflowStatus status={row.status} />
              </div>
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">Submitted by</p>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <RelatedPerson
                    id={row.applicant_user_id}
                    people={row.people}
                  />
                  {row.applicant_user_id && access.can("users.read") && (
                    <Button
                      variant="outline"
                      size="sm"
                      nativeButton={false}
                      role="link"
                      render={
                        <Link
                          href={`/dashboard/users/${encodeURIComponent(row.applicant_user_id)}`}
                        />
                      }
                    >
                      <UserRound />
                      View sender details
                    </Button>
                  )}
                </div>
              </div>
            </section>
            <ReviewActions
              key={row.id}
              compact
              heading="Organization / Institution decision"
              positiveLabel="Approve organization / institution"
              status={row.status}
              prefix="organizations.requests"
              pending={mutation.isPending}
              description={`Approve ${row.organization_name}? This adds the Organization / Institution to VMIS, or links the request to an existing Organization / Institution you select.`}
              mutate={(action, comment) => {
                if (action === "verify")
                  throw new Error("Invalid organization / institution action")
                return mutation.mutateAsync({
                  id,
                  action,
                  comment: comment || undefined,
                  existing_organization_id:
                    action === "approve" ? existing?.id : undefined,
                })
              }}
            >
              <div className="space-y-2">
                <p className="text-sm text-muted-foreground">
                  Already listed? Select the existing Organization / Institution
                  to link this request.
                </p>
                <OrganizationChoice
                  value={existing}
                  onChange={setExisting}
                  disabled={mutation.isPending}
                />
              </div>
            </ReviewActions>
            <Accordion className="rounded-xl border bg-card px-4">
              <AccordionItem value="organization">
                <AccordionTrigger>
                  Organization / Institution details
                </AccordionTrigger>
                <AccordionContent>
                  <DetailFields
                    surface="plain"
                    fields={[
                      ["Email", row.email],
                      ["Phone", row.phone],
                      [
                        "Address",
                        <OrganizationAddress
                          key="address"
                          countryId={row.country_id}
                          locationId={row.location_id}
                        />,
                      ],
                    ]}
                  />
                  <div className="mt-5">
                    <OrganizationProfileDetails
                      details={row}
                      certificatePath={`/api/v1/organization-registration-requests/${encodeURIComponent(id)}/registration-certificate-url`}
                    />
                  </div>
                </AccordionContent>
              </AccordionItem>
            </Accordion>
            {row.supporting_file_id && (
              <section className="space-y-4 rounded-xl border bg-card p-5">
                <h2 className="text-base font-semibold">
                  Previous supporting document
                </h2>
                <DocumentAction
                  metadataSurface="plain"
                  document={row.documents?.[row.supporting_file_id]}
                  path={`/api/v1/organization-registration-requests/${encodeURIComponent(id)}/supporting-document-url`}
                  label="View previous supporting document"
                />
              </section>
            )}
            {(row.review_comment ||
              row.reviewed_at ||
              row.reviewed_by_user_id) && (
              <section className="space-y-3 rounded-xl border bg-card p-5">
                <h2 className="text-base font-semibold">Latest review</h2>
                <DetailFields
                  surface="plain"
                  fields={[
                    ...(row.reviewed_at
                      ? [
                          ["Reviewed", formatDate(row.reviewed_at)] as [
                            string,
                            string,
                          ],
                        ]
                      : []),
                    ...(row.reviewed_by_user_id
                      ? [
                          [
                            "Reviewed by",
                            <RelatedPerson
                              key="reviewer"
                              id={row.reviewed_by_user_id}
                              people={row.people}
                            />,
                          ] as [string, ReactNode],
                        ]
                      : []),
                  ]}
                />
                {row.review_comment && (
                  <ReviewContent text={row.review_comment} />
                )}
              </section>
            )}
            <WorkflowHistory
              actions={row.actions}
              people={row.people}
              collapsible
              title="Review history"
            />
          </div>
        )}
      </QueryState>
    </CatalogEditorSection>
  )
}
