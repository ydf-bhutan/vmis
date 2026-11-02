"use client"
import { ShieldCheck } from "lucide-react"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  useConsents,
  useConsent,
  useReviewConsent,
} from "../hooks/use-volunteer-consents"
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
  RelatedVolunteer,
  WorkflowHistory,
  DocumentAction,
  ReviewActions,
  SubmittedDates,
  submittedRange,
} from "@/features/management/components/workflow-ui"
import {
  OrganizationChoice,
  OrganizationName,
} from "@/features/management/components/management-selectors"
import {
  formatDate,
  workflowLabel,
  type ConsentMode,
} from "@/features/management/lib/workflow"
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
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
        <ConsentDetails
          mode={mode}
          id={selected}
          onClose={() => setSelected("")}
        />
      </main>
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
          ? "Review signed parent or guardian consent and help volunteers get ready to participate."
          : "Review signed consent for volunteers in your assigned organizations."
      }
    >
      <FilterBar
        activeCount={
          [search.trim(), status, organization?.id, from, to].filter(Boolean)
            .length
        }
        onClear={clear}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        total={query.data?.meta.total_items}
        noun="consent forms"
        advanced={
          <>
            {mode === "admin" && access.can("organizations.read") && (
              <OrganizationChoice
                value={organization}
                onChange={(next) => {
                  setOrganization(next)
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
          label="Search Volunteers"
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
            ...["PENDING", "REVISION_REQUIRED", "VERIFIED", "REJECTED"].map(
              (value) => ({
                value,
                label:
                  value === "PENDING"
                    ? "Pending Verification"
                    : workflowLabel(value),
              })
            ),
          ]}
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
            "Organization",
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
                <Button variant="link" onClick={() => setSelected(row.id)}>
                  Review volunteer consent
                </Button>
                <p className="mt-1 text-xs text-muted-foreground">
                  Reference {row.id.slice(0, 8).toUpperCase()}
                </p>
              </TableCell>
              <TableCell>
                {row.organization_id
                  ? organization?.id === row.organization_id
                    ? organization.name
                    : "View in details"
                  : "Independent volunteer"}
              </TableCell>
              <TableCell className="whitespace-nowrap">
                {formatDate(row.submitted_at)}
              </TableCell>
              <TableCell>
                <WorkflowStatus status={row.status} />
              </TableCell>
              <TableCell>
                <ActionMenu
                  name="volunteer consent"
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
function ConsentDetails({
  mode,
  id,
  onClose,
}: {
  mode: ConsentMode
  id: string
  onClose: () => void
}) {
  const currentUser = useCurrentUser()
  const access = usePermissions(),
    query = useConsent(mode, id),
    mutation = useReviewConsent(),
    row = query.data
  const canUseReview = access.can(
    ["volunteers.consents.admin_override", "volunteers.consents.read_scoped"],
    "any"
  )
  return (
    <RecordPage
      title="Parent / Guardian Consent"
      description="Review Volunteer information, the signed document, and previous reviews."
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
                  "Volunteer",
                  <RelatedVolunteer
                    key="volunteer"
                    mode={mode}
                    id={row.volunteer_user_id}
                  />,
                ],
                [
                  "Organization",
                  <OrganizationName
                    key="organization"
                    id={row.organization_id}
                  />,
                ],
                ["Parent / guardian", row.guardian_name],
                ["Relationship", row.guardian_relationship],
                ["Phone", row.guardian_phone],
                ["Email", row.guardian_email],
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
              fileId={row.document_file_id}
              path={`/api/v1/${mode}/volunteer-consents/${encodeURIComponent(id)}/document-url`}
              label="View Signed Consent Document"
            />
            <WorkflowHistory actions={row.actions} />
            {canUseReview &&
            currentUser.data &&
            row.volunteer_user_id !== currentUser.data.id ? (
              <ReviewActions
                status={row.status}
                prefix="volunteers.consents"
                positive="verify"
                pending={mutation.isPending}
                description="Confirm that you have reviewed the submitted parent or guardian consent document."
                mutate={(action, comment) => {
                  if (action === "approve")
                    throw new Error("Invalid consent action")
                  return mutation.mutateAsync({
                    mode,
                    id,
                    action,
                    comment: comment || undefined,
                  })
                }}
              />
            ) : (
              <p className="text-sm text-muted-foreground">
                {currentUser.data?.id === row.volunteer_user_id
                  ? "You cannot review your own consent submission. Another authorized reviewer must review it."
                  : "Your consent access is read-only."}
              </p>
            )}
          </div>
        )}
      </QueryState>
    </RecordPage>
  )
}
