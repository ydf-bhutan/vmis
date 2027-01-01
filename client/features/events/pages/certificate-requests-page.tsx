"use client"
import {
  StatusCards,
  useStatusCounts,
} from "@/features/management/components/status-cards"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Award, ChevronDown, ClipboardList } from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { StatusBadge } from "@/components/ui/status-badge"
import { Separator } from "@/components/ui/separator"
import {
  certificateRequestKeys,
  certificateRequestLabels,
  decideCertificateRequest,
  getCertificateRequestReview,
  listCertificateRequests,
  type CertificateRequestStatus,
  type CertificateReviewAction,
} from "@/features/events/api/certificate-requests-api"
import { formatEventDate } from "@/features/events/lib/event-time"
import {
  Choice,
  DetailFields,
  FilterBar,
  ManagementPage,
  ManagementPagination,
  QueryState,
  RecordsTable,
  ReviewConfirmation,
  TableCell,
  TableRow,
} from "@/features/management/components/workflow-ui"
import { formatDate } from "@/features/management/lib/workflow"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"

const path = "/dashboard/certificate-requests"
const statuses = Object.keys(
  certificateRequestLabels
) as CertificateRequestStatus[]

const statusOptions = [
  { value: "all", label: "All statuses" },
  ...statuses.map((value) => ({
    value,
    label: certificateRequestLabels[value],
  })),
]

export function CertificateRequestsPage({ id }: { id?: string }) {
  const actor = useCurrentUser().data?.id
  return (
    <PermissionGate permissions="certificates.review_events">
      {actor &&
        (id ? (
          <CertificateReview key={id} id={id} actor={actor} />
        ) : (
          <CertificateQueue actor={actor} />
        ))}
    </PermissionGate>
  )
}

