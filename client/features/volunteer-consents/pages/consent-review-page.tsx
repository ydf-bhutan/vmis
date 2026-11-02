"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import Link from "next/link"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { ConsentDocumentPreview } from "../components/consent-document-preview"
import { OwnerReviewHistory } from "@/features/organization-memberships/components/owner-review-history"
import { ShieldCheck } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Separator } from "@/components/ui/separator"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { QueryState } from "@/features/locations/components/management-controls"
import { ReviewApplicantDetails } from "@/features/management/components/review-applicant"
import { ReviewActions } from "@/features/management/components/workflow-ui"
import {
  formatDate,
  workflowLabel,
  type ConsentMode,
} from "@/features/management/lib/workflow"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ConsentDetails } from "../components/consent-details"
import { useConsent, useReviewConsent } from "../hooks/use-volunteer-consents"

export function ConsentReviewPage({
  id,
  mode,
  onClose,
}: {
  id: string
  mode: ConsentMode
  onClose: () => void
}) {
  const query = useConsent(mode, id)
  const mutation = useReviewConsent()
  const user = useCurrentUser()
  const access = usePermissions()
  const consent = query.data
  const canReview = Boolean(
    consent?.can_review &&
    user.data &&
    user.data.id !== consent.volunteer_user_id &&
    access.can(
      [
        "volunteers.consents.verify",
        "volunteers.consents.request_revision",
        "volunteers.consents.reject",
      ],
      "any"
    )
  )
  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <CatalogEditorSection
        wide
        title="Parent / Guardian Consent"
        description="Check the consent form and guardian details, then record your decision."
        icon={ShieldCheck}
        onClose={onClose}
        pending={mutation.isPending}
      >
        <QueryState
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
        >
          {consent && (
            <div className="grid min-w-0 items-start gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(360px,1fr)]">
              <ConsentDocumentPreview
                key={`${consent.id}:${consent.document_file_id}`}
                id={consent.id}
                fileId={consent.document_file_id}
                updatedAt={consent.updated_at}
                mode={mode}
              />
              <section
                aria-label="Consent details"
                className="min-w-0 space-y-6"
              >
                <div className="space-y-5 rounded-xl border bg-card p-5">
                  <div className="grid min-w-0 gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-start">
                    <div className="flex min-w-0 items-start gap-3">
                      <ReviewAvatar
                        name={
                          consent.volunteer_name ||
                          [
                            consent.applicant?.first_name,
                            consent.applicant?.last_name,
                          ]
                            .filter(Boolean)
                            .join(" ") ||
                          "Volunteer"
                        }
                        fileId={
                          consent.avatar_file_id ??
                          consent.applicant?.avatar_file_id
                        }
                        path={`/api/v1/${mode}/volunteer-consents/${encodeURIComponent(consent.id)}/avatar-url`}
                        size="lg"
                      />
                      <div className="min-w-0 space-y-1">
                        <h2 className="text-lg leading-snug font-semibold [overflow-wrap:anywhere]">
                          {consent.volunteer_name ||
                            [
                              consent.applicant?.first_name,
                              consent.applicant?.last_name,
                            ]
                              .filter(Boolean)
                              .join(" ") ||
                            "Volunteer consent"}
                        </h2>
                        {consent.applicant?.email && (
                          <p className="text-sm [overflow-wrap:anywhere] text-muted-foreground">
                            {consent.applicant.email}
                          </p>
                        )}
                      </div>
                    </div>
                    <StatusBadge className="w-fit self-start">
                      {workflowLabel(consent.status)}
                    </StatusBadge>
                  </div>
                  <dl className="grid min-w-0 gap-4 text-sm">
                    <div className="min-w-0 space-y-1">
                      <dt className="text-xs font-medium text-muted-foreground">
                        Organization / Institution
                      </dt>
                      <dd className="[overflow-wrap:anywhere]">
                        {consent.organization_name || "Independent volunteer"}
                      </dd>
                    </div>
                    <div className="space-y-1">
                      <dt className="text-xs font-medium text-muted-foreground">
                        Submitted
                      </dt>
                      <dd className="text-sm text-muted-foreground">
                        {formatDate(consent.submitted_at)}
                      </dd>
                    </div>
                  </dl>
                  <Separator />
                  <section className="space-y-4">
                    <h2 className="text-base font-semibold">
                      Guardian information
                    </h2>
                    <ConsentDetails
                      consent={consent}
                      mode={mode}
                      showDocument={false}
                      showHistory={false}
                      showSubmitted={false}
                      surface="plain"
                    />
                  </section>
                  {consent.related_membership_id &&
                    access.can("organizations.memberships.read_scoped") && (
                      <Button
                        variant="outline"
                        nativeButton={false}
                        role="link"
                        disabled={mutation.isPending}
                        render={
                          <Link
                            href={`/dashboard/organization-memberships/${encodeURIComponent(consent.related_membership_id)}`}
                          />
                        }
                      >
                        View membership
                      </Button>
                    )}
                </div>
                {canReview ? (
                  <ReviewActions
                    key={consent.id}
                    compact
                    heading="Consent decision"
                    positiveLabel="Verify consent"
                    richText
                    reviewToken={consent.updated_at}
                    status={consent.status}
                    prefix="volunteers.consents"
                    positive="verify"
                    pending={mutation.isPending}
                    description="Check the guardian details and signature on the consent form before verifying."
                    mutate={async (action, comment, expected_updated_at) => {
                      if (action === "approve")
                        throw new Error("Invalid consent action")
                      await mutation.mutateAsync({
                        mode,
                        id: consent.id,
                        action,
                        comment: comment || undefined,
                        expected_updated_at,
                      })
                    }}
                  />
                ) : (
                  <section className="space-y-2 rounded-xl border bg-card p-5">
                    <h2 className="text-base font-semibold">
                      Consent decision
                    </h2>
                    <p className="text-sm text-muted-foreground">
                      {consent.volunteer_user_id === user.data?.id
                        ? "Another reviewer must review your own consent."
                        : consent.status === "REVISION_REQUIRED"
                          ? "Waiting for the applicant to resubmit their consent."
                          : "This consent review is read-only."}
                    </p>
                  </section>
                )}
                {consent.applicant ? (
                  <ReviewApplicantDetails
                    showHeading={false}
                    disclosure
                    showIdentity={false}
                    applicant={consent.applicant}
                  />
                ) : (
                  <p className="text-sm text-muted-foreground">
                    The applicant account is no longer available. This consent
                    is retained for history.
                  </p>
                )}
                <OwnerReviewHistory
                  title="Consent history"
                  collapsible
                  showActors
                  actions={consent.actions}
                />
              </section>
            </div>
          )}
        </QueryState>
      </CatalogEditorSection>
    </main>
  )
}
