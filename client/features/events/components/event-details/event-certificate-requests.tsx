"use client"

import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import {
  certificateRequestKeys,
  certificateRequestLabels,
  getEventCertificateRequests,
  submitEventCertificateRequest,
  type CertificateRequest,
} from "@/features/events/api/certificate-requests-api"
import { IssuedCertificatesTable } from "@/features/events/components/issued-certificates-table"
import { ReviewConfirmation } from "@/features/management/components/workflow-ui"
import { formatDate } from "@/features/management/lib/workflow"
import { ApiError } from "@/lib/api/http"

function RequestOutcome({ request }: { request: CertificateRequest }) {
  return (
    <div className="space-y-2 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge>{certificateRequestLabels[request.status]}</StatusBadge>
        <span className="text-muted-foreground">
          Requested {formatDate(request.requested_at)}
        </span>
      </div>
      <p className="wrap-anywhere whitespace-pre-wrap">{request.rationale}</p>
      {request.decided_at && (
        <p className="text-muted-foreground">
          Reviewed {formatDate(request.decided_at)} by {request.reviewer_name}
        </p>
      )}
      {request.rejection_reason && (
        <p className="wrap-anywhere whitespace-pre-wrap">
          {request.rejection_reason}
        </p>
      )}
      {request.approved_recipient_count !== null && (
        <p>
          {request.issued_recipient_count} of {request.approved_recipient_count}{" "}
          certificates issued
        </p>
      )}
      {request.status === "FAILED" && (
        <p className="text-muted-foreground">
          An administrator can retry the remaining certificates.
        </p>
      )}
    </div>
  )
}

export function EventCertificateRequests({
  eventId,
  userId,
}: {
  eventId: string
  userId: string
}) {
  const [requestOpen, setRequestOpen] = useState(false)
  const queryClient = useQueryClient()
  const queryKey = [...certificateRequestKeys.actor(userId), "event", eventId]
  const query = useQuery({
    queryKey,
    queryFn: ({ signal }) => getEventCertificateRequests(eventId, signal),
    refetchInterval: (query) =>
      ["PENDING", "ISSUING"].includes(
        query.state.data?.history[0]?.status ?? ""
      )
        ? 15_000
        : false,
    retry: (attempt, error) =>
      !(error instanceof ApiError && [403, 404].includes(error.status)) &&
      attempt < 2,
  })
  const mutation = useMutation({
    mutationFn: (rationale: string) =>
      submitEventCertificateRequest(eventId, rationale),
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: certificateRequestKeys.actor(userId),
      })
      toast.success("Certificate request submitted.")
    },
  })
  if (
    query.error instanceof ApiError &&
    [403, 404].includes(query.error.status)
  ) {
    return null
  }
  const data = query.data
  const [latest, ...previous] = data?.history ?? []
  return (
    <Card>
      <CardHeader className="flex flex-wrap items-center justify-between gap-3">
        <CardTitle>Event certificates</CardTitle>
        {data?.can_request && !query.isError && (
          <Button onClick={() => setRequestOpen(true)}>
            Request certificates
          </Button>
        )}
      </CardHeader>
      <CardContent className="space-y-3">
        {query.isPending && (
          <Skeleton
            className="h-6 w-48"
            aria-label="Loading certificate status"
          />
        )}
        {query.isError && (
          <div className="flex flex-wrap items-center gap-3" role="alert">
            <p className="text-sm">Certificate status could not be loaded.</p>
            <Button
              size="sm"
              variant="outline"
              onClick={() => void query.refetch()}
            >
              Retry
            </Button>
          </div>
        )}
        {latest && <RequestOutcome request={latest} />}
        {data?.can_request && (
          <p className="text-sm text-muted-foreground">
            Eligible recipients awaiting a certificate:{" "}
            {data.eligible_recipient_count}
          </p>
        )}
        {data &&
          !data.can_request &&
          (!latest || latest.status === "REJECTED") && (
            <p className="text-sm text-muted-foreground">
              {data.legacy_certificate_count
                ? "There are no additional eligible recipients."
                : "No recipients are currently eligible."}
            </p>
          )}
        {!!data?.legacy_certificate_count && (
          <p className="text-sm text-muted-foreground">
            Previously issued certificates: {data.legacy_certificate_count}
          </p>
        )}
        {previous.length > 0 && (
          <Accordion>
            <AccordionItem value="history">
              <AccordionTrigger>Previous requests</AccordionTrigger>
              <AccordionContent>
                <ul className="divide-y">
                  {previous.map((request) => (
                    <li key={request.id} className="py-3">
                      <RequestOutcome request={request} />
                    </li>
                  ))}
                </ul>
              </AccordionContent>
            </AccordionItem>
          </Accordion>
        )}
        {data && (
          <Accordion>
            <AccordionItem value="issued">
              <AccordionTrigger>Issued certificates</AccordionTrigger>
              <AccordionContent className="pt-2">
                <IssuedCertificatesTable eventId={eventId} />
              </AccordionContent>
            </AccordionItem>
          </Accordion>
        )}
      </CardContent>
      {requestOpen && data && (
        <ReviewConfirmation
          title="Request certificates"
          description={`An administrator will review your request for ${data.eligible_recipient_count} eligible recipient(s).`}
          commentLabel="Why should this event award certificates? *"
          confirmLabel="Submit request"
          reasonRequired
          pending={mutation.isPending}
          onCancel={() => setRequestOpen(false)}
          onConfirm={(rationale) => mutation.mutateAsync(rationale)}
        />
      )}
    </Card>
  )
}