function CertificateQueue({ actor }: { actor: string }) {
  const [status, setStatus] = useState<CertificateRequestStatus | "all">(
    "PENDING"
  )
  const [page, setPage] = useState(1)
  const query = useQuery({
    queryKey: [...certificateRequestKeys.actor(actor), "queue", status, page],
    queryFn: ({ signal }) => listCertificateRequests(status, page, signal),
  })
  const counts = useStatusCounts(
    certificateRequestKeys.actor(actor),
    "/api/v1/events/certificate-requests/summary"
  )
  function chooseStatus(value: string) {
    setStatus(value as CertificateRequestStatus | "all")
    setPage(1)
  }
  return (
    <ManagementPage
      title="Certificate Requests"
      description="Review requests to award certificates for completed events."
    >
      <StatusCards
        label="Requests by status"
        className="mb-6"
        counts={counts}
        statuses={["PENDING", "FAILED", "ISSUED", "REJECTED"]}
        options={statusOptions}
        value={status}
        cleared="all"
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
            ? "No requests awaiting review"
            : "No matching requests"
        }
        emptyMessage={
          status === "PENDING"
            ? "New event certificate requests will appear here."
            : "Choose another status to see more requests."
        }
      >
        <RecordsTable
          headers={[
            "Event",
            "Started by",
            "Started",
            "Recipients",
            "Status",
            "Actions",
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
          {query.data?.data.map((request) => (
            <TableRow key={request.id}>
              <TableCell className="max-w-96 min-w-48 font-medium wrap-anywhere whitespace-normal">
                {request.event_title}
              </TableCell>
              <TableCell>
                {request.requester_name}
                {request.issued_directly && (
                  <p className="text-xs text-muted-foreground">
                    Direct issuance
                  </p>
                )}
              </TableCell>
              <TableCell>{formatDate(request.requested_at)}</TableCell>
              <TableCell>{request.requested_recipient_count}</TableCell>
              <TableCell>
                <StatusBadge>
                  {certificateRequestLabels[request.status]}
                </StatusBadge>
              </TableCell>
              <TableCell>
                <Button
                  variant="outline"
                  size="sm"
                  aria-label={`${request.status === "PENDING" ? "Review" : "View"} certificate request for ${request.event_title}`}
                  nativeButton={false}
                  render={<Link href={`${path}/${request.id}`} />}
                >
                  {request.status === "PENDING" ? "Review" : "View"}
                </Button>
              </TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
    </ManagementPage>
  )
}

type Confirmation =
  | { type: "approve"; version: string; count: number }
  | { type: "reject" }
  | { type: "retry" }

function CertificateReview({ id, actor }: { id: string; actor: string }) {
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null)
  const [needsReload, setNeedsReload] = useState(false)
  const queryClient = useQueryClient()
  const access = usePermissions()
  const query = useQuery({
    queryKey: [...certificateRequestKeys.actor(actor), "review", id],
    queryFn: ({ signal }) => getCertificateRequestReview(id, signal),
    refetchOnWindowFocus: false,
    refetchInterval: (query) =>
      query.state.data?.status === "ISSUING" ? 5000 : false,
  })
  const mutation = useMutation({
    mutationFn: (action: CertificateReviewAction) =>
      decideCertificateRequest(id, action),
    onError: (error, action) => {
      if (
        action.type === "approve" &&
        error instanceof ApiError &&
        error.status === 409
      ) {
        setNeedsReload(true)
      }
    },
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({
        queryKey: certificateRequestKeys.actor(actor),
      })
      toast.success(certificateRequestLabels[result.status])
    },
  })
  async function reloadReview() {
    const result = await query.refetch()
    if (result.isSuccess) setNeedsReload(false)
  }
  const request = query.data
  const canApprove = Boolean(
    request?.recipient_version &&
    request.eligible_recipient_count &&
    !needsReload &&
    !query.isFetching
  )
  const detailCount =
    request?.eligible_recipient_count ?? request?.approved_recipient_count

  return (
    <main className="mx-auto w-full max-w-[900px] space-y-5 p-5 sm:p-7 lg:p-8">
      <Button
        variant="outline"
        nativeButton={false}
        render={<Link href={path} />}
      >
        <ArrowLeft /> Back to certificate requests
      </Button>
      <div>
        <PageTitle icon={Award}>Event Certificate Request</PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Review the event and its eligible recipients.
        </p>
      </div>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void reloadReview()}
        empty={false}
      >
        {request && (
          <div className="space-y-5">
            <section
              aria-labelledby="certificate-event-title"
              className="min-w-0 space-y-3"
            >
              <h2
                id="certificate-event-title"
                className="font-semibold wrap-anywhere"
              >
                {request.event_title}
              </h2>
              <DetailFields
                surface="plain"
                fields={[
                  ["Event type", request.event_type],
                  [
                    "Starts",
                    formatEventDate(
                      request.event_start_at,
                      request.timezone_name
                    ),
                  ],
                  [
                    "Ends",
                    formatEventDate(
                      request.event_end_at,
                      request.timezone_name
                    ),
                  ],
                  [
                    request.issued_directly ? "Authorized by" : "Requested by",
                    request.requester_name,
                  ],
                  [
                    request.issued_directly ? "Authorized on" : "Submitted",
                    formatDate(request.requested_at),
                  ],
                  [
                    request.issued_directly
                      ? "Recipients"
                      : "Recipients at request",
                    request.requested_recipient_count,
                  ],
                ]}
              />
              {access.can("events.read") && (
                <Button
                  variant="outline"
                  nativeButton={false}
                  render={
                    <Link href={`/dashboard/events/${request.event_id}`} />
                  }
                >
                  View event
                </Button>
              )}
            </section>
            <Separator />
            <section
              aria-labelledby="certificate-decision-title"
              className="min-w-0 space-y-4"
            >
              <h2 id="certificate-decision-title" className="font-semibold">
                {request.issued_directly
                  ? "Direct issuance"
                  : "Request and decision"}
              </h2>
              <div className="space-y-2">
                <p className="text-sm font-medium">
                  {request.issued_directly
                    ? "Reason for issuing"
                    : "Request rationale"}
                </p>
                <p className="text-sm wrap-anywhere whitespace-pre-wrap">
                  {request.rationale}
                </p>
              </div>
              <DetailFields
                surface="plain"
                fields={[
                  [
                    "Status",
                    <StatusBadge key="status">
                      {certificateRequestLabels[request.status]}
                    </StatusBadge>,
                  ],
                  ...(detailCount != null
                    ? [
                        [
                          request.status === "PENDING"
                            ? "Eligible recipients"
                            : "Approved recipients",
                          detailCount,
                        ] as [string, number],
                      ]
                    : []),
                  ...(request.legacy_certificate_count
                    ? [
                        [
                          "Previously issued certificates",
                          request.legacy_certificate_count,
                        ] as [string, number],
                      ]
                    : []),
                  ...(request.decided_at
                    ? [
                        [
                          "Decided",
                          `${formatDate(request.decided_at)} by ${request.reviewer_name}`,
                        ] as [string, string],
                      ]
                    : []),
                  ...(request.issued_recipient_count !== null
                    ? [
                        [
                          "Issued certificates",
                          request.issued_recipient_count,
                        ] as [string, number],
                      ]
                    : []),
                ]}
              />
              {request.rejection_reason && (
                <div className="space-y-2">
                  <p className="text-sm font-medium">Rejection reason</p>
                  <p className="text-sm wrap-anywhere whitespace-pre-wrap">
                    {request.rejection_reason}
                  </p>
                </div>
              )}
              {needsReload && (
                <Alert>
                  <AlertDescription>
                    Reload the request and review the current recipient count
                    before approving.
                  </AlertDescription>
                </Alert>
              )}
              {request.status === "PENDING" && (
                <div className="flex flex-wrap items-center gap-2">
                  {needsReload && (
                    <Button
                      variant="outline"
                      disabled={query.isFetching}
                      onClick={() => void reloadReview()}
                    >
                      Reload request
                    </Button>
                  )}
                  <DropdownMenu>
                    <DropdownMenuTrigger render={<Button variant="outline" />}>
                      Other actions
                      <ChevronDown aria-hidden="true" />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuItem
                        variant="destructive"
                        onClick={() => setConfirmation({ type: "reject" })}
                      >
                        Reject
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                  <Button
                    disabled={!canApprove}
                    onClick={() => {
                      if (
                        request.recipient_version &&
                        request.eligible_recipient_count
                      ) {
                        setConfirmation({
                          type: "approve",
                          version: request.recipient_version,
                          count: request.eligible_recipient_count,
                        })
                      }
                    }}
                  >
                    Approve and issue
                  </Button>
                </div>
              )}
              {request.status === "PENDING" &&
                !request.eligible_recipient_count && (
                  <p className="text-sm text-muted-foreground">
                    Approval requires a completed event with eligible
                    recipients.
                  </p>
                )}
              {request.status === "FAILED" && (
                <Button onClick={() => setConfirmation({ type: "retry" })}>
                  Retry issuance
                </Button>
              )}
            </section>
          </div>
        )}
      </QueryState>
      {confirmation && (
        <ReviewConfirmation
          title={
            confirmation.type === "approve"
              ? "Approve and issue"
              : confirmation.type === "reject"
                ? "Reject certificate request"
                : "Retry issuance"
          }
          description={
            confirmation.type === "approve"
              ? `Authorize certificates for ${confirmation.count} eligible recipient(s).`
              : confirmation.type === "reject"
                ? "The coordinator will receive your reason and can submit a new request."
                : "Resume generation for recipients still awaiting a certificate."
          }
          confirmLabel={
            confirmation.type === "approve"
              ? "Approve and issue"
              : confirmation.type === "reject"
                ? "Reject"
                : "Retry issuance"
          }
          withComment={confirmation.type === "reject"}
          reasonRequired={confirmation.type === "reject"}
          destructive={confirmation.type === "reject"}
          confirmDisabled={confirmation.type === "approve" && needsReload}
          pending={mutation.isPending}
          onCancel={() => setConfirmation(null)}
          onConfirm={(reason) =>
            mutation.mutateAsync(
              confirmation.type === "approve"
                ? { type: "approve", recipient_version: confirmation.version }
                : confirmation.type === "reject"
                  ? { type: "reject", reason }
                  : { type: "retry" }
            )
          }
        />
      )}
    </main>
  )
}
