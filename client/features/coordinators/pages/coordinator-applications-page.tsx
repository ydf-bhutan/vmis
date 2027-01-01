"use client"
import {
  StatusCards,
  useStatusCounts,
} from "@/features/management/components/status-cards"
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
import { StatusBadge } from "@/components/ui/status-badge"
import { CoordinatorDocumentPreview } from "@/features/coordinators/components/coordinator-document-preview"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import type { LocationSummary } from "@/features/locations/types"
import {
  applicationKeys,
  useApplications,
  useApplication,
  useReviewApplication,
  useReviewPseaCertificate,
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
  reviewLabel,
  workflowLabel,
} from "@/features/management/lib/workflow"
const statusOptions = [
  { value: "all", label: "Status" },
  ...reviewStatuses.map((value) => ({ value, label: reviewLabel(value) })),
]

export function CoordinatorApplicationsPage() {
  return (
    <PermissionGate permissions="coordinators.applications.read_all">
      <ApplicationList />
    </PermissionGate>
  )
}
function ApplicationList() {
  const [search, setSearch] = useState(""),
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
      review_status: status,
      application_type: type,
      organization_id: organization?.id,
      administrative_area_id: area?.id,
      page,
      page_size: 20,
      ...submittedRange(from, to),
    })
  const counts = useStatusCounts(
    applicationKeys.all,
    "/api/v1/admin/coordinator-applications/summary"
  )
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
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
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
      <StatusCards
        label="Applications by status"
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
        onRefresh={() => {
          void query.refetch()
          void counts.refetch()
        }}
        refreshing={query.isFetching || counts.isFetching}
        advanced={
          <>
            <UserChoice
              purpose="coordinator-applications"
              searchInDropdown
              label="Applicant"
              searchLabel="Search applicants"
              emptyLabel="All applicants"
              value={applicant}
              onChange={(next) => {
                setApplicant(next)
                setPage(1)
              }}
            />
            {type === "ORGANIZATION" && (
              <OrganizationChoice
                searchInDropdown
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
        primaryControl={
          <SearchField
            label="Search application reasons"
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
          status === "PENDING"
            ? "No records awaiting review"
            : hasFilters
              ? "No matching records"
              : "No coordinator applications yet"
        }
        emptyMessage={
          status === "PENDING"
            ? "Applications and PSEA certificates that match your filters will appear here."
            : hasFilters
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
            "Applicant",
            "Applying as",
            "Organization / Institution or Dzongkhag",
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
                <RelatedPerson id={row.applicant_user_id} people={row.people} />
              </TableCell>
              <TableCell>{workflowLabel(row.application_type)}</TableCell>
              <TableCell>
                {row.application_type === "ADMINISTRATIVE_AREA" ? (
                  <LocationName id={row.administrative_area_id} />
                ) : row.organization_id ? (
                  <OrganizationName id={row.organization_id} />
                ) : (
                  "Organization / Institution request"
                )}
              </TableCell>
              <TableCell className="whitespace-nowrap">
                {formatDate(row.submitted_at)}
              </TableCell>
              <TableCell>
                {row.status === "APPROVED" && row.psea_status === "PENDING" ? (
                  <StatusBadge>Awaiting PSEA review</StatusBadge>
                ) : (
                  <WorkflowStatus
                    status={
                      row.status === "APPROVED"
                        ? (row.psea_status ?? "PENDING")
                        : row.status
                    }
                  />
                )}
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
    certificateMutation = useReviewPseaCertificate(),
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
      wide
      title="Review coordinator application"
      description="Review the applicant and documents, then record your decision."
      icon={UserRoundCheck}
      onClose={onClose}
      pending={mutation.isPending || certificateMutation.isPending}
    >
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
      >
        {row && (
          <div className="grid min-w-0 items-start gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(360px,1fr)]">
            <section aria-label="Application documents" className="min-w-0">
              <CoordinatorDocumentPreview
                key={row.psea_version}
                id={id}
                supportingFileId={row.supporting_file_id}
                pseaFileId={row.psea_certificate_file_id}
                initialKind={
                  row.psea_status === "PENDING" && row.status === "APPROVED"
                    ? "psea"
                    : "supporting"
                }
                version={row.updated_at}
              />
            </section>
            <div className="min-w-0 space-y-6">
              <section className="space-y-4 rounded-xl border bg-card p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <RelatedPerson
                    id={row.applicant_user_id}
                    people={row.people}
                  />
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
              {["PENDING", "REVISION_REQUIRED"].includes(row.status) &&
                currentUser.data &&
                (row.applicant_user_id !== currentUser.data.id ? (
                  <ReviewActions
                    key={row.id}
                    compact
                    heading="Application decision"
                    positiveLabel="Approve application"
                    status={row.status}
                    prefix="coordinators.applications"
                    pending={mutation.isPending}
                    description="Approval reserves the assignment. Management access requires a separate PSEA certificate approval."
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
                ))}
              {row.status === "APPROVED" &&
                (row.psea_status === "PENDING" &&
                currentUser.data &&
                row.applicant_user_id !== currentUser.data.id ? (
                  <ReviewActions
                    key={row.psea_version}
                    compact
                    heading="PSEA certificate decision"
                    positiveLabel="Approve certificate"
                    prefix="coordinators.applications"
                    status={row.psea_status}
                    pending={certificateMutation.isPending}
                    description="Approve only after checking the submitted certificate. Approval unlocks management access for this assignment."
                    mutate={(action, comment) => {
                      if (action === "verify")
                        throw new Error("Invalid certificate decision")
                      return certificateMutation.mutateAsync({
                        id,
                        action,
                        comment: comment || undefined,
                        version: row.psea_version,
                      })
                    }}
                  />
                ) : (
                  <section className="space-y-3 rounded-xl border bg-card p-5">
                    <div className="flex flex-wrap justify-between gap-2">
                      <h2 className="text-base font-semibold">
                        PSEA certificate
                      </h2>
                      {row.psea_status && (
                        <WorkflowStatus status={row.psea_status} />
                      )}
                    </div>
                    {!row.psea_status && (
                      <p className="text-sm text-muted-foreground">
                        Awaiting applicant submission.
                      </p>
                    )}
                    {row.psea_review_comment && (
                      <p className="text-sm break-words whitespace-pre-wrap">
                        {row.psea_review_comment}
                      </p>
                    )}
                  </section>
                ))}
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
              <Accordion className="rounded-xl border bg-card px-4">
                <AccordionItem value="application">
                  <AccordionTrigger>Application details</AccordionTrigger>
                  <AccordionContent>
                    <DetailFields
                      surface="plain"
                      fields={[
                        ["Designation", row.designation],
                        ...(row.application_type === "ORGANIZATION"
                          ? [
                              [
                                "Organization / Institution affiliation",
                                row.organization_affiliation_confirmed
                                  ? "Confirmed by applicant"
                                  : "Not indicated",
                              ] as [string, string],
                            ]
                          : []),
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
          </div>
        )}
      </QueryState>
    </CatalogEditorSection>
  )
}
