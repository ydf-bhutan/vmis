"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import { Badge } from "@/components/ui/badge"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { Building2, ChevronDown } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Card, CardContent } from "@/components/ui/card"
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu"

import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { QueryState } from "@/features/locations/components/management-controls"
import { ReviewConfirmation } from "@/features/management/components/workflow-ui"
import { ReviewContent } from "@/features/management/components/review-reason"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  profileHref,
  type ProfileApplication,
} from "@/features/portfolios/lib/profile-paths"
import {
  getOwnMembership,
  membershipLabel,
  organizationDate,
  organizationOwnerKey,
  resubmitMembership,
} from "../api/owner-api"
import { OwnerReviewHistory } from "../components/owner-review-history"
import { useRefreshOwnOrganizations } from "../hooks/use-refresh-own-organizations"

export function OwnMembershipPage({
  id,
  application,
}: {
  id: string
  application?: ProfileApplication
}) {
  const router = useRouter()
  const user = useCurrentUser()
  const owner = user.data?.id ?? ""
  const editable = user.data?.permissions.includes("profile.update") ?? false
  const query = useQuery({
    queryKey: [...organizationOwnerKey(owner), "membership-detail", id],
    queryFn: ({ signal }) => getOwnMembership(id, signal),
    enabled: Boolean(owner),
    retry: false,
    refetchInterval: 30_000,
  })
  const refresh = useRefreshOwnOrganizations(owner)
  const [resubmitting, setResubmitting] = useState<number | null>(null)
  const mutation = useMutation({
    mutationFn: (version: number) => resubmitMembership(id, version),
    onSuccess: async () => {
      await refresh()
      toast.success("Request resubmitted for review.")
    },
  })
  const row = query.data
  const backHref = `/dashboard/my-organizations${application ? `?application=${application}` : ""}`
  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
      <CatalogEditorSection
        title="Membership details"
        description="View your affiliation, review feedback and request history."
        icon={Building2}
        onClose={() => router.push(backHref)}
        pending={mutation.isPending}
      >
        <QueryState
          loading={user.isPending || (Boolean(owner) && query.isPending)}
          error={user.error ?? query.error}
          retry={() => {
            void user.refetch()
            if (owner) void query.refetch()
          }}
        >
          {row && (
            <div className="space-y-6">
              <Card className="py-0">
                <CardContent className="space-y-5 p-5">
                  <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                    <div className="flex min-w-0 items-start gap-3">
                      <Avatar size="lg" className="shrink-0 rounded-lg">
                        <AvatarFallback className="rounded-lg">
                          <Building2 aria-hidden="true" />
                        </AvatarFallback>
                      </Avatar>
                      <div className="min-w-0 space-y-1">
                        <p className="text-xs text-muted-foreground">
                          Organization / Institution
                        </p>
                        <h2 className="text-base font-semibold [overflow-wrap:anywhere]">
                          {row.organization_name}
                        </h2>
                        <p className="text-sm text-muted-foreground">
                          Requested {organizationDate(row.created_at)}
                        </p>
                      </div>
                    </div>
                    <div className="flex shrink-0 flex-wrap gap-2">
                      <StatusBadge>{membershipLabel(row)}</StatusBadge>
                      {row.status === "ACTIVE" && row.is_primary && (
                        <Badge variant="secondary">Primary</Badge>
                      )}
                    </div>
                  </div>
                  <p className="border-t pt-4 text-sm text-muted-foreground">
                    {row.status === "PENDING"
                      ? "Your request has been sent. You can return here to check the review decision."
                      : row.status === "ACTIVE"
                        ? "You are a member of this Organization / Institution."
                        : row.status === "REVISION_REQUIRED"
                          ? "Your reviewer has asked for changes. Follow the feedback below, then resubmit your request."
                          : row.status === "REJECTED"
                            ? "This membership request was not accepted. You can join another Organization / Institution from My Organizations / Institutions."
                            : "This affiliation is kept here for your records."}
                  </p>
                  {row.application_message_html && (
                    <div className="space-y-2 border-t pt-4">
                      <h3 className="text-sm font-medium">
                        Your message to the reviewer
                      </h3>
                      <ReviewContent
                        html={row.application_message_html}
                        text=""
                      />
                    </div>
                  )}
                  {(row.joined_at || row.left_at || row.reviewed_at) && (
                    <dl className="grid gap-4 text-sm sm:grid-cols-3">
                      {[
                        ["Joined", row.joined_at],
                        ["Ended", row.left_at],
                        ["Reviewed", row.reviewed_at],
                      ]
                        .filter(([, value]) => Boolean(value))
                        .map(([label, value]) => (
                          <div key={label}>
                            <dt className="text-muted-foreground">{label}</dt>
                            <dd className="mt-1">{organizationDate(value)}</dd>
                          </div>
                        ))}
                    </dl>
                  )}
                </CardContent>
              </Card>
              {(row.review_comment || row.review_comment_html) && (
                <Card className="py-0">
                  <CardContent className="space-y-3 p-5">
                    <h2 className="text-base font-semibold">Review feedback</h2>
                    <ReviewContent
                      html={row.review_comment_html}
                      text={row.review_comment || ""}
                    />
                  </CardContent>
                </Card>
              )}
              {editable && row.status === "REVISION_REQUIRED" && (
                <Card className="py-0">
                  <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
                    <div className="space-y-1">
                      <h2 className="text-base font-semibold">
                        Ready for another review?
                      </h2>
                      <p className="text-sm text-muted-foreground">
                        Make the requested corrections before resubmitting.
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        disabled={mutation.isPending}
                        onClick={() => setResubmitting(row.version)}
                      >
                        Resubmit request
                      </Button>
                      <DropdownMenu>
                        <DropdownMenuTrigger
                          disabled={mutation.isPending}
                          render={<Button variant="ghost" />}
                        >
                          Update details <ChevronDown aria-hidden="true" />
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          {(
                            [
                              ["personal", "Update profile"],
                              ["programme", "Update programme details"],
                              ["participation", "Update consent"],
                            ] as const
                          ).map(([view, label]) => (
                            <DropdownMenuItem
                              key={view}
                              render={
                                <Link href={profileHref(view, application)} />
                              }
                            >
                              {label}
                            </DropdownMenuItem>
                          ))}
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </div>
                  </CardContent>
                </Card>
              )}
              <OwnerReviewHistory actions={row.actions} collapsible />
            </div>
          )}
        </QueryState>
      </CatalogEditorSection>
      {resubmitting !== null && (
        <ReviewConfirmation
          title="Resubmit membership request"
          description="Confirm that you have made the requested corrections. Your reviewer will receive this request again."
          confirmLabel="Resubmit request"
          withComment={false}
          pending={mutation.isPending}
          onCancel={() => setResubmitting(null)}
          onConfirm={() => mutation.mutateAsync(resubmitting)}
        />
      )}
    </main>
  )
}
