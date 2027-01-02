"use client"

import { useState, type FormEvent } from "react"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ClipboardList } from "lucide-react"
import { toast } from "sonner"
import { StatusBadge } from "@/components/ui/status-badge"
import { Button } from "@/components/ui/button"
import { UnsavedChangesGuard } from "@/components/unsaved-changes-guard"
import { confirmLeave } from "@/lib/leave-guard"
import { Input } from "@/components/ui/input"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Skeleton } from "@/components/ui/skeleton"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { CoordinatorDocumentPreview } from "@/features/coordinators/components/coordinator-document-preview"
import { OrganizationName } from "@/features/management/components/management-selectors"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { workflowLabel } from "@/features/management/lib/workflow"
import {
  registrationRequest,
  uploadDocument,
  setRegistrationOwner,
} from "../api/registration-api"
import { DocumentUpload } from "../components/document-upload"
import { myApplicationKey, useMyApplication } from "../hooks/use-my-onboarding"
import { useRegistrationDirectory } from "../hooks/use-registration-directory"
import { myCoordinatorApplicationsPath } from "../data/registration-paths"
import type { Application } from "../types/api"
import { formatApplicationDate as formatDate } from "../lib/format-application-date"
import { canApplyAsCoordinator } from "../lib/participation-step"
import { useApplicationCancellation } from "./use-application-cancellation"

function PseaSubmission({
  applicationId,
  onSaved,
}: {
  applicationId: string
  onSaved: (application: Application) => void
}) {
  const { data: user } = useCurrentUser()
  const [file, setFile] = useState<File | null>(null)
  const mutation = useMutation({
    mutationFn: async (certificate: File) => {
      if (!user) throw new Error("Sign in again to submit your certificate.")
      setRegistrationOwner(user.id)
      const fileId = await uploadDocument(
        certificate,
        "COORDINATOR_DOCUMENT",
        user.id
      )
      return registrationRequest<Application>(
        `/me/coordinator-applications/${applicationId}/psea-certificate`,
        "PUT",
        { psea_certificate_file_id: fileId }
      )
    },
    onSuccess: (application) => {
      toast.success("PSEA certificate submitted for review.")
      onSaved(application)
    },
  })

  return (
    <form
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault()
        if (file && !mutation.isPending) mutation.mutate(file)
      }}
    >
      <DocumentUpload
        id="approved-psea-certificate"
        label="PSEA test certificate"
        required
        file={file}
        disabled={mutation.isPending}
        helpText="A reviewer must approve your certificate before you can manage this appointment."
        onChange={(next) => {
          mutation.reset()
          setFile(next)
        }}
      />
      {mutation.isError && (
        <p role="alert" className="text-sm text-destructive">
          {mutation.error.message}
        </p>
      )}
      <Button
        type="submit"
        loading={mutation.isPending}
        disabled={!user || !file || mutation.isPending}
      >
        Submit PSEA certificate
      </Button>
    </form>
  )
}

