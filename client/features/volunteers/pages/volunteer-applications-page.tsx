"use client"
import {
  StatusCards,
  useStatusCounts,
} from "@/features/management/components/status-cards"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ChevronDown, ClipboardList } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { ProfileField } from "@/components/profile-section"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import {
  Choice,
  FilterBar,
  ManagementPage,
  ManagementPagination,
  QueryState,
  RecordsTable,
  ReviewConfirmation,
  TableCell,
  TableRow,
  WorkflowStatus,
} from "@/features/management/components/workflow-ui"
import {
  formatDate,
  reviewLabel,
  workflowLabel,
} from "@/features/management/lib/workflow"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import type { OnboardingStatus } from "@/features/registration/types/api"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"

const path = "/dashboard/volunteer-applications"
const api = "/api/v1/admin/volunteer-applications"
const statuses = ["PENDING", "APPROVED", "REJECTED"] as const
const statusOptions = statuses.map((value) => ({
  value,
  label: reviewLabel(value),
}))
type Status = (typeof statuses)[number]
type Decision = Exclude<Status, "PENDING">
type Application = {
  id: string
  user_id: string
  name: string
  email: string
  status: Status
  submitted_at: string
}
type Detail = Application & {
  account_role: string | null
  eligibility: OnboardingStatus["volunteer"] & {
    account_active: boolean
    email_verified: boolean
    age: number | null
  }
  profile_updated_at: string | null
  reviewed_at: string | null
  review_comment: string | null
}

export function VolunteerApplicationsPage({ id }: { id?: string }) {
  return (
    <PermissionGate permissions="volunteers.applications_review">
      {id ? <ApplicationReview key={id} id={id} /> : <ApplicationQueue />}
    </PermissionGate>
  )
}

