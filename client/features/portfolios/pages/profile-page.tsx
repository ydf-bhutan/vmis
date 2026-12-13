"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { Settings2, UserRound } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { managementError } from "@/features/management/lib/workflow"
import { ProfileEditForm } from "@/features/account/components/profile-edit-form"
import { AvatarEditor } from "@/features/account/components/avatar-editor"
import { ProfileConsentManager } from "../components/profile-consent-manager"
import { usePortfolio } from "../hooks"
import { PortfolioPersonalForm } from "../components/portfolio-personal-form"
import { PortfolioBioForm } from "../components/portfolio-bio-form"
import { PortfolioProgrammeForm } from "../components/portfolio-programme-form"
import { missingCoordinatorProfileFields } from "@/features/registration/lib/coordinator-profile"
import { coordinatorApplicationPaths } from "@/features/registration/data/registration-paths"
import { ProfileOverview } from "../components/profile-overview"
import { ProfileCompletionWizard } from "../components/profile-completion-wizard"
import { ProfileOrganizationStep } from "../components/profile-organization-step"
import {
  profileHref,
  type ProfileApplication,
  type ProfileView,
} from "../lib/profile-paths"

export function ProfilePage({
  view = "overview",
  application,
  joinVolunteer = false,
  organizationIntent,
}: {
  view?: ProfileView
  application?: ProfileApplication
  joinVolunteer?: boolean
  organizationIntent?: "request"
}) {
  const query = usePortfolio(),
    router = useRouter()
  const close = () => router.push(profileHref("overview", application))
  const data = query.data
  return (
    <main
      className={`mx-auto w-full min-w-0 p-5 sm:p-7 lg:p-8 ${view === "overview" ? "max-w-[1150px]" : view === "participation" ? "max-w-[1500px]" : "max-w-[900px]"}`}
    >
      {view === "overview" && (
        <header className="mb-6 flex max-w-[1150px] flex-wrap items-start justify-between gap-4">
          <div>
            <PageTitle icon={UserRound}>My profile</PageTitle>
            <p className="mt-1 text-sm text-muted-foreground">
              Your details, experience and programme participation.
            </p>
          </div>
          <Button
            variant="outline"
            nativeButton={false}
            role="link"
            render={<Link href="/dashboard/settings" />}
          >
            <Settings2 />
            Account settings
          </Button>
        </header>
      )}
      {query.isPending ? (
        <div
          className="space-y-6"
          role="status"
          aria-label="Loading your profile"
        >
          <Skeleton className="h-32 w-full" />
          <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
            <Skeleton className="h-80 w-full" />
            <Skeleton className="h-60 w-full" />
          </div>
        </div>
      ) : query.isError ? (
        <div role="alert" className="space-y-4">
          <h2 className="font-semibold">Your profile could not be loaded</h2>
          <p className="text-sm text-muted-foreground">
            {managementError(query.error)}
          </p>
          <Button variant="outline" onClick={() => void query.refetch()}>
            Try again
          </Button>
        </div>
      ) : (
        data && (
          <div
            className={
              view === "overview"
                ? "max-w-[1150px]"
                : view === "participation"
                  ? "max-w-[1500px]"
                  : "max-w-[900px]"
            }
          >
            {view === "overview" ? (
              <ProfileOverview data={data} application={application} />
            ) : view === "complete" && !application ? (
              <ProfileCompletionWizard
                key={`${data.account.id}:${joinVolunteer}`}
                data={data}
                joinVolunteer={joinVolunteer}
                onClose={close}
              />
            ) : view === "organization" ? (
              <ProfileOrganizationStep
                key={`${data.account.id}:${organizationIntent ?? "join"}`}
                data={data}
                requestOnly={organizationIntent === "request"}
                onClose={() => {
                  const params = new URLSearchParams()
                  if (application) params.set("application", application)
                  if (organizationIntent === "request")
                    params.set("tab", "requests")
                  router.push(
                    `/dashboard/my-organizations${params.size ? `?${params}` : ""}`
                  )
                }}
                onSaved={(_, organizationRequest) => {
                  const params = new URLSearchParams()
                  if (application) params.set("application", application)
                  if (organizationRequest) params.set("tab", "requests")
                  router.push(
                    `/dashboard/my-organizations${params.size ? `?${params}` : ""}`
                  )
                }}
              />
            ) : view === "personal" || view === "complete" ? (
              <PortfolioPersonalForm
                data={data}
                onClose={close}
                coordinatorApplication={Boolean(application)}
                onSaved={
                  application
                    ? () =>
                        router.push(coordinatorApplicationPaths[application])
                    : undefined
                }
              />
            ) : view === "bio" ? (
              <PortfolioBioForm data={data} onClose={close} />
            ) : view === "programme" ? (
              <PortfolioProgrammeForm data={data} onClose={close} />
            ) : view === "identity" ? (
              <ProfileEditForm
                data={data}
                mode="identity"
                onClose={close}
                onSaved={
                  application
                    ? () => {
                        const needsContactDetails =
                          missingCoordinatorProfileFields(data.profile).some(
                            (field) => field !== "first name"
                          )
                        router.push(
                          needsContactDetails
                            ? profileHref("personal", application)
                            : coordinatorApplicationPaths[application]
                        )
                      }
                    : undefined
                }
              />
            ) : view === "photo" ? (
              <AvatarEditor data={data} onClose={close} />
            ) : data.eligibility.volunteer_role ||
              data.eligibility.application_status === "PENDING" ? (
              <ProfileConsentManager
                data={data}
                onClose={close}
                application={application}
              />
            ) : (
              <ProfileOverview data={data} application={application} />
            )}
          </div>
        )
      )}
    </main>
  )
}
