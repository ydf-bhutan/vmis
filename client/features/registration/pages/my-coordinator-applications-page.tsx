"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ClipboardList, EllipsisVertical } from "lucide-react"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { toast } from "sonner"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { CoordinatorDocumentPreview } from "@/features/coordinators/components/coordinator-document-preview"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { TableCell, TableRow } from "@/components/ui/table"
import {
  FilterBar,
  RecordsTable,
} from "@/features/management/components/management-layout"
import { OrganizationName } from "@/features/management/components/management-selectors"
import {
  ActionMenu,
  Choice,
} from "@/features/management/components/workflow-ui"
import { useRouter } from "next/navigation"
import { Skeleton } from "@/components/ui/skeleton"
import { Input } from "@/components/ui/input"
import { Checkbox } from "@/components/ui/checkbox"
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
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { usePortfolio } from "@/features/portfolios/hooks"
import { missingCoordinatorProfileFields } from "../lib/coordinator-profile"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { coordinatorDetailsHref } from "@/features/portfolios/lib/profile-paths"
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

function ApprovedPseaUpload({
  application,
  onUploaded,
}: {
  application: Application
  onUploaded: (application: Application) => void
}) {
  const { data: user } = useCurrentUser()
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  async function upload() {
    if (!user || !file || busy) return
    setBusy(true)
    setError("")
    try {
      setRegistrationOwner(user.id)
      const fileId = await uploadDocument(file, "COORDINATOR_DOCUMENT", user.id)
      const saved = await registrationRequest<Application>(
        `/me/coordinator-applications/${application.id}/psea-certificate?file_id=${encodeURIComponent(fileId)}`,
        "POST"
      )
      onUploaded(saved)
      toast.success("PSEA test certificate uploaded.")
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Upload failed.")
    } finally {
      setBusy(false)
    }
  }
  if (application.psea_certificate_file_id) return null
  return (
    <section className="space-y-3 border-t pt-4">
      <h3 className="font-semibold">PSEA test certificate</h3>
      <p className="text-sm text-muted-foreground">
        Your coordinator application is approved. Upload your certificate to
        complete your coordinator documents.
      </p>
      <DocumentUpload
        id={`approved-psea-${application.id}`}
        label="PSEA test certificate"
        file={file}
        onChange={setFile}
        disabled={busy}
      />
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <Button
        type="button"
        disabled={!file || busy}
        loading={busy}
        onClick={() => void upload()}
      >
        Upload certificate
      </Button>
    </section>
  )
}

