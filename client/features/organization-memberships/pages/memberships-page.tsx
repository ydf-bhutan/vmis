"use client"
import { UsersRound } from "lucide-react"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useRegistrationDirectory } from "@/features/registration/hooks/use-registration-directory"
import { useMemberships, useReviewMembership } from "../hooks/use-memberships"
import type { Membership } from "../types/membership"
import {
  ManagementPage,
  FilterBar,
  ManagementPagination as DataTablePagination,
  Choice,
  QueryState,
  RecordsTable,
  TableRow,
  TableCell,
  WorkflowStatus,
  ActionMenu,
  RecordPage,
  DetailFields,
  RelatedVolunteer,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import {
  OrganizationChoice,
  OrganizationName,
} from "@/features/management/components/management-selectors"
import { formatDate, workflowLabel } from "@/features/management/lib/workflow"
export function MembershipsPage() {
  return (
    <PermissionGate permissions="organizations.memberships.read_scoped">
      <MembershipPolicy />
    </PermissionGate>
  )
}
function MembershipPolicy() {
  const directory = useRegistrationDirectory()
  return (
    <QueryState
      loading={directory.isPending}
      error={directory.error}
      retry={() => void directory.refetch()}
    >
      {directory.data?.policies.membership_requires_verification ? (
        <MembershipList />
      ) : (
        <ManagementPage
          title="Membership Requests"
          description="Organization membership verification"
        >
          <p className="text-sm text-muted-foreground">
            Membership verification is disabled by the current onboarding
            policy.
          </p>
        </ManagementPage>
      )}
    </QueryState>
  )
}
function MembershipList() {
  const access = usePermissions(),
    [status, setStatus] = useState("PENDING"),
    [organization, setOrganization] = useState<{
      id: string
      name: string
    } | null>(null),
    [page, setPage] = useState(1),
    [selected, setSelected] = useState<Membership | null>(null)
  const query = useMemberships({
    status,
    organization_id: organization?.id,
    page,
    page_size: 20,
  })
  const current =
    query.data?.data.find((row) => row.id === selected?.id) ?? selected
  if (current)
    return (
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
        <MembershipDetails
          membership={current}
          onClose={() => setSelected(null)}
        />
      </main>
    )
  const hasFilters = Boolean(
    [status, organization?.id].filter(Boolean).length || page > 1
  )
  return (
    <ManagementPage
      title="Membership Requests"
      description="Review and confirm volunteers' organization memberships."
    >
      <FilterBar
        activeCount={[status, organization?.id].filter(Boolean).length}
        onClear={() => {
          setStatus("PENDING")
          setOrganization(null)
          setPage(1)
        }}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        total={query.data?.meta.total_items}
        noun="memberships"
        advanced={
          access.can([
            "organizations.memberships.manage",
            "organizations.read",
          ]) ? (
            <OrganizationChoice
              value={organization}
              onChange={(next) => {
                setOrganization(next)
                setPage(1)
              }}
            />
          ) : undefined
        }
      >
        <Choice
          label="Status"
          value={status}
          onChange={(next) => {
            setStatus(next)
            setPage(1)
          }}
          options={["PENDING", "ACTIVE", "INACTIVE", "LEFT", "REMOVED"].map(
            (value) => ({ value, label: workflowLabel(value) })
          )}
        />
      </FilterBar>
      <QueryState
        emptyIcon={UsersRound}
        emptyTitle={
          hasFilters ? "No matching records" : "No membership requests yet"
        }
        emptyMessage={
          hasFilters
            ? "No membership requests match the selected filters."
            : "Membership requests will appear here for review."
        }
        emptyAction={
          hasFilters ? (
            <Button
              variant="outline"
              onClick={() => {
                setStatus("PENDING")
                setOrganization(null)
                setPage(1)
              }}
            >
              Clear filters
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
            "Membership",
            "Organization",
            "Primary",
            "Submitted / joined",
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
                <Button variant="link" onClick={() => setSelected(row)}>
                  Review membership
                </Button>
                <p className="mt-1 text-xs text-muted-foreground">
                  Reference {row.id.slice(0, 8).toUpperCase()}
                </p>
              </TableCell>
              <TableCell>
                {organization?.id === row.organization_id
                  ? organization.name
                  : "View in details"}
              </TableCell>
              <TableCell>{row.is_primary ? "Yes" : "No"}</TableCell>
              <TableCell className="whitespace-nowrap">
                {formatDate(row.joined_at ?? row.created_at)}
              </TableCell>
              <TableCell>
                <WorkflowStatus status={row.status} />
              </TableCell>
              <TableCell>
                <ActionMenu
                  name="membership"
                  actions={[{ label: "Review", run: () => setSelected(row) }]}
                />
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
    </ManagementPage>
  )
}
function MembershipDetails({
  membership: row,
  onClose,
}: {
  membership: Membership
  onClose: () => void
}) {
  const currentUser = useCurrentUser()
  const access = usePermissions(),
    mutation = useReviewMembership(),
    [action, setAction] = useState<"approve" | "reject" | null>(null)
  return (
    <RecordPage
      title="Organization Membership"
      description="Review the Volunteer and organization affiliation."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <div className="space-y-5">
        <DetailFields
          fields={[
            [
              "Volunteer",
              <RelatedVolunteer
                key="volunteer"
                id={row.user_id}
                mode={
                  access.can("volunteers.read_all") ? "admin" : "coordinator"
                }
              />,
            ],
            [
              "Organization",
              <OrganizationName key="organization" id={row.organization_id} />,
            ],
            ["Membership type", workflowLabel(row.membership_type)],
            ["Status", <WorkflowStatus key="status" status={row.status} />],
            ["Primary", row.is_primary ? "Yes" : "No"],
            ["Created", formatDate(row.created_at)],
            ["Joined", formatDate(row.joined_at)],
            ["Left", formatDate(row.left_at)],
          ]}
        />
        {row.user_id !== currentUser.data?.id && row.status === "PENDING" &&
          access.can("organizations.memberships.review") && (
            <div className="flex gap-2">
              <Button
                disabled={mutation.isPending}
                onClick={() => setAction("approve")}
              >
                Approve
              </Button>
              <Button
                variant="destructive"
                disabled={mutation.isPending}
                onClick={() => setAction("reject")}
              >
                Reject
              </Button>
            </div>
          )}
        {action && (
          <ReviewConfirmation
            withComment={action === "reject"}
            title={
              action === "approve" ? "Approve Membership" : "Reject Membership"
            }
            description={
              action === "approve"
                ? "Activate this Volunteer organization membership?"
                : "Explain why this membership cannot be accepted. The record is retained."
            }
            confirmLabel={
              action === "approve" ? "Approve Membership" : "Reject Membership"
            }
            reasonRequired={action === "reject"}
            destructive={action === "reject"}
            pending={mutation.isPending}
            onConfirm={async (comment) => {
              await mutation.mutateAsync({ id: row.id, action, comment })
              onClose()
            }}
            onCancel={() => setAction(null)}
          />
        )}
      </div>
    </RecordPage>
  )
}
