"use client"
import { Inbox, UserRoundCheck } from "lucide-react"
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
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import type { LocationSummary } from "@/features/locations/types"
import {
  useApplications,
  useApplication,
  useReviewApplication,
} from "../hooks/use-coordinators"
import { useOrganizationRequest } from "@/features/organization-requests/hooks/use-organization-requests"
import { OrganizationRequestDetails } from "@/features/organization-requests/pages/organization-requests-page"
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
  LocationFilter,
  LocationName,
  OrganizationChoice,
  OrganizationName,
  UserChoice,
} from "@/features/management/components/management-selectors"
import {
  formatDate,
  reviewStatuses,
  workflowLabel,
} from "@/features/management/lib/workflow"
export function CoordinatorApplicationsPage() {
  return (
    <PermissionGate permissions="coordinators.applications.read_all">
      <ApplicationList />
    </PermissionGate>
  )
}
function ApplicationList() {
  const access = usePermissions(),
    [search, setSearch] = useState(""),
    [status, setStatus] = useState("PENDING"),
    [type, setType] = useState(""),
    [applicant, setApplicant] = useState<{ id: string; name: string } | null>(
      null
    ),
    [organization, setOrganization] = useState<{
      id: string
      name: string
    } | null>(null),
    [area, setArea] = useState<LocationSummary | null>(null),
    [page, setPage] = useState(1),
    [selected, setSelected] = useRecordRoute(
      "/dashboard/coordinator-applications"
    ),
    [from, setFrom] = useState(""),
    [to, setTo] = useState("")
  const term = useDebouncedValue(search.trim()),
    query = useApplications({
      search: term,
      applicant_user_id: applicant?.id,
      status,
      application_type: type,
      organization_id: organization?.id,
      administrative_area_id: area?.id,
      page,
      page_size: 20,
      ...submittedRange(from, to),
    })
  function clear() {
    setSearch("")
    setStatus("")
    setType("")
    setApplicant(null)
    setOrganization(null)
    setArea(null)
    setFrom("")
    setTo("")
    setPage(1)
  }
  if (selected)
    return (
      <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
        <CoordinatorApplicationDetails
          key={selected}
          id={selected}
          onClose={() => setSelected("")}
        />
      </main>
    )
  const hasFilters = Boolean(
    [
      search.trim(),
      status,
      type,
      applicant?.id,
      organization?.id,
      area?.id,
      from,
      to,
    ].filter(Boolean).length || page > 1
  )
  return (
    <ManagementPage
      title="Coordinator Applications"
      description="Review applications for Cluster Coordinator and Dzongkhag Coordinator roles."
    >
      <FilterBar
        activeCount={
          [
            search.trim(),
            status,
            type,
            applicant?.id,
            organization?.id,
            area?.id,
            from,
            to,
          ].filter(Boolean).length
        }
        onClear={clear}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        advanced={
          <>
            {access.can("users.read") && (
              <UserChoice
                label="Applicant"
                searchLabel="Search applicants"
                emptyLabel="All applicants"
                value={applicant}
                onChange={(next) => {
                  setApplicant(next)
                  setPage(1)
                }}
              />
            )}
            {type === "ORGANIZATION" && access.can("organizations.read") && (
              <OrganizationChoice
                value={organization}
                onChange={(next) => {
                  setOrganization(next)
                  setPage(1)
                }}
              />
            )}
            {type === "ADMINISTRATIVE_AREA" && (
              <LocationFilter
                dzongkhag
                value={area}
                onChange={(next) => {
                  setArea(next)
                  setPage(1)
                }}
              />
            )}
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
          label="Search application reasons"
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
        <Choice
          label="Application type"
          value={type || "all"}
          onChange={(next) => {
            setType(next === "all" ? "" : next)
            setOrganization(null)
            setArea(null)
            setPage(1)
          }}
          options={[
            { value: "all", label: "All types" },
            ...["ORGANIZATION", "ADMINISTRATIVE_AREA"].map((value) => ({
              value,
              label: workflowLabel(value),
            })),
          ]}
        />
      </FilterBar>
      <QueryState
        emptyIcon={Inbox}
        emptyTitle={
          hasFilters ? "No matching records" : "No coordinator applications yet"
        }
        emptyMessage={
          hasFilters
            ? "No coordinator applications match the selected filters."
            : "Submitted coordinator applications will appear here for review."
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
            "Application",
            "Applying as",
            "Designation",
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
                  Review application
                </Button>
                <p className="mt-1 line-clamp-2 max-w-64 text-xs text-muted-foreground">
                  {applicant?.id === row.applicant_user_id
                    ? `${applicant.name}: `
                    : ""}
                  {row.reason}
                </p>
              </TableCell>
              <TableCell>{workflowLabel(row.application_type)}</TableCell>
              <TableCell>{row.designation ?? "—"}</TableCell>
              <TableCell className="whitespace-nowrap">
                {formatDate(row.submitted_at)}
              </TableCell>
              <TableCell>
                <WorkflowStatus status={row.status} />
              </TableCell>
              <TableCell>
                <ActionMenu
                  name="coordinator application"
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
export function CoordinatorApplicationDetails({
  id,
  onClose,
}: {
  id: string
  onClose: () => void
}) {
  const currentUser = useCurrentUser()
  const access = usePermissions(),
    query = useApplication(id),
    mutation = useReviewApplication(),
    [showRequest, setShowRequest] = useState(false)
  const row = query.data,
    requestId = row?.organization_registration_request_id ?? ""
  const canReadRequest = access.can(
    ["organizations.requests.read_all", "organizations.requests.read_scoped"],
    "any"
  )
  const organizationRequest = useOrganizationRequest(
    canReadRequest ? requestId : ""
  )
  if (showRequest)
    return (
      <OrganizationRequestDetails
        key={requestId}
        id={requestId}
        onClose={() => setShowRequest(false)}
      />
    )
  return (
    <CatalogEditorSection
      title="Review coordinator application"
      description="Review the applicant and documents, then record your decision."
      icon={UserRoundCheck}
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
                <RelatedPerson id={row.applicant_user_id} />
                <WorkflowStatus status={row.status} />
              </div>
              <div className="space-y-1">
                <h2 className="text-base font-semibold">
                  {workflowLabel(row.application_type)}
                </h2>
                <div className="text-sm text-muted-foreground">
                  {row.application_type === "ADMINISTRATIVE_AREA" ? (
                    <LocationName id={row.administrative_area_id} />
                  ) : row.organization_id ? (
                    <OrganizationName id={row.organization_id} />
                  ) : (
                    (organizationRequest.data?.organization_name ??
                    "Organization / Institution registration request")
                  )}
                </div>
                <p className="text-xs text-muted-foreground">
                  Submitted {formatDate(row.submitted_at)}
                </p>
              </div>
              <p className="text-sm [overflow-wrap:anywhere] whitespace-pre-wrap">
                {row.reason}
              </p>
            </section>
            {row.applicant_user_id !== currentUser.data?.id ? (
              <ReviewActions
                key={row.id}
                compact
                heading="Application decision"
                positiveLabel="Approve application"
                status={row.status}
                prefix="coordinators.applications"
                pending={mutation.isPending}
                description={`Approving this application assigns the ${workflowLabel(row.application_type)} role and creates an active assignment for the target shown on this page.`}
                mutate={(action, comment) => {
                  if (action === "verify")
                    throw new Error("Invalid application action")
                  return mutation.mutateAsync({
                    id,
                    action,
                    comment: comment || undefined,
                  })
                }}
              />
            ) : (
              <p className="text-sm text-muted-foreground">
                Another reviewer must review your own application.
              </p>
            )}
            {requestId && (
              <section className="space-y-3 rounded-xl border bg-card p-5">
                <h2 className="text-base font-semibold">
                  Organization request
                </h2>
                <p className="text-sm text-muted-foreground">
                  {organizationRequest.data?.status === "APPROVED"
                    ? "The organization / institution request has been approved."
                    : canReadRequest
                      ? "Approve the organization / institution request before approving this application."
                      : "This application includes an organization / institution registration request."}
                </p>
                {canReadRequest && (
                  <>
                    <QueryState
                      error={organizationRequest.error}
                      retry={() => void organizationRequest.refetch()}
                    />
                    <Button
                      variant="outline"
                      onClick={() => setShowRequest(true)}
                    >
                  View Organization / Institution request
                    </Button>
                  </>
                )}
              </section>
            )}
            {(row.supporting_file_id || row.psea_certificate_file_id) && (
              <section className="space-y-4 rounded-xl border bg-card p-5">
                <h2 className="text-base font-semibold">Documents</h2>
                <div className="flex flex-wrap gap-2">
                  {row.supporting_file_id && (
                    <DocumentAction
                      metadataSurface="plain"
                      fileId={row.supporting_file_id}
                      path={`/api/v1/coordinator-applications/${encodeURIComponent(id)}/supporting-document-url`}
                      label="View supporting document"
                    />
                  )}
                  {row.psea_certificate_file_id && (
                    <DocumentAction
                      metadataSurface="plain"
                      fileId={row.psea_certificate_file_id}
                      path={`/api/v1/coordinator-applications/${encodeURIComponent(id)}/supporting-document-url?document_kind=psea`}
                      label="View PSEA certificate"
                    />
                  )}
                </div>
              </section>
            )}
            <Accordion className="rounded-xl border bg-card px-4">
              <AccordionItem value="application">
                <AccordionTrigger>Application details</AccordionTrigger>
                <AccordionContent>
                  <DetailFields
                    surface="plain"
                    fields={[
                      ["Designation", row.designation],
                      ["Experience", row.experience],
                    ]}
                  />
                </AccordionContent>
              </AccordionItem>
            </Accordion>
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
              collapsible
              title="Review history"
            />
          </div>
        )}
      </QueryState>
    </CatalogEditorSection>
  )
}