function ApplicationCorrections({
  application,
  onSaved,
  onClose,
}: {
  application: Application
  onSaved: () => void
  onClose: () => void
}) {
  const { data: user } = useCurrentUser()
  const access = usePermissions()
  const directory = useRegistrationDirectory()
  const [designation, setDesignation] = useState(application.designation ?? "")
  const [affiliation, setAffiliation] = useState(
    application.organization_affiliation_confirmed === true
  )
  const [reason, setReason] = useState(application.reason)
  const [supporting, setSupporting] = useState<File | null>(null)
  const [savedUploads, setSavedUploads] = useState<Record<string, string>>({})
  const mutation = useMutation({
    mutationFn: async () => {
      if (!user || !reason.trim())
        throw new Error("Explain why you are applying before resubmitting.")
      if (!supporting && !application.supporting_file_id)
        throw new Error("Add your supporting letter.")
      setRegistrationOwner(user.id)
      const path = `/me/coordinator-applications/${application.id}`
      const current = await registrationRequest<Application>(path)
      if (current.status === "PENDING") return current
      const uploads = { ...savedUploads }
      if (supporting && !uploads.supporting_file_id) {
        uploads.supporting_file_id = await uploadDocument(
          supporting,
          "COORDINATOR_DOCUMENT",
          user.id
        )
        setSavedUploads({ ...uploads })
      }
      await registrationRequest(path, "PATCH", {
        designation: designation.trim() || null,
        ...(application.application_type === "ORGANIZATION"
          ? { organization_affiliation_confirmed: affiliation ? true : null }
          : {}),
        reason: reason.trim(),
        ...uploads,
      })
      return registrationRequest<Application>(`${path}/resubmit`, "POST")
    },
    onSuccess: () => {
      toast.success("Application is awaiting review.")
      onSaved()
    },
  })
  function submit(event: FormEvent) {
    event.preventDefault()
    if (!mutation.isPending) mutation.mutate()
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      <UnsavedChangesGuard
        when={
          !mutation.isSuccess &&
          (designation !== (application.designation ?? "") ||
            affiliation !==
              (application.organization_affiliation_confirmed === true) ||
            reason !== application.reason ||
            Boolean(supporting))
        }
      />
      <p className="text-sm text-muted-foreground">
        Correct the information requested by your reviewer. Existing documents
        are kept unless you choose replacements. The application target stays
        unchanged.
      </p>
      <div className="space-y-2">
        <Label htmlFor="correction-designation">Designation</Label>
        <Input
          id="correction-designation"
          value={designation}
          maxLength={255}
          onChange={(event) => setDesignation(event.target.value)}
          disabled={mutation.isPending}
        />
      </div>
      {application.application_type === "ORGANIZATION" && (
        <div className="flex items-start gap-3">
          <Checkbox
            id="correction-affiliation"
            checked={affiliation}
            onCheckedChange={setAffiliation}
            disabled={mutation.isPending}
          />
          <Label htmlFor="correction-affiliation">
            I am a staff member or part of this Organization / Institution
          </Label>
        </div>
      )}
      <div className="space-y-2">
        <Label htmlFor="correction-reason">Reason for applying</Label>
        <Textarea
          id="correction-reason"
          value={reason}
          maxLength={4000}
          required
          onChange={(event) => setReason(event.target.value)}
          disabled={mutation.isPending}
        />
      </div>
      {access.can("files.upload") && (
        <>
          <DocumentUpload
            id="correction-supporting"
            label="Replace supporting letter"
            file={supporting}
            onChange={(file) => {
              setSupporting(file)
              setSavedUploads((current) => {
                const next = { ...current }
                delete next.supporting_file_id
                return next
              })
            }}
            disabled={mutation.isPending}
          />
        </>
      )}
      {mutation.isError && (
        <p role="alert" className="text-sm text-destructive">
          {mutation.error.message}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button
          type="submit"
          disabled={
            mutation.isPending ||
            !reason.trim() ||
            directory.isPending ||
            directory.isError
          }
        >
          Save and resubmit
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={mutation.isPending}
          onClick={() => confirmLeave(onClose)}
        >
          Keep for now
        </Button>
      </div>
      {directory.isError && (
        <Button
          type="button"
          variant="outline"
          onClick={() => void directory.refetch()}
        >
          Retry application options
        </Button>
      )}
    </form>
  )
}

export function MyCoordinatorApplicationDetailsPage({
  applicationId,
}: {
  applicationId: string
}) {
  const router = useRouter()
  const client = useQueryClient()
  const { data: user } = useCurrentUser()
  const directory = useRegistrationDirectory()
  const query = useMyApplication(applicationId)
  const viewing = query.data
  const [editing, setEditing] = useState<string | null>(null)

  function refresh() {
    return Promise.all([
      client.invalidateQueries({
        queryKey: ["my-coordinator-applications", user?.id],
      }),
      client.invalidateQueries({ queryKey: ["onboarding", user?.id] }),
      client.invalidateQueries({ queryKey: userQueryKeys.current() }),
      client.invalidateQueries({
        queryKey: [...userQueryKeys.all, "portfolio", user?.id],
      }),
    ])
  }

  function saveDetails(application: Application) {
    client.setQueryData(myApplicationKey(user?.id, applicationId), application)
  }

  const { cancellationDialog, requestCancellation } =
    useApplicationCancellation()

  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <CatalogEditorSection
        wide
        title="Coordinator application"
        description="View your submitted information and application status."
        icon={ClipboardList}
        onClose={() => router.push(myCoordinatorApplicationsPath)}
      >
        {query.isError ? (
          <div role="alert" className="space-y-3">
            <p>{query.error.message}</p>
            <Button variant="outline" onClick={() => void query.refetch()}>
              Try again
            </Button>
          </div>
        ) : !viewing ? (
          <Skeleton className="h-48 w-full" aria-label="Loading application" />
        ) : (
          <div className="grid min-w-0 items-start gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(360px,1fr)]">
            <CoordinatorDocumentPreview
              id={viewing.id}
              supportingFileId={viewing.supporting_file_id}
              pseaFileId={viewing.psea_certificate_file_id}
              version={viewing.updated_at ?? viewing.submitted_at ?? viewing.id}
            />
            <div className="min-w-0 space-y-6 rounded-xl border bg-card p-5">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b pb-4">
                <div>
                  <h2 className="font-semibold">
                    {viewing.application_type === "ORGANIZATION"
                      ? "Cluster Coordinator"
                      : "Dzongkhag Coordinator"}
                  </h2>
                  <p className="mt-1 text-sm text-muted-foreground">
                    {formatDate(viewing.submitted_at)
                      ? `Submitted ${formatDate(viewing.submitted_at)}`
                      : "Submitted for review"}
                  </p>
                </div>
                <StatusBadge>
                  {viewing.status === "APPROVED"
                    ? "Application approved"
                    : workflowLabel(viewing.status)}
                </StatusBadge>
              </div>
              {viewing.status === "APPROVED" && (
                <div className="space-y-3">
                  {viewing.psea_status && (
                    <p className="text-sm text-muted-foreground">
                      {viewing.psea_status === "PENDING"
                        ? "Your PSEA certificate is awaiting review."
                        : viewing.psea_status === "APPROVED"
                          ? "PSEA certificate approved."
                          : viewing.psea_status === "REVISION_REQUIRED"
                            ? "Changes requested for your PSEA certificate. Upload a revised certificate."
                            : "PSEA certificate rejected. Management access remains unavailable for this appointment."}
                    </p>
                  )}
                  {viewing.psea_review_comment && (
                    <p className="text-sm break-words whitespace-pre-wrap">
                      {viewing.psea_review_comment}
                    </p>
                  )}
                  {(!viewing.psea_status ||
                    viewing.psea_status === "REVISION_REQUIRED") && (
                    <PseaSubmission
                      key={viewing.psea_version}
                      applicationId={viewing.id}
                      onSaved={(application) => {
                        saveDetails(application)
                        void refresh()
                      }}
                    />
                  )}
                </div>
              )}
              {viewing.review_comment && (
                <section className="space-y-1">
                  <h3 className="text-sm font-semibold">Reviewer feedback</h3>
                  <p className="text-sm [overflow-wrap:anywhere] whitespace-pre-wrap">
                    {viewing.review_comment}
                  </p>
                </section>
              )}
              {editing === viewing.id ? (
                <ApplicationCorrections
                  application={viewing}
                  onSaved={() => {
                    setEditing(null)
                    router.push(myCoordinatorApplicationsPath)
                    void refresh()
                  }}
                  onClose={() => setEditing(null)}
                />
              ) : (
                <>
                  <section className="space-y-4">
                    <h3 className="font-semibold">Application details</h3>
                    <dl className="grid gap-x-6 gap-y-4 text-sm sm:grid-cols-2">
                      <div className="space-y-1">
                        <dt className="text-muted-foreground">
                          {viewing.application_type === "ORGANIZATION"
                            ? "Organization / Institution"
                            : "Dzongkhag"}
                        </dt>
                        <dd>
                          {viewing.application_type === "ORGANIZATION" ? (
                            viewing.organization_id ? (
                              <OrganizationName id={viewing.organization_id} />
                            ) : (
                              "Organization / Institution request pending"
                            )
                          ) : (
                            (directory.data?.districts.find(
                              (district) =>
                                district.id === viewing.administrative_area_id
                            )?.name ?? "Not available")
                          )}
                        </dd>
                      </div>
                      <div className="space-y-1">
                        <dt className="text-muted-foreground">
                          Designation / position
                        </dt>
                        <dd>{viewing.designation || "Not provided"}</dd>
                      </div>
                      {viewing.application_type === "ORGANIZATION" && (
                        <div className="space-y-1">
                          <dt className="text-muted-foreground">
                            Organization / Institution affiliation
                          </dt>
                          <dd>
                            {viewing.organization_affiliation_confirmed
                              ? "Confirmed by applicant"
                              : "Not indicated"}
                          </dd>
                        </div>
                      )}
                    </dl>
                    <div className="space-y-1 text-sm">
                      <h4 className="text-muted-foreground">
                        Reason for applying
                      </h4>
                      <p className="[overflow-wrap:anywhere] whitespace-pre-wrap">
                        {viewing.reason}
                      </p>
                    </div>
                  </section>
                  {viewing.organization_registration_request_id &&
                    !viewing.organization_id && (
                      <p className="text-sm text-muted-foreground">
                        This appointment depends on a separate Organization /
                        Institution request being approved.
                      </p>
                    )}
                  {["PENDING", "REVISION_REQUIRED"].includes(
                    viewing.status
                  ) && (
                    <div className="flex flex-wrap justify-end gap-2 border-t pt-4">
                      <Button
                        variant="outline"
                        onClick={() => requestCancellation(viewing.id)}
                      >
                        Cancel application
                      </Button>
                      {viewing.status === "REVISION_REQUIRED" &&
                        canApplyAsCoordinator(user?.role_codes ?? []) && (
                          <Button onClick={() => setEditing(viewing.id)}>
                            Make requested corrections
                          </Button>
                        )}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        )}
      </CatalogEditorSection>
      {cancellationDialog}
    </main>
  )
}
