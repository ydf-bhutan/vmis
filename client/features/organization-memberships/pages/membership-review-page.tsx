"use client"
import { BannerPattern } from "@/components/banner-pattern"
import { StatusBadge } from "@/components/ui/status-badge"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { ReviewApplicantDetails } from "@/features/management/components/review-applicant"

import { useState } from "react"
import { useRouter } from "next/navigation"
import Link from "next/link"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { QueryState } from "@/features/locations/components/management-controls"
import {
  DetailFields,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import { ReviewContent } from "@/features/management/components/review-reason"
import { OwnerReviewHistory } from "../components/owner-review-history"
import {
  useMembershipReview,
  useReviewMembership,
} from "../hooks/use-memberships"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { formatDate, reviewLabel } from "@/features/management/lib/workflow"
import { reviewedMembershipLabel } from "../api/owner-api"
import { ChevronDown, UsersRound } from "lucide-react"

export function MembershipReviewPage({ id }: { id: string }) {
  const router = useRouter()
  return (
    <MembershipDetails
      key={id}
      id={id}
      onClose={() => router.push("/dashboard/organization-memberships")}
    />
  )
}

export function MembershipDetails({
  id,
  onClose,
}: {
  id: string
  onClose: () => void
}) {
  const user = useCurrentUser()
  const query = useMembershipReview(id)
  const mutation = useReviewMembership()
  const [decision, setDecision] = useState<{
    id: string
    action: "approve" | "reject" | "request-revision" | "remove"
    version: number
  } | null>(null)
  const row = query.data
  const consent = row?.consent
  const applicant = row?.applicant
  const applicantEmail = row?.applicant_email || applicant?.email
  const busy = mutation.isPending
  const error = query.error
  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
      <CatalogEditorSection
        title={
          row?.status === "ACTIVE"
            ? "Membership details"
            : "Review membership request"
        }
        icon={UsersRound}
        description={
          row?.status === "ACTIVE"
            ? "View the membership details and history."
            : "Review the applicant and consent, then record an affiliation decision."
        }
        onClose={onClose}
        pending={busy}
      >
        <QueryState
          loading={query.isPending}
          error={error}
          retry={() => void query.refetch()}
        >
          {row && (
            <div className="space-y-8">
              {row && (
                <section className="relative rounded-xl border bg-card p-5">
                  <BannerPattern variant="spaced" />
                  <div className="relative space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex min-w-0 items-center gap-3">
                        <ReviewAvatar
                          name={row.applicant_name}
                          fileId={
                            row.avatar_file_id ?? applicant?.avatar_file_id
                          }
                          path={`/api/v1/coordinator/organization-memberships/${encodeURIComponent(row.id)}/avatar-url`}
                          size="lg"
                        />
                        <div className="min-w-0">
                          <h2 className="text-base font-semibold break-words">
                            {row.applicant_name}
                          </h2>
                          {applicantEmail && (
                            <p className="text-sm break-words text-muted-foreground">
                              {applicantEmail}
                            </p>
                          )}
                        </div>
                      </div>
                      <StatusBadge>{reviewedMembershipLabel(row)}</StatusBadge>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      Requested to join {row.organization_name} on{" "}
                      {formatDate(row.created_at)}.
                    </p>
                    {row.review_comment && (
                      <ReviewContent
                        html={row.review_comment_html}
                        text={row.review_comment}
                      />
                    )}
                    {row.application_message_html && (
                      <div className="space-y-2 border-t pt-4">
                        <h3 className="text-sm font-medium">
                          Message to the reviewer
                        </h3>
                        <ReviewContent
                          html={row.application_message_html}
                          text=""
                        />
                      </div>
                    )}
                  </div>
                </section>
              )}
              <div className="space-y-6">
                <div className="min-w-0 space-y-6">
                  <div className="min-w-0">
                    {applicant ? (
                      <ReviewApplicantDetails
                        applicant={applicant}
                        showIdentity={false}
                        disclosure
                        showHeading={false}
                      />
                    ) : (
                      <p className="text-sm text-muted-foreground">
                        The applicant account is no longer available. This
                        request is retained for history.
                      </p>
                    )}
                  </div>
                </div>
                <aside
                  aria-label="Membership review decisions"
                  className="min-w-0 space-y-6"
                >
                  {row && (
                    <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl border bg-card p-5">
                      <h2 className="text-base font-semibold">
                        Membership decision
                      </h2>
                      {row.can_review ? (
                        <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-center">
                          <Button
                            disabled={busy}
                            onClick={() =>
                              setDecision({
                                id: row.id,
                                action: "approve",
                                version: row.version,
                              })
                            }
                          >
                            Accept membership
                          </Button>
                          <DropdownMenu>
                            <DropdownMenuTrigger
                              disabled={busy}
                              render={<Button variant="ghost" />}
                            >
                              Other actions
                              <ChevronDown />
                            </DropdownMenuTrigger>
                            <DropdownMenuContent
                              align="end"
                              className="min-w-44"
                            >
                              <DropdownMenuItem
                                onClick={() =>
                                  setDecision({
                                    id: row.id,
                                    action: "request-revision",
                                    version: row.version,
                                  })
                                }
                              >
                                Request changes
                              </DropdownMenuItem>
                              <DropdownMenuItem
                                variant="destructive"
                                onClick={() =>
                                  setDecision({
                                    id: row.id,
                                    action: "reject",
                                    version: row.version,
                                  })
                                }
                              >
                                Reject membership
                              </DropdownMenuItem>
                            </DropdownMenuContent>
                          </DropdownMenu>
                        </div>
                      ) : row.can_remove ? (
                        <Button
                          variant="outline"
                          disabled={busy}
                          onClick={() =>
                            setDecision({
                              id: row.id,
                              action: "remove",
                              version: row.version,
                            })
                          }
                        >
                          Remove member
                        </Button>
                      ) : (
                        <p className="text-sm text-muted-foreground">
                          {row.status === "REVISION_REQUIRED"
                            ? "Waiting for the applicant to update their information and resubmit."
                            : row.user_id === user.data?.id
                              ? "Another reviewer must review your own affiliation."
                              : "This membership decision is read-only."}
                        </p>
                      )}
                    </section>
                  )}
                  <section className="space-y-4 rounded-xl border bg-card p-5">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <h2 className="text-base font-semibold">
                        Parent / guardian consent
                      </h2>
                      <StatusBadge>
                        {consent
                          ? reviewLabel(consent.status)
                          : row?.consent_required
                            ? "Outstanding"
                            : "Not required"}
                      </StatusBadge>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      Review the consent form and record its decision on the
                      consent page.
                    </p>
                    {consent ? (
                      <>
                        <DetailFields
                          surface="plain"
                          fields={[
                            ["Parent / guardian", consent.guardian_name],
                            ["Relationship", consent.guardian_relationship],
                            ["Submitted", formatDate(consent.submitted_at)],
                            ["Reviewed", formatDate(consent.reviewed_at)],
                          ]}
                        />
                        <Button
                          variant="outline"
                          nativeButton={false}
                          role="link"
                          disabled={busy}
                          render={
                            <Link
                              href={`/dashboard/volunteer-consents/${encodeURIComponent(consent.id)}`}
                            />
                          }
                        >
                          View consent
                        </Button>
                      </>
                    ) : (
                      <p className="text-sm text-muted-foreground">
                        {row?.consent_required
                          ? "No consent for this affiliation is available within your authorized scope. The applicant may need to upload it from their profile."
                          : "Consent is not required under the current policy."}
                      </p>
                    )}
                  </section>
                </aside>
                <OwnerReviewHistory
                  title="Membership history"
                  showActors
                  collapsible
                  actions={row.actions}
                />
              </div>
            </div>
          )}
        </QueryState>
      </CatalogEditorSection>
      {decision && row && decision.id === row.id && !error && (
        <ReviewConfirmation
          key={`${row.id}:${decision.action}:${decision.version}`}
          richText
          title={
            decision.action === "remove"
              ? "Remove member"
              : decision.action === "approve"
                ? "Accept membership"
                : decision.action === "reject"
                  ? "Reject membership"
                  : "Request changes"
          }
          description={
            decision.action === "remove"
              ? "Explain why this member is being removed. Their membership history will be retained."
              : decision.action === "approve"
                ? "Confirm this organization / institution affiliation. Consent keeps its separate review status."
                : decision.action === "reject"
                  ? "Explain why this affiliation cannot be accepted. The applicant can read this reason."
                  : "Tell the applicant exactly what to correct in their profile or consent before resubmitting."
          }
          confirmLabel={
            decision.action === "remove"
              ? "Remove member"
              : decision.action === "approve"
                ? "Accept membership"
                : decision.action === "reject"
                  ? "Reject membership"
                  : "Send requested changes"
          }
          withComment={decision.action !== "approve"}
          reasonRequired={decision.action !== "approve"}
          destructive={
            decision.action === "reject" || decision.action === "remove"
          }
          pending={busy}
          onCancel={() => setDecision(null)}
          onConfirm={async (comment) => {
            await mutation.mutateAsync({
              id: decision.id,
              action: decision.action,
              version: decision.version,
              comment: comment || undefined,
            })
          }}
        />
      )}
    </main>
  )
}
