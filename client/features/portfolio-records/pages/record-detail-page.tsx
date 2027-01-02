"use client"
import Link from "next/link"
import { useState } from "react"
import { useRouter } from "next/navigation"
import { useMutation } from "@tanstack/react-query"
import { BadgeCheck, ChevronDown, Trophy } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { PrivateDocumentPreview } from "@/features/management/components/private-document-preview"
import {
  Person,
  QueryState,
  ReviewConfirmation,
  WorkflowStatus,
} from "@/features/management/components/workflow-ui"
import { ReviewContent } from "@/features/management/components/review-reason"
import { OwnerReviewHistory } from "@/features/organization-memberships/components/owner-review-history"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { formatDate, managementError } from "@/features/management/lib/workflow"
import {
  recordBase,
  recordDecision,
  withdrawRecord,
  workspacePath,
  type EvidenceRecord,
} from "../api"
import { useEvidenceRecord, useRefreshEvidence } from "../hooks"

export function PortfolioRecordDetailPage({
  id,
  staff = false,
}: {
  id: string
  staff?: boolean
}) {
  const query = useEvidenceRecord(id, staff)
  return (
    <PermissionGate
      permissions={
        staff
          ? ["portfolio_records.read_all", "portfolio_records.read_scoped"]
          : ["portfolio_records.manage_own"]
      }
      mode="any"
    >
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
        <QueryState
          loading={query.isPending}
          error={query.data ? undefined : query.error}
          retry={() => void query.refetch()}
        >
          {query.data && (
            <RecordDetail key={query.data.id} row={query.data} staff={staff} />
          )}
        </QueryState>
      </main>
    </PermissionGate>
  )
}
function RecordDetail({ row, staff }: { row: EvidenceRecord; staff: boolean }) {
  const router = useRouter(),
    refresh = useRefreshEvidence(),
    access = usePermissions()
  const [action, setAction] = useState<
    "approve" | "request_revision" | "reject" | "withdraw" | null
  >(null)
  const [selectedRow, setSelectedRow] = useState<EvidenceRecord | null>(null)
  function chooseAction(choice: NonNullable<typeof action>) {
    setSelectedRow(row)
    setAction(choice)
  }
  const mutation = useMutation({
    mutationFn: ({
      choice,
      comment,
    }: {
      choice: NonNullable<typeof action>
      comment: string
    }) =>
      choice === "withdraw"
        ? withdrawRecord(selectedRow ?? row)
        : recordDecision(selectedRow ?? row, choice, comment),
    onSuccess: async () => {
      await refresh()
      setAction(null)
    },
  })
  const labels = {
    approve: "Approve",
    request_revision: "Request changes",
    reject: "Reject",
    withdraw: "Withdraw submission",
  }
  const revision = ["REVISION_REQUIRED", "REJECTED"].includes(row.status)
  return (
    <CatalogEditorSection
      title={
        staff
          ? `Review ${row.kind === "SKILL" ? "skill" : "achievement"}`
          : row.kind === "SKILL"
            ? "Skill submission"
            : "Achievement submission"
      }
      description={
        staff
          ? "Check the evidence and record your decision."
          : "View your evidence, review status and feedback."
      }
      icon={row.kind === "SKILL" ? BadgeCheck : Trophy}
      wide
      onClose={() => router.push(workspacePath(staff))}
      pending={mutation.isPending}
    >
      <div className="grid min-w-0 items-start gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(360px,1fr)]">
        <PrivateDocumentPreview
          label="Certificate or supporting evidence"
          path={`${recordBase(staff)}/${encodeURIComponent(row.id)}/document-url?preview=true`}
          fileId={row.document_file_id}
          version={row.version}
        />
        <div className="min-w-0 space-y-5">
          <section className="space-y-5 rounded-xl border bg-card p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <h2 className="min-w-0 text-lg leading-snug font-semibold [overflow-wrap:anywhere]">
                {row.title}
              </h2>
              <WorkflowStatus status={row.status} />
            </div>
            {staff && (
              <Person
                name={row.applicant_name}
                email={row.applicant_email ?? undefined}
              />
            )}
            <dl className="grid min-w-0 gap-4 border-t pt-4 text-sm sm:grid-cols-2">
              {[
                ["Category", row.category_name],
                ["Issuer", row.issuer],
                [
                  "Date obtained",
                  row.achieved_on
                    ? new Intl.DateTimeFormat("en-GB", {
                        dateStyle: "medium",
                        timeZone: "UTC",
                      }).format(new Date(`${row.achieved_on}T00:00:00Z`))
                    : null,
                ],
                ["Submitted", formatDate(row.submitted_at)],
                [
                  "Reviewed",
                  row.reviewed_at ? formatDate(row.reviewed_at) : null,
                ],
              ]
                .filter(([, v]) => v)
                .map(([label, value]) => (
                  <div key={label} className="min-w-0">
                    <dt className="text-xs text-muted-foreground">{label}</dt>
                    <dd className="mt-1 [overflow-wrap:anywhere]">{value}</dd>
                  </div>
                ))}
            </dl>
            {row.description && (
              <p className="border-t pt-4 text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
                {row.description}
              </p>
            )}
            {!staff && (
              <div className="space-y-4 border-t pt-4">
                <p className="text-sm leading-6 text-muted-foreground">
                  {row.status === "PENDING"
                    ? "Your submission is awaiting review. Approved entries appear on your profile."
                    : row.status === "APPROVED"
                      ? "Approved and visible on your profile."
                      : row.status === "PUBLISHED"
                        ? "Visible on your profile. Verification was not required when you submitted this entry, so it is marked as not reviewed."
                        : row.status === "REVISION_REQUIRED"
                          ? "Update the details or evidence requested below, then resubmit."
                          : row.status === "REJECTED"
                            ? "This submission was not accepted. Read the feedback before submitting updated evidence."
                            : "This submission is withdrawn and does not appear on your profile."}
                </p>
                {access.can("portfolio_records.manage_own") &&
                  row.status !== "WITHDRAWN" && (
                    <div className="flex flex-wrap items-center justify-end gap-2">
                      {revision && (
                        <Button
                          disabled={mutation.isPending}
                          nativeButton={false}
                          role="link"
                          render={
                            <Link
                              href={`${workspacePath(false)}/${row.id}/edit`}
                            />
                          }
                        >
                          Update and resubmit
                        </Button>
                      )}
                      <DropdownMenu>
                        <DropdownMenuTrigger
                          disabled={mutation.isPending}
                          render={<Button variant="outline" size="sm" />}
                        >
                          Other actions <ChevronDown />
                        </DropdownMenuTrigger>
                        <DropdownMenuContent
                          align="end"
                          className="w-max max-w-[calc(100vw-2rem)] min-w-48"
                        >
                          <DropdownMenuItem
                            variant="destructive"
                            onClick={() => chooseAction("withdraw")}
                          >
                            Withdraw submission
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </div>
                  )}
              </div>
            )}
          </section>
          {row.review_comment && (
            <section className="space-y-3 rounded-xl border bg-card p-5">
              <h2 className="text-sm font-semibold">Review feedback</h2>
              <ReviewContent
                html={row.review_comment_html}
                text={row.review_comment}
              />
            </section>
          )}
          {staff ? (
            row.can_review ? (
              <section className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-card p-5">
                <h2 className="text-sm font-semibold">Review decision</h2>
                <div className="flex flex-wrap gap-2">
                  <Button
                    disabled={mutation.isPending}
                    onClick={() => chooseAction("approve")}
                  >
                    Approve {row.kind === "SKILL" ? "skill" : "achievement"}
                  </Button>
                  <DropdownMenu>
                    <DropdownMenuTrigger
                      disabled={mutation.isPending}
                      render={<Button variant="ghost" />}
                    >
                      Other actions <ChevronDown />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuItem
                        onClick={() => chooseAction("request_revision")}
                      >
                        Request changes
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        variant="destructive"
                        onClick={() => chooseAction("reject")}
                      >
                        Reject
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
              </section>
            ) : (
              <p className="text-sm text-muted-foreground">
                {row.status === "REVISION_REQUIRED"
                  ? "Waiting for the applicant to resubmit."
                  : row.status === "PUBLISHED"
                    ? "Verification was not required for this entry. It has not been reviewed."
                    : "This submission is read-only."}
              </p>
            )
          ) : null}
          {mutation.error && (
            <p role="alert" className="text-sm text-destructive">
              {managementError(mutation.error)}
            </p>
          )}
          <OwnerReviewHistory
            title="Submission history"
            actions={row.actions}
            showActors={staff}
            collapsible
          />
        </div>
      </div>
      {action && (
        <ReviewConfirmation
          title={labels[action]}
          description={
            action === "approve"
              ? "Approval adds this entry to the applicant's profile."
              : action === "withdraw"
                ? ["APPROVED", "PUBLISHED"].includes(row.status)
                  ? "This entry will be removed from your profile. Your evidence and submission history will be retained."
                  : "This submission will no longer be reviewed. Your evidence and submission history will be retained."
                : "Explain your decision and what the applicant should do next."
          }
          confirmLabel={labels[action]}
          reasonRequired={action === "request_revision" || action === "reject"}
          richText
          withComment={action !== "withdraw"}
          destructive={action === "reject" || action === "withdraw"}
          pending={mutation.isPending}
          onCancel={() => setAction(null)}
          onConfirm={(comment) =>
            mutation.mutateAsync({ choice: action, comment })
          }
        />
      )}
    </CatalogEditorSection>
  )
}