export function MyCoordinatorApplicationsPage() {
  const router = useRouter()
  const { data: user } = useCurrentUser()
  const portfolio = usePortfolio()
  const directory = useRegistrationDirectory()
  const [choosing, setChoosing] = useState(false)
  const [page, setPage] = useState(1)
  const [statusFilter, setStatusFilter] = useState("")
  const [typeFilter, setTypeFilter] = useState("")
  const query = useMyApplications(page, {
    status: statusFilter,
    applicationType: typeFilter,
  })
  const drafts = useMyApplicationDrafts()
  const client = useQueryClient()
  const [editing, setEditing] = useState<string | null>(null)
  const [viewing, setViewing] = useState<Application | null>(null)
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
  const activeFilters =
    Number(Boolean(statusFilter)) + Number(Boolean(typeFilter))
  const filteredDrafts = (drafts.data ?? []).filter(
    (draft) =>
      (!statusFilter || statusFilter === "DRAFT") &&
      (!typeFilter ||
        typeFilter ===
          (draft.kind === "cluster" ? "ORGANIZATION" : "ADMINISTRATIVE_AREA"))
  )
  const noResults =
    query.isSuccess &&
    drafts.isSuccess &&
    page === 1 &&
    query.data.meta.total_items === 0 &&
    filteredDrafts.length === 0
  const showEmptyActions =
    !activeFilters &&
    query.isSuccess &&
    drafts.isSuccess &&
    page === 1 &&
    query.data.meta.total_items === 0 &&
    !query.data.data.length &&
    !drafts.data.length
  const showEmptyState = showEmptyActions
  const lastApplicationPage = Math.max(1, query.data?.meta.total_pages ?? 1)
  const pageOutOfRange = Boolean(query.data && page > lastApplicationPage)
  const missing = portfolio.data
    ? missingCoordinatorProfileFields(portfolio.data.profile)
    : []
  const needsVerification = Boolean(
    portfolio.data &&
    directory.data?.policies.coordinator_email_verification_required &&
    !portfolio.data.eligibility.email_verified
  )
  const canApply = Boolean(
    portfolio.data &&
    directory.data &&
    !portfolio.isError &&
    !directory.isError &&
    !needsVerification
  )
  const applicationActions = (
    <Button disabled={!canApply} onClick={() => setChoosing(true)}>
      Apply as a coordinator
    </Button>
  )
  if (viewing)
    return (
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
        <CatalogEditorSection
          wide
          title="Coordinator application"
          description="View your submitted information and application status."
          icon={ClipboardList}
          onClose={() => {
            setViewing(null)
            setEditing(null)
          }}
        >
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
                <StatusBadge>{workflowLabel(viewing.status)}</StatusBadge>
              </div>
              {viewing.review_comment && (
                <section className="space-y-1">
                  <h3 className="text-sm font-semibold">Reviewer feedback</h3>
                  <p className="text-sm [overflow-wrap:anywhere] whitespace-pre-wrap">
                    {viewing.review_comment}
                  </p>
                </section>
              )}
              {viewing.status === "APPROVED" &&
                !viewing.psea_certificate_file_id && (
                  <ApprovedPseaUpload
                    application={viewing}
                    onUploaded={(application) => {
                      setViewing(application)
                      void refresh()
                    }}
                  />
                )}
              {editing === viewing.id ? (
                <ApplicationCorrections
                  application={viewing}
                  onSaved={() => {
                    setEditing(null)
                    setViewing(null)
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
                  <div className="flex flex-wrap justify-end gap-2 border-t pt-4">
                    {["PENDING", "REVISION_REQUIRED"].includes(
                      viewing.status
                    ) && (
                      <Button
                        variant="outline"
                        onClick={() => {
                          setCancelled(viewing)
                          setViewing(null)
                        }}
                      >
                        Cancel application
                      </Button>
                    )}
                    {viewing.status === "REVISION_REQUIRED" && (
                      <Button onClick={() => setEditing(viewing.id)}>
                        Make requested corrections
                      </Button>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
        </CatalogEditorSection>
      </main>
    )
  return (
    <main className="mx-auto w-full max-w-[1500px] space-y-6 p-5 sm:p-7 lg:p-8">
      <header>
        <PageTitle icon={ClipboardList}>My coordinator applications</PageTitle>
        <p className="mt-1 max-w-3xl text-sm text-muted-foreground">
          Apply for a coordinator appointment, continue a saved draft, or
          respond to reviewer feedback.
        </p>
      </header>

      {(portfolio.isError || directory.isError) && (
        <div role="alert" className="flex flex-wrap items-center gap-3 text-sm">
          <p>Unable to check application requirements.</p>
          <Button
            variant="outline"
            onClick={() => {
              void portfolio.refetch()
              void directory.refetch()
            }}
          >
            Try again
          </Button>
        </div>
      )}
      {portfolio.data && needsVerification && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border bg-card p-5">
          <div className="space-y-1">
            <h2 className="text-sm font-semibold">
              Verify your email before applying
            </h2>
            <p className="text-sm text-muted-foreground">
              Verify your email before applying.
            </p>
          </div>
          <Button
            variant="outline"
            nativeButton={false}
            role="link"
            render={<Link href="/dashboard/profile" />}
          >
            Go to my profile
          </Button>
        </div>
      )}
      <Dialog open={choosing} onOpenChange={setChoosing}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Choose a coordinator role</DialogTitle>
            <DialogDescription>
              {missing.length
                ? "Choose a role, then add your missing personal details to continue."
                : "Select where you would like to support volunteers."}
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-3">
            <Button
              variant="outline"
              className="h-auto justify-start p-4 text-left whitespace-normal"
              nativeButton={false}
              role="link"
              render={
                <Link
                  href={
                    missing.length
                      ? coordinatorDetailsHref(
                          "cluster",
                          !missing.includes("first name")
                        )
                      : coordinatorApplicationPaths.cluster
                  }
                />
              }
            >
              <span>
                <span className="block font-medium">Cluster Coordinator</span>
                <span className="mt-1 block font-normal text-muted-foreground">
                  Coordinate an Organization / Institution.
                </span>
              </span>
            </Button>
            <Button
              variant="outline"
              className="h-auto justify-start p-4 text-left whitespace-normal"
              nativeButton={false}
              role="link"
              render={
                <Link
                  href={
                    missing.length
                      ? coordinatorDetailsHref(
                          "dzongkhag",
                          !missing.includes("first name")
                        )
                      : coordinatorApplicationPaths.dzongkhag
                  }
                />
              }
            >
              <span>
                <span className="block font-medium">Dzongkhag Coordinator</span>
                <span className="mt-1 block font-normal text-muted-foreground">
                  Coordinate a Dzongkhag.
                </span>
              </span>
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {!showEmptyActions && (
        <FilterBar
          activeCount={activeFilters}
          onClear={() => {
            setStatusFilter("")
            setTypeFilter("")
            setPage(1)
          }}
          onRefresh={() => {
            void query.refetch()
            void drafts.refetch()
          }}
          refreshing={query.isFetching || drafts.isFetching}
          action={applicationActions}
        >
          <Choice
            label="Status"
            value={statusFilter || "all"}
            onChange={(value) => {
              setStatusFilter(value === "all" ? "" : value)
              setPage(1)
            }}
            options={[
              { value: "all", label: "Status" },
              { value: "DRAFT", label: "Draft" },
              { value: "PENDING", label: "Pending" },
              { value: "REVISION_REQUIRED", label: "Changes requested" },
              { value: "APPROVED", label: "Approved" },
              { value: "REJECTED", label: "Rejected" },
              { value: "CANCELLED", label: "Cancelled" },
            ]}
          />
          <Choice
            label="Application type"
            value={typeFilter || "all"}
            onChange={(value) => {
              setTypeFilter(value === "all" ? "" : value)
              setPage(1)
            }}
            options={[
              { value: "all", label: "All types" },
              { value: "ORGANIZATION", label: "Cluster Coordinator" },
              { value: "ADMINISTRATIVE_AREA", label: "Dzongkhag Coordinator" },
            ]}
          />
        </FilterBar>
      )}

      {drafts.isError && (
        <div role="alert" className="flex flex-wrap items-center gap-3">
          <p>{drafts.error.message}</p>
          <Button variant="outline" onClick={() => void drafts.refetch()}>
            Retry saved drafts
          </Button>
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
      {(drafts.isPending || query.isPending) && (
        <div role="status" aria-label="Loading applications">
          <Skeleton className="h-28 w-full" />
        </div>
      )}
      {!(drafts.isPending || query.isPending) &&
        ((page === 1 && Boolean(filteredDrafts.length)) ||
          Boolean(query.data?.data.length)) && (
          <RecordsTable
            headers={["Application", "Date", "Status", "Actions"]}
            footer={
              query.data && query.data.meta.total_pages > 1 ? (
                <DataTablePagination
                  page={page}
                  pageSize={20}
                  totalItems={query.data.meta.total_items}
                  onPageChange={setPage}
                />
              ) : undefined
            }
          >
            {page === 1 &&
              filteredDrafts.map((draft) => (
                <TableRow key={`draft-${draft.id}`}>
                  <TableCell className="font-medium">
                    {draft.kind === "cluster" ? "Cluster" : "Dzongkhag"}{" "}
                    Coordinator
                  </TableCell>
                  <TableCell>
                    <span className="text-muted-foreground">Saved </span>
                    {formatDate(draft.updated_at) ?? "?"}
                  </TableCell>
                  <TableCell>
                    <StatusBadge>Draft</StatusBadge>
                  </TableCell>
                  <TableCell>
                    <ActionMenu
                      name="draft"
                      actions={[
                        {
                          label: "Continue draft",
                          run: () =>
                            router.push(
                              coordinatorApplicationPaths[draft.kind]
                            ),
                        },
                        {
                          label: "Discard draft",
                          destructive: true,
                          run: () => setDiscarded(draft),
                        },
                      ]}
                    />
                  </TableCell>
                </TableRow>
              ))}
            {query.data?.data.map((application) => (
              <TableRow key={`application-${application.id}`}>
                <TableCell className="font-medium">
                  {application.application_type === "ORGANIZATION"
                    ? "Cluster Coordinator"
                    : "Dzongkhag Coordinator"}
                </TableCell>
                <TableCell>
                  <span className="text-muted-foreground">Submitted </span>
                  {formatDate(application.submitted_at) ?? "?"}
                </TableCell>
                <TableCell>
                  <StatusBadge>{workflowLabel(application.status)}</StatusBadge>
                </TableCell>
                <TableCell>
                  <DropdownMenu>
                    <DropdownMenuTrigger
                      render={
                        <Button
                          variant="ghost"
                          size="icon-sm"
                          aria-label="Actions for application"
                        />
                      }
                    >
                      <EllipsisVertical aria-hidden="true" />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end" className="w-max min-w-48">
                      <DropdownMenuItem
                        onClick={() => {
                          setEditing(null)
                          setViewing(application)
                        }}
                      >
                        View details
                      </DropdownMenuItem>
                      {["PENDING", "REVISION_REQUIRED"].includes(
                        application.status
                      ) && (
                        <DropdownMenuItem
                          variant="destructive"
                          onClick={() => setCancelled(application)}
                        >
                          Cancel application
                        </DropdownMenuItem>
                      )}
                    </DropdownMenuContent>
                  </DropdownMenu>
                </TableCell>
              </TableRow>
            ))}
          </RecordsTable>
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
          title="Apply to become a coordinator"
          description="Cluster Coordinators support volunteers at a school or Organization / Institution. Dzongkhag Coordinators support coordination across a Dzongkhag. Your appointment is reviewed separately from your volunteer profile."
          filtered={false}
          onReset={() => undefined}
          createAction={applicationActions}
        />
      )}
      {activeFilters > 0 && noResults && (
        <ListEmptyState
          icon={ClipboardList}
          title="No matching applications"
          description="Try another status or application type."
          filtered
          onReset={() => {
            setStatusFilter("")
            setTypeFilter("")
            setPage(1)
          }}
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
