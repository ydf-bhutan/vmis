"use client"

import Link from "next/link"
import { useQuery } from "@tanstack/react-query"
import { CalendarDays, ClipboardList } from "lucide-react"
import { Button } from "@/components/ui/button"
import { StatusBadge } from "@/components/ui/status-badge"
import { useMyApplicationDrafts } from "@/features/registration/hooks/use-my-onboarding"
import { getProfileDraft } from "@/features/portfolios/api"
import { volunteerSetupPath } from "@/features/portfolios/lib/profile-paths"
import { userQueryKeys } from "@/features/users/api/query-keys"
import type { Application } from "@/features/registration/types/api"
import {
  DashboardData,
  DashboardLink,
  DashboardPanel,
} from "./dashboard-overview"

export function VolunteerSetup({
  accountId,
  offerApplication,
}: {
  accountId: string
  offerApplication: boolean
}) {
  const draft = useQuery({
    queryKey: [...userQueryKeys.all, "profile-setup-draft", accountId],
    queryFn: ({ signal }) => getProfileDraft(signal),
    retry: false,
  })
  return (
    <DashboardPanel
      title="Get involved"
      icon={CalendarDays}
      action={
        <DashboardLink href="/dashboard/profile">View my profile</DashboardLink>
      }
    >
      <p className="mb-3 text-sm text-muted-foreground">
        Complete your participation setup to register for volunteer activities.
      </p>
      <div className="flex flex-wrap items-center gap-2">
        <Button
          nativeButton={false}
          role="link"
          variant={offerApplication ? "default" : "outline"}
          render={<Link href={volunteerSetupPath} />}
        >
          {draft.data ? "Resume volunteer setup" : "Set up volunteering"}
        </Button>
        {offerApplication && (
          <DashboardLink href="/dashboard/my-coordinator-applications">
            Apply as a coordinator
          </DashboardLink>
        )}
      </div>
    </DashboardPanel>
  )
}

function applicationStep(application: Application) {
  if (application.status === "REVISION_REQUIRED")
    return {
      label: "Changes requested",
      action: "Update application",
      priority: 0,
    }
  if (application.status === "PENDING")
    return { label: "Application awaiting review", priority: 2 }
  if (application.status === "REJECTED")
    return { label: "Application declined", priority: 3 }
  if (application.status !== "APPROVED") return null

  switch (application.psea_status) {
    case "REVISION_REQUIRED":
      return {
        label: "Certificate changes requested",
        action: "Replace certificate",
        priority: 0,
      }
    case "PENDING":
      return { label: "Certificate awaiting review", priority: 2 }
    case "REJECTED":
      return { label: "Certificate declined", priority: 3 }
    case "APPROVED":
      return null
    default:
      return {
        label: "Certificate required",
        action: "Submit PSEA certificate",
        priority: 0,
      }
  }
}

export function CoordinatorNextStep({
  applications,
}: {
  applications: Application[]
}) {
  const drafts = useMyApplicationDrafts()
  const current = applications
    .flatMap((application) => {
      const step = applicationStep(application)
      return step ? [{ application, ...step }] : []
    })
    .sort((a, b) => a.priority - b.priority)[0]
  const submittedKinds = new Set(
    applications
      .filter(
        ({ status }) =>
          status === "PENDING" ||
          status === "REVISION_REQUIRED" ||
          status === "APPROVED"
      )
      .map(({ application_type }) =>
        application_type === "ORGANIZATION" ? "cluster" : "dzongkhag"
      )
  )
  const draft = drafts.data?.find(({ kind }) => !submittedKinds.has(kind))
  const showDraft = draft && (!current || current.priority > 0)

  if (!current && !draft && !drafts.isError) return null
  return (
    <DashboardPanel title="Coordinator application" icon={ClipboardList}>
      {showDraft ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <StatusBadge>Draft saved</StatusBadge>
          <Button
            nativeButton={false}
            role="link"
            render={
              <Link
                href={`/dashboard/my-coordinator-applications/${draft.kind}`}
              />
            }
          >
            Resume application
          </Button>
        </div>
      ) : current ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1.5">
            <p className="text-sm font-medium">
              {current.application.application_type === "ORGANIZATION"
                ? "Cluster Coordinator"
                : "Dzongkhag Coordinator"}
            </p>
            <StatusBadge>{current.label}</StatusBadge>
          </div>
          <Button
            variant={current.action ? "default" : "outline"}
            nativeButton={false}
            role="link"
            render={
              <Link
                href={`/dashboard/my-coordinator-applications/${current.application.id}`}
              />
            }
          >
            {current.action ?? "View application"}
          </Button>
        </div>
      ) : (
        <DashboardData query={drafts}>{null}</DashboardData>
      )}
    </DashboardPanel>
  )
}
