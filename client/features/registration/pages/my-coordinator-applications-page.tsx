"use client"

import { StatusBadge } from "@/components/ui/status-badge"
import { useState } from "react"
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
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { TableCell, TableRow } from "@/components/ui/table"
import {
  FilterBar,
  RecordsTable,
} from "@/features/management/components/management-layout"
import {
  ActionMenu,
  Choice,
} from "@/features/management/components/workflow-ui"
import { useRouter } from "next/navigation"
import { Skeleton } from "@/components/ui/skeleton"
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
import { canApplyAsCoordinator } from "../lib/participation-step"
import { missingCoordinatorProfileFields } from "../lib/coordinator-profile"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { workflowLabel } from "@/features/management/lib/workflow"
import { coordinatorDetailsHref } from "@/features/portfolios/lib/profile-paths"
import {
  registrationRequest,
  setRegistrationOwner,
} from "../api/registration-api"
import {
  useMyApplications,
  useMyApplicationDrafts,
} from "../hooks/use-my-onboarding"
import {
  coordinatorApplicationPaths,
  myCoordinatorApplicationHref,
} from "../data/registration-paths"
import { useRegistrationDirectory } from "../hooks/use-registration-directory"
import type { SavedApplicationDraft } from "../types/coordinator-application"

import { formatApplicationDate as formatDate } from "../lib/format-application-date"
import { administratorNotice } from "../components/coordinator-applicant-gate"
import { useApplicationCancellation } from "./use-application-cancellation"

const pseaLabels = {
  PENDING: "PSEA awaiting review",
  APPROVED: "PSEA approved",
  REVISION_REQUIRED: "PSEA changes requested",
  REJECTED: "PSEA rejected",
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
  const { cancellationDialog, requestCancellation } =
    useApplicationCancellation()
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
  const administrator = Boolean(
    user && !canApplyAsCoordinator(user.role_codes ?? [])
  )
  const applicationActions = administrator ? undefined : (
    <Button disabled={!canApply} onClick={() => setChoosing(true)}>
      Apply as a coordinator
    </Button>
  )
  return (
    <main className="mx-auto w-full max-w-[1500px] space-y-6 p-5 sm:p-7 lg:p-8">
      <header>
        <PageTitle icon={ClipboardList}>My coordinator applications</PageTitle>
        <p className="mt-1 max-w-3xl text-sm text-muted-foreground">
          {administrator
            ? showEmptyActions
              ? "Coordinator applications are for other account types."
              : "Applications you sent before you became an administrator."
            : "Apply for a coordinator appointment, continue a saved draft, or respond to reviewer feedback."}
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
      {portfolio.data && needsVerification && !administrator && (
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
                        ...(administrator
                          ? []
                          : [
                              {
                                label: "Continue draft",
                                run: () =>
                                  router.push(
                                    coordinatorApplicationPaths[draft.kind]
                                  ),
                              },
                            ]),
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
                  <div className="flex flex-wrap gap-1.5">
                    <StatusBadge>
                      {application.status === "APPROVED"
                        ? "Application approved"
                        : workflowLabel(application.status)}
                    </StatusBadge>
                    {application.status === "APPROVED" && (
                      <StatusBadge>
                        {application.psea_status
                          ? pseaLabels[application.psea_status]
                          : "PSEA submission required"}
                      </StatusBadge>
                    )}
                  </div>
                </TableCell>
                <TableCell>
                  {["PENDING", "REVISION_REQUIRED"].includes(
                    application.status
                  ) ? (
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
                      <DropdownMenuContent
                        align="end"
                        className="w-max min-w-48"
                      >
                        <DropdownMenuItem
                          render={
                            <Link
                              href={myCoordinatorApplicationHref(
                                application.id
                              )}
                            />
                          }
                        >
                          {application.status === "APPROVED" &&
                          (!application.has_psea_certificate ||
                            application.psea_status === "REVISION_REQUIRED")
                            ? "Submit PSEA certificate"
                            : "View details"}
                        </DropdownMenuItem>
                        {["PENDING", "REVISION_REQUIRED"].includes(
                          application.status
                        ) && (
                          <DropdownMenuItem
                            variant="destructive"
                            onClick={() => requestCancellation(application.id)}
                          >
                            Cancel application
                          </DropdownMenuItem>
                        )}
                      </DropdownMenuContent>
                    </DropdownMenu>
                  ) : (
                    <Button
                      variant="outline"
                      nativeButton={false}
                      render={
                        <Link
                          href={myCoordinatorApplicationHref(application.id)}
                        />
                      }
                    >
                      {application.status === "APPROVED" &&
                      (!application.has_psea_certificate ||
                        application.psea_status === "REVISION_REQUIRED")
                        ? "Submit PSEA certificate"
                        : "View details"}
                    </Button>
                  )}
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
          title={
            administrator
              ? administratorNotice.title
              : "Apply to become a coordinator"
          }
          description={
            administrator
              ? administratorNotice.description
              : "Cluster Coordinators support volunteers at a school or Organization / Institution. Dzongkhag Coordinators support coordination across a Dzongkhag. Your appointment is reviewed separately from your volunteer profile."
          }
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
      {cancellationDialog}
    </main>
  )
}
