import type { ReactNode } from "react"
import type { ConsentDetail } from "../types/volunteer-consent"
import type { ConsentMode } from "@/features/management/lib/workflow"
import { formatDate } from "@/features/management/lib/workflow"
import {
  DetailFields,
  DocumentAction,
  RelatedPerson,
} from "@/features/management/components/workflow-ui"
import { ReviewContent } from "@/features/management/components/review-reason"
import { OwnerReviewHistory } from "@/features/organization-memberships/components/owner-review-history"

// Read-only evidence can be viewed from either page; decisions belong to consent review.
export function ConsentDetails({
  consent,
  mode,
  showDocument = true,
  showHistory = true,
  showSubmitted = true,
  surface = "card",
}: {
  consent: ConsentDetail
  mode: ConsentMode
  showDocument?: boolean
  showHistory?: boolean
  showSubmitted?: boolean
  surface?: "card" | "plain"
}) {
  const reviewFields: [string, ReactNode][] = []
  if (consent.reviewed_at)
    reviewFields.push(["Reviewed", formatDate(consent.reviewed_at)])
  if (consent.reviewed_by_user_id)
    reviewFields.push([
      "Reviewed by",
      <RelatedPerson
        key="reviewer"
        id={consent.reviewed_by_user_id}
        people={consent.people}
      />,
    ])
  return (
    <>
      <DetailFields
        surface={surface}
        fields={[
          ["Parent / guardian", consent.guardian_name],
          ["Relationship", consent.guardian_relationship],
          ["Phone", consent.guardian_phone],
          ["Email", consent.guardian_email],
          ...(showSubmitted
            ? ([["Submitted", formatDate(consent.submitted_at)]] as [
                string,
                string,
              ][])
            : []),
          ...reviewFields,
        ]}
      />
      {showDocument && (
        <DocumentAction
          document={consent.documents?.[consent.document_file_id]}
          path={`/api/v1/${mode}/volunteer-consents/${encodeURIComponent(consent.id)}/document-url`}
          label="View consent form"
        />
      )}
      {consent.review_comment && (
        <ReviewContent
          html={consent.review_comment_html}
          text={consent.review_comment}
        />
      )}
      {showHistory && (
        <OwnerReviewHistory
          title="Consent history"
          showActors
          actions={consent.actions}
          people={consent.people}
        />
      )}
    </>
  )
}
