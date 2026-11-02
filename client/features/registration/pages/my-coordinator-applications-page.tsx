"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ClipboardList } from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader } from "@/components/ui/card"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import { Skeleton } from "@/components/ui/skeleton"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  AlertDialog,
  AlertDialogPortal,
  AlertDialogBackdrop,
  AlertDialogPopup,
  AlertDialogTitle,
  AlertDialogDescription,
} from "@/components/ui/alert-dialog"
import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { workflowLabel } from "@/features/management/lib/workflow"
import {
  registrationRequest,
  uploadDocument,
  setRegistrationOwner,
} from "../api/registration-api"
import { DocumentUpload } from "../components/document-upload"
import {
  useMyApplications,
  useMyApplicationDrafts,
} from "../hooks/use-my-onboarding"
import { coordinatorApplicationPaths } from "../data/registration-paths"
import { useRegistrationDirectory } from "../hooks/use-registration-directory"
import type { Application } from "../types/api"
import type { SavedApplicationDraft } from "../types/coordinator-application"

function formatDate(value?: string | null) {
  if (!value) return null
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return null
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(date)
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
  const [reason, setReason] = useState(application.reason)
  const [experience, setExperience] = useState(application.experience ?? "")
  const [supporting, setSupporting] = useState<File | null>(null)
  const [psea, setPsea] = useState<File | null>(null)
  const [savedUploads, setSavedUploads] = useState<Record<string, string>>({})
  const mutation = useMutation({
    mutationFn: async () => {
      if (!user || !reason.trim())
        throw new Error("Explain why you are applying before resubmitting.")
      if (
        directory.data?.policies.coordinator_documents_required &&
        !supporting &&
        !application.supporting_file_id
      )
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
      if (psea && !uploads.psea_certificate_file_id) {
        uploads.psea_certificate_file_id = await uploadDocument(
          psea,
          "COORDINATOR_DOCUMENT",
          user.id
        )
        setSavedUploads({ ...uploads })
      }
      await registrationRequest(path, "PATCH", {
        designation: designation.trim() || null,
        reason: reason.trim(),
        experience: experience.trim() || null,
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
      <div className="space-y-2">
        <Label htmlFor="correction-experience">Relevant experience</Label>
        <Textarea
          id="correction-experience"
          value={experience}
          maxLength={4000}
          onChange={(event) => setExperience(event.target.value)}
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
          <DocumentUpload
            id="correction-psea"
            label="Replace PSEA certificate"
            file={psea}
            onChange={(file) => {
              setPsea(file)
              setSavedUploads((current) => {
                const next = { ...current }
                delete next.psea_certificate_file_id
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
          onClick={onClose}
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

export function MyCoordinatorApplicationsPage() {
  const { data: user } = useCurrentUser()
  const [page, setPage] = useState(1)
  const query = useMyApplications(page)
  const drafts = useMyApplicationDrafts()
  const client = useQueryClient()
  const [editing, setEditing] = useState<string | null>(null)
  const [cancelled, setCancelled] = useState<Application | null>(null)
  const [discarded, setDiscarded] = useState<SavedApplicationDraft | null>(null)
  const discard = useMutation({
    mutationFn: (draft: SavedApplicationDraft) => {
      if (!user) throw new Error("Sign in again to continue.")
      setRegistrationOwner(user.id)
      return registrationRequest(
        `/me/coordinator-application-drafts/${draft.id}?version=${draft.version}`,
        "DELETE"
      )
    },
    onSuccess: async () => {
      setDiscarded(null)
      await client.invalidateQueries({
        queryKey: ["my-coordinator-drafts", user?.id],
      })
      toast.success("Draft discarded.")
    },
  })
  async function refresh() {
    await client.invalidateQueries({
      queryKey: ["my-coordinator-applications"],
    })
    await client.invalidateQueries({ queryKey: ["onboarding"] })
  }
  const cancel = useMutation({
    mutationFn: (id: string) => {
      if (!user) throw new Error("Sign in again to continue.")
      setRegistrationOwner(user.id)
      return registrationRequest(
        `/me/coordinator-applications/${id}/cancel`,
        "POST"
      )
    },
    onSuccess: async () => {
      setCancelled(null)
      await refresh()
      toast.success("Application cancelled.")
    },
  })
  const showEmptyActions =
    query.isSuccess &&
    drafts.isSuccess &&
    page === 1 &&
    query.data.meta.total_items === 0 &&
    !query.data.data.length &&
    !drafts.data.length
  const showEmptyState = showEmptyActions
  const lastApplicationPage = Math.max(1, query.data?.meta.total_pages ?? 1)
  const pageOutOfRange = Boolean(query.data && page > lastApplicationPage)
  const applicationActions = (
    <>
      <Button
        nativeButton={false}
        variant="outline"
        render={<Link href={coordinatorApplicationPaths.cluster} />}
      >
        Apply as a Cluster Coordinator
      </Button>
      <Button
        nativeButton={false}
        variant="outline"
        render={<Link href={coordinatorApplicationPaths.dzongkhag} />}
      >
        Apply as a Dzongkhag Coordinator
      </Button>
    </>
  )
  return (
    <main className="mx-auto w-full max-w-[1500px] space-y-6 p-5 sm:p-7 lg:p-8">
      <header>
        <PageTitle icon={ClipboardList}>My coordinator applications</PageTitle>
        <p className="mt-1 max-w-3xl text-sm text-muted-foreground">
          Apply for a coordinator appointment, continue a saved draft, or
          respond to reviewer feedback. Volunteer participation is managed
          separately in{" "}
          <Button
            nativeButton={false}
            render={<Link href="/dashboard/profile" />}
            variant="link"
            className="h-auto px-0 py-0 text-sm"
          >
            My profile
          </Button>
          .
        </p>
      </header>

      {!showEmptyActions && (
        <ListToolbar
          actions={applicationActions}
          aria-label="Coordinator application actions"
        />
      )}

      {drafts.isError && (
        <div role="alert" className="flex flex-wrap items-center gap-3">
          <p>{drafts.error.message}</p>
          <Button variant="outline" onClick={() => void drafts.refetch()}>
            Retry saved drafts
          </Button>
        </div>
      )}
      {drafts.isPending && (
        <div className="space-y-3" role="status" aria-label="Loading drafts">
          <Skeleton className="h-24 w-full" />
        </div>
      )}
      {Boolean(drafts.data?.length) && (
        <section className="space-y-3" aria-labelledby="saved-drafts-heading">
          <div>
            <h2 id="saved-drafts-heading" className="text-lg font-semibold">
              Saved drafts
            </h2>
            <p className="text-sm text-muted-foreground">
              Drafts are private and are not sent for review until you submit.
            </p>
          </div>
          {drafts.data?.map((draft) => (
            <Card key={draft.id} size="sm">
              <CardHeader className="flex flex-row items-start justify-between gap-3">
                <div className="min-w-0 space-y-1">
                  <h3 className="leading-snug font-medium">
                    {draft.kind === "cluster" ? "Cluster" : "Dzongkhag"}{" "}
                    Coordinator
                  </h3>
                  <p className="text-sm text-muted-foreground">
                    {draft.step === "review"
                      ? "Ready to review and submit"
                      : `Next: ${draft.step === "scope" ? (draft.kind === "cluster" ? "choose an Organization / Institution" : "choose a Dzongkhag") : draft.step === "details" ? "check your details" : "complete your application"}`}
                    {formatDate(draft.updated_at)
                      ? ` · Saved ${formatDate(draft.updated_at)}`
                      : ""}
                  </p>
                </div>
                <StatusBadge>Draft</StatusBadge>
              </CardHeader>
              <CardContent className="flex flex-wrap items-center gap-2">
                <Button
                  nativeButton={false}
                  render={
                    <Link href={coordinatorApplicationPaths[draft.kind]} />
                  }
                >
                  Continue draft
                </Button>
                <Button
                  variant="ghost"
                  disabled={discard.isPending}
                  onClick={() => setDiscarded(draft)}
                >
                  Discard draft
                </Button>
              </CardContent>
            </Card>
          ))}
        </section>
      )}

      {query.isPending && (
        <div
          className="space-y-3"
          role="status"
          aria-label="Loading applications"
        >
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
        </div>
      )}
      {query.isError && (
        <div role="alert" className="flex flex-wrap items-center gap-3">
          <p>{query.error.message}</p>
          <Button variant="outline" onClick={() => void query.refetch()}>
            Retry applications
          </Button>
        </div>
      )}
      {Boolean(query.data?.data.length) && (
        <section
          className="space-y-3"
          aria-labelledby="submitted-applications-heading"
        >
          <div>
            <h2
              id="submitted-applications-heading"
              className="text-lg font-semibold"
            >
              Submitted applications
            </h2>
            <p className="text-sm text-muted-foreground">
              Check the status or respond to requested corrections.
            </p>
          </div>
          {query.data?.data.map((application) => (
            <Card key={application.id} size="sm">
              <CardHeader className="flex flex-row items-start justify-between gap-3">
                <div className="min-w-0 space-y-1">
                  <h3 className="leading-snug font-medium">
                    {application.application_type === "ORGANIZATION"
                      ? "Cluster Coordinator"
                      : "Dzongkhag Coordinator"}
                  </h3>
                  <p className="text-sm text-muted-foreground">
                    {formatDate(application.submitted_at)
                      ? `Submitted ${formatDate(application.submitted_at)}`
                      : "Submitted for review"}
                  </p>
                </div>
                <StatusBadge>{workflowLabel(application.status)}</StatusBadge>
              </CardHeader>
              <CardContent className="space-y-4">
                {application.review_comment && (
                  <div className="border-l-2 border-border pl-3 text-sm">
                    <p className="font-medium">Reviewer feedback</p>
                    <p className="mt-1 [overflow-wrap:anywhere] whitespace-pre-wrap text-muted-foreground">
                      {application.review_comment}
                    </p>
                  </div>
                )}
                {application.organization_registration_request_id &&
                  !application.organization_id && (
                    <p className="text-sm text-muted-foreground">
                      This appointment depends on a separate Organization /
                      Institution request being approved.
                    </p>
                  )}
                {editing === application.id ? (
                  <ApplicationCorrections
                    application={application}
                    onSaved={() => {
                      setEditing(null)
                      void refresh()
                    }}
                    onClose={() => setEditing(null)}
                  />
                ) : (
                  <>
                    <Accordion>
                      <AccordionItem
                        value="application-statement"
                        className="border-0"
                      >
                        <AccordionTrigger className="w-fit gap-3 py-1 text-sm text-muted-foreground">
                          View your application statement
                        </AccordionTrigger>
                        <AccordionContent className="max-w-3xl">
                          <p className="[overflow-wrap:anywhere] whitespace-pre-wrap">
                            {application.reason}
                          </p>
                        </AccordionContent>
                      </AccordionItem>
                    </Accordion>
                    <div className="flex flex-wrap gap-2">
                      {application.status === "REVISION_REQUIRED" && (
                        <Button onClick={() => setEditing(application.id)}>
                          Make requested corrections
                        </Button>
                      )}
                      {["PENDING", "REVISION_REQUIRED"].includes(
                        application.status
                      ) && (
                        <Button
                          variant="outline"
                          onClick={() => setCancelled(application)}
                        >
                          Cancel application
                        </Button>
                      )}
                    </div>
                  </>
                )}
              </CardContent>
            </Card>
          ))}
          {query.data && (
            <DataTablePagination
              page={page}
              pageSize={20}
              totalItems={query.data.meta.total_items}
              onPageChange={setPage}
            />
          )}
        </section>
      )}

      {pageOutOfRange && (
        <div className="flex flex-wrap items-center gap-3">
          <p className="text-sm text-muted-foreground">
            There are no applications on this page. The list may have changed
            since you last viewed it.
          </p>
          <Button
            variant="outline"
            onClick={() => setPage(lastApplicationPage)}
          >
            Go to the last available page
          </Button>
        </div>
      )}

      {showEmptyState && (
        <ListEmptyState
          icon={ClipboardList}
          title="Choose a coordinator appointment to apply for"
          description="Cluster Coordinators support volunteers at a school or Organization / Institution. Dzongkhag Coordinators support coordination across a Dzongkhag. Your appointment is reviewed separately from your volunteer profile."
          filtered={false}
          onReset={() => undefined}
          createAction={applicationActions}
        />
      )}
      <AlertDialog
        open={discarded !== null}
        onOpenChange={(open) => {
          if (!open && !discard.isPending) setDiscarded(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Discard this draft?</AlertDialogTitle>
            <AlertDialogDescription>
              Your unsent application details will be removed. Your profile,
              submitted applications and any separate Organization / Institution
              requests remain available.
            </AlertDialogDescription>
            {discard.isError && <p role="alert">{discard.error.message}</p>}
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={discard.isPending}
                onClick={() => setDiscarded(null)}
              >
                Keep draft
              </Button>
              <Button
                variant="destructive"
                disabled={discard.isPending}
                onClick={() => discarded && discard.mutate(discarded)}
              >
                Discard draft
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
      <AlertDialog
        open={cancelled !== null}
        onOpenChange={(open) => {
          if (!open && !cancel.isPending) setCancelled(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Cancel this application?</AlertDialogTitle>
            <AlertDialogDescription>
              This ends the current application. Your account and volunteer
              participation remain available.
            </AlertDialogDescription>
            {cancel.isError && <p role="alert">{cancel.error.message}</p>}
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={cancel.isPending}
                onClick={() => setCancelled(null)}
              >
                Keep application
              </Button>
              <Button
                variant="destructive"
                disabled={cancel.isPending}
                onClick={() => cancelled && cancel.mutate(cancelled.id)}
              >
                Cancel application
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