function ApplicationQueue() {
  const actor = useCurrentUser().data?.id
  const [status, setStatus] = useState<Status>("PENDING")
  const [page, setPage] = useState(1)
  const pageSize = 20
  const query = useQuery({
    queryKey: ["volunteer-applications", actor, "queue", status, page],
    enabled: Boolean(actor),
    queryFn: ({ signal }) =>
      request<PaginatedApiResponse<Application>>(
        `${api}?status=${status}&page=${page}&page_size=${pageSize}`,
        { signal }
      ),
  })
  const counts = useStatusCounts(
    ["volunteer-applications", actor, "queue"],
    `${api}/summary`
  )
  function chooseStatus(value: string) {
    const selected = statuses.find((option) => option === value)
    if (selected) {
      setStatus(selected)
      setPage(1)
    }
  }
  const total = query.data?.meta.total_items ?? 0
  return (
    <ManagementPage
      title="Volunteer Applications"
      description="Review applications for the Volunteer role."
    >
      <StatusCards
        label="Applications by status"
        className="mb-6"
        counts={counts}
        statuses={statuses}
        options={statusOptions}
        value={status}
        cleared="PENDING"
        onChange={chooseStatus}
      />
      <FilterBar
        onClear={() => {
          setStatus("PENDING")
          setPage(1)
        }}
        onRefresh={() => {
          void query.refetch()
          void counts.refetch()
        }}
        refreshing={query.isFetching || counts.isFetching}
      >
        <Choice
          label="Status"
          value={status}
          onChange={chooseStatus}
          options={statusOptions}
        />
      </FilterBar>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!query.data?.data.length && page === 1}
        emptyIcon={ClipboardList}
        emptyTitle={
          status === "PENDING"
            ? "No applications awaiting review"
            : "No matching applications"
        }
        emptyMessage={
          status === "PENDING"
            ? "New applications will appear here."
            : "Choose another status to see more applications."
        }
      >
        <RecordsTable
          headers={["Applicant", "Submitted", "Status", "Actions"]}
          footer={
            <ManagementPagination
              page={page}
              pageSize={pageSize}
              totalItems={total}
              onPageChange={setPage}
            />
          }
        >
          {query.data?.data.map((row) => (
            <TableRow key={row.id}>
              <TableCell>
                <p className="font-medium">{row.name}</p>
                <p className="text-sm text-muted-foreground">{row.email}</p>
              </TableCell>
              <TableCell>{formatDate(row.submitted_at)}</TableCell>
              <TableCell>
                <WorkflowStatus status={row.status} />
              </TableCell>
              <TableCell>
                <Button
                  variant="outline"
                  size="sm"
                  nativeButton={false}
                  render={<Link href={`${path}/${row.id}`} />}
                >
                  View application
                </Button>
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
    </ManagementPage>
  )
}

function ApplicationReview({ id }: { id: string }) {
  const router = useRouter()
  const actor = useCurrentUser().data?.id
  const cache = useQueryClient()
  const [confirmation, setConfirmation] = useState<{
    decision: Decision
    profileUpdatedAt: string | null
  } | null>(null)
  const url = `${api}/${encodeURIComponent(id)}`
  const queryKey = ["volunteer-applications", actor, id]
  const query = useQuery({
    queryKey,
    enabled: Boolean(actor),
    queryFn: async ({ signal }) =>
      (await request<ApiResponse<Detail>>(url, { signal })).data,
  })
  const app = query.data
  const mutation = useMutation({
    mutationFn: async ({
      decision,
      profileUpdatedAt,
      comment,
    }: NonNullable<typeof confirmation> & { comment: string }) =>
      (
        await request<ApiResponse<Detail>>(`${url}/decision`, {
          method: "POST",
          body: JSON.stringify({
            status: decision,
            expected_profile_updated_at: profileUpdatedAt,
            comment,
          }),
        })
      ).data,
    onSuccess: (updated) => {
      cache.setQueryData(queryKey, updated)
      void cache.invalidateQueries({
        queryKey: ["volunteer-applications", actor, "queue"],
      })
      toast.success(
        updated.status === "APPROVED"
          ? "Volunteer application approved."
          : "Volunteer application rejected."
      )
    },
  })
  const label =
    confirmation?.decision === "REJECTED"
      ? "Reject application"
      : "Approve application"

  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
      <CatalogEditorSection
        title="Volunteer Application"
        description="Review the applicant’s information and record a decision."
        icon={ClipboardList}
        onClose={() => router.push(path)}
      >
        <QueryState
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
        >
          {app && (
            <div className="space-y-6">
              <WorkflowStatus status={app.status} />
              <dl className="grid gap-5 sm:grid-cols-2">
                <ProfileField label="Applicant" value={app.name} />
                <ProfileField label="Email" value={app.email} />
                <ProfileField
                  label="Current role"
                  value={
                    app.account_role
                      ? workflowLabel(app.account_role)
                      : "Unassigned"
                  }
                />
                <ProfileField
                  label="Submitted"
                  value={formatDate(app.submitted_at)}
                />
                <ProfileField
                  label="Account"
                  value={
                    app.eligibility.account_active &&
                    app.eligibility.email_verified
                      ? "Active and verified"
                      : "Inactive or unverified"
                  }
                />
                <ProfileField
                  label="Personal details"
                  value={
                    app.eligibility.profile_complete ? "Complete" : "Incomplete"
                  }
                />
                <ProfileField
                  label="Organization / Institution affiliation"
                  value={
                    app.eligibility.organization_membership_status
                      ? workflowLabel(
                          app.eligibility.organization_membership_status
                        )
                      : "None on file"
                  }
                />
                <ProfileField
                  label="Guardian consent"
                  value={
                    app.eligibility.consent_status
                      ? reviewLabel(app.eligibility.consent_status)
                      : app.eligibility.consent_required
                        ? "Required"
                        : "None on file"
                  }
                />
                {app.reviewed_at && (
                  <ProfileField
                    label="Reviewed"
                    value={formatDate(app.reviewed_at)}
                  />
                )}
              </dl>
              {app.review_comment && (
                <div>
                  <h2 className="text-sm font-medium">Review comment</h2>
                  <p className="mt-1 text-sm break-words whitespace-pre-wrap">
                    {app.review_comment}
                  </p>
                </div>
              )}
              {app.status === "PENDING" && actor !== app.user_id && (
                <div className="flex flex-wrap justify-end gap-2 border-t pt-5">
                  <DropdownMenu>
                    <DropdownMenuTrigger render={<Button variant="outline" />}>
                      Other actions <ChevronDown aria-hidden="true" />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuItem
                        variant="destructive"
                        onClick={() =>
                          setConfirmation({
                            decision: "REJECTED",
                            profileUpdatedAt: app.profile_updated_at,
                          })
                        }
                      >
                        Reject application
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                  <Button
                    disabled={
                      !app.eligibility.profile_complete ||
                      !app.eligibility.account_active ||
                      !app.eligibility.email_verified
                    }
                    onClick={() =>
                      setConfirmation({
                        decision: "APPROVED",
                        profileUpdatedAt: app.profile_updated_at,
                      })
                    }
                  >
                    Approve application
                  </Button>
                </div>
              )}
            </div>
          )}
        </QueryState>
      </CatalogEditorSection>
      {confirmation && (
        <ReviewConfirmation
          title={label}
          description={
            confirmation.decision === "REJECTED"
              ? "The applicant will see your reason and can apply again."
              : "Approve this person for volunteer participation. Active coordinators keep their coordinator role."
          }
          confirmLabel={label}
          reasonRequired={confirmation.decision === "REJECTED"}
          destructive={confirmation.decision === "REJECTED"}
          pending={mutation.isPending}
          onCancel={() => setConfirmation(null)}
          onConfirm={(comment) =>
            mutation.mutateAsync({ ...confirmation, comment })
          }
        />
      )}
    </main>
  )
}
