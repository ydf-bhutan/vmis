"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { Building2, Plus } from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { ToolbarFilter } from "@/components/toolbar-filter"
import { ListEmptyState } from "@/components/empty-state"
import { FilterBar } from "@/features/management/components/management-layout"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs"
import {
  AlertDialog,
  AlertDialogPortal,
  AlertDialogBackdrop,
  AlertDialogPopup,
  AlertDialogTitle,
  AlertDialogDescription,
} from "@/components/ui/alert-dialog"
import {
  Choice,
  SearchField,
} from "@/features/management/components/workflow-ui"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  OwnerMembershipTable,
  OwnerOrganizationRequestsTable,
  OwnOrganizationsTable,
} from "../components/owner-organization-tables"
import { QueryState } from "@/features/locations/components/management-controls"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { isTransientApiError } from "@/lib/api/http"
import type { ProfileApplication } from "@/features/portfolios/lib/profile-paths"
import { ownerOrganizationFormHref } from "../lib/owner-paths"
import { managementError } from "@/features/management/lib/workflow"
import { useRefreshOwnOrganizations } from "../hooks/use-refresh-own-organizations"
import {
  myMemberships,
  myOrganizations,
  myCoordinatorAreas,
  myOrganizationRequests,
  membershipAction,
  organizationOwnerKey,
  type OwnMembership,
  type OwnMembershipStatus,
  type OwnOrganizationRequestStatus,
} from "../api/owner-api"

export function MyOrganizationsPage({
  application,
  initialTab = "memberships",
}: {
  application?: ProfileApplication
  initialTab?: "memberships" | "requests"
}) {
  const { data: user } = useCurrentUser()
  const router = useRouter()
  const ownerId = user?.id ?? ""
  const editable = user?.permissions.includes("profile.update") ?? false
  const dzongkhagCoordinator =
    user?.role_codes?.includes("DZONGKHAG_COORDINATOR") ?? false
  const [tab, setTab] = useState(initialTab)
  const [current, setCurrent] = useState(true)
  const [memberPage, setMemberPage] = useState(1)
  const [areaPage, setAreaPage] = useState(1)
  const [memberSearch, setMemberSearch] = useState("")
  const [memberStatus, setMemberStatus] = useState<OwnMembershipStatus | "">("")
  const [requestPage, setRequestPage] = useState(1)
  const [requestSearch, setRequestSearch] = useState("")
  const [requestStatus, setRequestStatus] = useState<
    OwnOrganizationRequestStatus | ""
  >("")
  const debouncedRequestSearch = useDebouncedValue(requestSearch.trim())
  const debouncedMemberSearch = useDebouncedValue(memberSearch.trim())
  const requestSearchTerm = requestSearch.trim() ? debouncedRequestSearch : ""
  const memberSearchTerm = memberSearch.trim() ? debouncedMemberSearch : ""
  const requestSearchPending = requestSearch.trim() !== requestSearchTerm
  const memberSearchPending = memberSearch.trim() !== memberSearchTerm
  const [confirmation, setConfirmation] = useState<{
    row: OwnMembership
    action: "leave" | "make-primary"
  } | null>(null)
  const refresh = useRefreshOwnOrganizations(ownerId)
  const memberships = useQuery({
    queryKey: [
      ...organizationOwnerKey(ownerId),
      "memberships",
      current,
      memberPage,
      memberSearchTerm,
      memberStatus,
    ],
    queryFn: ({ signal }) =>
      myMemberships(
        memberPage,
        current,
        {
          search: memberSearchTerm || undefined,
          status: memberStatus || undefined,
        },
        signal
      ),
    enabled:
      Boolean(ownerId) &&
      tab === "memberships" &&
      !current &&
      !memberSearchPending,
    refetchInterval: 30_000,
  })
  const organizations = useQuery({
    queryKey: [
      ...organizationOwnerKey(ownerId),
      "combined",
      memberPage,
      memberSearchTerm,
      memberStatus,
    ],
    queryFn: ({ signal }) =>
      myOrganizations(
        memberPage,
        {
          search: memberSearchTerm || undefined,
          status: memberStatus || undefined,
        },
        signal
      ),
    enabled:
      Boolean(ownerId) &&
      tab === "memberships" &&
      current &&
      !memberSearchPending,
    refetchInterval: 30_000,
  })
  const areas = useQuery({
    queryKey: [...organizationOwnerKey(ownerId), "coordinator-areas", areaPage],
    queryFn: ({ signal }) => myCoordinatorAreas(areaPage, signal),
    enabled: Boolean(ownerId) && tab === "memberships" && dzongkhagCoordinator,
    refetchInterval: 30_000,
  })
  const requests = useQuery({
    queryKey: [
      ...organizationOwnerKey(ownerId),
      "requests",
      requestPage,
      requestSearchTerm,
      requestStatus,
    ],
    queryFn: ({ signal }) =>
      myOrganizationRequests(
        requestPage,
        {
          search: requestSearchTerm || undefined,
          status: requestStatus || undefined,
        },
        signal
      ),
    enabled: Boolean(ownerId) && tab === "requests" && !requestSearchPending,
    refetchInterval: 30_000,
  })
  const mutation = useMutation({
    mutationFn: (input: NonNullable<typeof confirmation>) =>
      membershipAction(input.row.id, input.action),
    onSuccess: async (_, input) => {
      toast.success(
        input.action === "make-primary"
          ? "Primary organization / institution updated."
          : input.row.status === "PENDING"
            ? "Join request withdrawn."
            : "You have left the organization / institution."
      )
      setConfirmation(null)
      await refresh()
    },
  })
  const suffix = application ? `?application=${application}` : ""
  const requestRows = requests.data?.data ?? []
  const activeQuery = current ? organizations : memberships
  const membersLoading = memberSearchPending || activeQuery.isPending
  const requestsLoading = requestSearchPending || requests.isPending
  const membersRefreshError =
    activeQuery.isRefetchError && isTransientApiError(activeQuery.error)
  const requestsRefreshError =
    requests.isRefetchError && isTransientApiError(requests.error)
  const membershipsEmpty =
    !membersLoading &&
    (activeQuery.isSuccess || membersRefreshError) &&
    !activeQuery.data?.data.length
  const memberFiltersCount =
    Number(Boolean(memberSearch.trim())) + Number(Boolean(memberStatus))
  const membershipsFilteredEmpty = membershipsEmpty && memberFiltersCount > 0
  const requestsEmpty =
    !requestsLoading &&
    (requests.isSuccess || requestsRefreshError) &&
    !requestRows.length
  const requestFiltersCount =
    Number(Boolean(requestSearch.trim())) + Number(Boolean(requestStatus))
  const requestsFilteredEmpty = requestsEmpty && requestFiltersCount > 0
  if (
    activeQuery.isSuccess &&
    !memberSearchPending &&
    !activeQuery.isFetching &&
    memberPage > Math.max(1, activeQuery.data.meta.total_pages)
  )
    setMemberPage(Math.max(1, activeQuery.data.meta.total_pages))
  const joinAction = editable ? (
    <Button
      nativeButton={false}
      role="link"
      render={<Link href={ownerOrganizationFormHref(application)} />}
    >
      <Plus />
      Join an Organization / Institution
    </Button>
  ) : undefined
  const organizationRequestAction = editable ? (
    <Button
      nativeButton={false}
      role="link"
      render={<Link href={ownerOrganizationFormHref(application, "request")} />}
    >
      <Plus />
      Start an Organization / Institution request
    </Button>
  ) : undefined
  const requestHref = (id: string) =>
    `/dashboard/my-organizations/requests/${id}${suffix}`
  const membershipHref = (id: string) =>
    `/dashboard/my-organizations/memberships/${id}${suffix}`
  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <PageTitle icon={Building2}>My Organizations / Institutions</PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        View your affiliations and coordinator assignments, join existing
        Organizations / Institutions, and track requests to add one.
      </p>
      <Tabs
        className="mt-5 gap-3"
        value={tab}
        onValueChange={(next) => {
          setTab(next)
          const params = new URLSearchParams(window.location.search)
          if (next === "requests") params.set("tab", "requests")
          else params.delete("tab")
          window.history.replaceState(
            null,
            "",
            `${window.location.pathname}${params.size ? `?${params}` : ""}${window.location.hash}`
          )
        }}
      >
        <TabsList
          aria-label="My Organizations / Institutions"
          className="flex-nowrap"
        >
          <TabsTrigger value="memberships" className="shrink-0">
            Memberships
          </TabsTrigger>
          <TabsTrigger value="requests" className="min-w-0">
            Organization / Institution requests
          </TabsTrigger>
        </TabsList>
        <TabsContent value="memberships">
          {dzongkhagCoordinator && (
            <section
              className="mb-4 space-y-3"
              aria-label="Dzongkhag assignments"
            >
              <h2 className="text-base font-semibold">Dzongkhag assignments</h2>
              <QueryState
                loading={areas.isPending}
                error={areas.error}
                retry={() => void areas.refetch()}
              >
                {areas.data?.data.length ? (
                  <div className="space-y-3 rounded-lg border bg-card p-4">
                    {areas.data.data.map((area) => (
                      <div
                        key={area.id}
                        className="flex flex-wrap items-center justify-between gap-3"
                      >
                        <span>{area.name}</span>
                        {user?.permissions.some((permission) =>
                          [
                            "organizations.read",
                            "organizations.read_scoped",
                          ].includes(permission)
                        ) && (
                          <Button
                            variant="outline"
                            size="sm"
                            nativeButton={false}
                            role="link"
                            render={<Link href="/dashboard/organizations" />}
                          >
                            View Organizations / Institutions
                          </Button>
                        )}
                      </div>
                    ))}
                    {areas.data.meta.total_items > 20 && (
                      <DataTablePagination
                        page={areaPage}
                        pageSize={20}
                        totalItems={areas.data.meta.total_items}
                        onPageChange={setAreaPage}
                      />
                    )}
                  </div>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    No active Dzongkhag assignments.
                  </p>
                )}
              </QueryState>
            </section>
          )}
          <FilterBar
            activeCount={memberFiltersCount}
            onClear={() => {
              setMemberSearch("")
              setMemberStatus("")
              setMemberPage(1)
            }}
            onRefresh={() => void activeQuery.refetch()}
            refreshing={memberSearchPending || activeQuery.isFetching}
            action={
              !membershipsEmpty || membershipsFilteredEmpty
                ? joinAction
                : undefined
            }
            primaryControl={
              <SearchField
                label="Search Organizations / Institutions"
                placeholder="Search memberships"
                value={memberSearch}
                onChange={(value) => {
                  setMemberSearch(value)
                  setMemberPage(1)
                }}
              />
            }
          >
            <ToolbarFilter
              label="Membership view"
              displayLabel={current ? "View: Current" : "View: Past"}
              value={current ? "current" : "past"}
              onChange={(value) => {
                setCurrent(value === "current")
                setMemberStatus("")
                setMemberPage(1)
              }}
              options={[
                {
                  value: "current",
                  label: "Current memberships & join requests",
                },
                { value: "past", label: "Past memberships" },
              ]}
            />
            <Choice
              label="Status"
              value={memberStatus || "all"}
              onChange={(value) => {
                setMemberStatus(
                  value === "all" ? "" : (value as OwnMembershipStatus)
                )
                setMemberPage(1)
              }}
              options={[
                { value: "all", label: "Status" },
                ...(current
                  ? [
                      { value: "PENDING", label: "Awaiting approval" },
                      {
                        value: "REVISION_REQUIRED",
                        label: "Changes requested",
                      },
                      { value: "REJECTED", label: "Rejected" },
                      { value: "ACTIVE", label: "Active" },
                    ]
                  : [
                      { value: "INACTIVE", label: "Inactive" },
                      { value: "LEFT", label: "Left" },
                      { value: "REMOVED", label: "Removed" },
                    ]),
              ]}
            />
          </FilterBar>
          <QueryState
            error={
              membersLoading || membersRefreshError ? null : activeQuery.error
            }
            retry={() => void activeQuery.refetch()}
          >
            {membershipsEmpty ? (
              <ListEmptyState
                className="py-8 sm:py-10 [&_[data-slot=empty-header]]:max-w-xl"
                icon={Building2}
                title={
                  membershipsFilteredEmpty
                    ? "No matching memberships"
                    : current
                      ? "No current memberships"
                      : "No past memberships"
                }
                description={
                  membershipsFilteredEmpty
                    ? "Try another search or status, or clear your filters."
                    : current
                      ? "Join an existing organization / institution to request an affiliation. Your request appears here while it is being reviewed."
                      : "Withdrawn requests and previous affiliations will appear here."
                }
                filtered={membershipsFilteredEmpty}
                onReset={() => {
                  setMemberSearch("")
                  setMemberStatus("")
                  setMemberPage(1)
                }}
                createAction={joinAction}
              />
            ) : current ? (
              <OwnOrganizationsTable
                rows={organizations.data?.data ?? []}
                loading={membersLoading}
                hrefFor={membershipHref}
                onOpen={(id) => router.push(membershipHref(id))}
                editable={editable}
                page={memberPage}
                totalItems={organizations.data?.meta.total_items ?? 0}
                onPageChange={setMemberPage}
                onAction={(row, action) => {
                  mutation.reset()
                  setConfirmation({ row, action })
                }}
              />
            ) : (
              <OwnerMembershipTable
                rows={memberships.data?.data ?? []}
                loading={membersLoading}
                hrefFor={membershipHref}
                onOpen={(id) => router.push(membershipHref(id))}
                editable={editable}
                page={memberPage}
                totalItems={memberships.data?.meta.total_items ?? 0}
                onPageChange={setMemberPage}
                onAction={(row, action) => {
                  mutation.reset()
                  setConfirmation({ row, action })
                }}
              />
            )}
          </QueryState>
          {membersRefreshError && !membersLoading && (
            <p role="status" className="mt-2 text-sm text-muted-foreground">
              Could not refresh memberships. Use Refresh records to try again.
            </p>
          )}
        </TabsContent>
        <TabsContent value="requests">
          <FilterBar
            activeCount={requestFiltersCount}
            onClear={() => {
              setRequestSearch("")
              setRequestStatus("")
              setRequestPage(1)
            }}
            onRefresh={() => void requests.refetch()}
            refreshing={requestSearchPending || requests.isFetching}
            action={
              requestsEmpty && !requestsFilteredEmpty
                ? undefined
                : organizationRequestAction
            }
            primaryControl={
              <SearchField
                label="Search Organization / Institution requests"
                placeholder="Search requests"
                value={requestSearch}
                onChange={(value) => {
                  setRequestSearch(value)
                  setRequestPage(1)
                }}
              />
            }
          >
            <Choice
              label="Status"
              value={requestStatus || "all"}
              onChange={(value) => {
                setRequestStatus(
                  value === "all" ? "" : (value as OwnOrganizationRequestStatus)
                )
                setRequestPage(1)
              }}
              options={[
                { value: "all", label: "Status" },
                { value: "PENDING", label: "Awaiting review" },
                { value: "REVISION_REQUIRED", label: "Changes requested" },
                { value: "APPROVED", label: "Approved" },
                { value: "REJECTED", label: "Rejected" },
                { value: "CANCELLED", label: "Cancelled" },
              ]}
            />
          </FilterBar>
          <QueryState
            error={
              requestsLoading || requestsRefreshError ? null : requests.error
            }
            retry={() => void requests.refetch()}
          >
            {requestsEmpty ? (
              <ListEmptyState
                className="py-8 sm:py-10 [&_[data-slot=empty-header]]:max-w-md"
                icon={Building2}
                title={
                  requestsFilteredEmpty
                    ? "No matching requests"
                    : "No organization / institution registration requests"
                }
                description={
                  requestsFilteredEmpty
                    ? "Try another search or status, or clear your filters."
                    : "Requests to add an organization / institution to VMIS appear here with their review status and feedback. To join an existing organization / institution, switch to Memberships."
                }
                filtered={requestsFilteredEmpty}
                onReset={() => {
                  setRequestSearch("")
                  setRequestStatus("")
                  setRequestPage(1)
                }}
                createAction={organizationRequestAction}
              />
            ) : (
              <OwnerOrganizationRequestsTable
                rows={requestRows}
                loading={requestsLoading}
                page={requestPage}
                totalItems={requests.data?.meta.total_items ?? 0}
                onPageChange={setRequestPage}
                hrefFor={requestHref}
                onOpen={(id) => router.push(requestHref(id))}
              />
            )}
          </QueryState>
          {requestsRefreshError && !requestsLoading && (
            <p role="status" className="mt-2 text-sm text-muted-foreground">
              Could not refresh requests. Use Refresh records to try again.
            </p>
          )}
        </TabsContent>
      </Tabs>
      <AlertDialog
        open={Boolean(confirmation)}
        onOpenChange={(open) => {
          if (!open && !mutation.isPending) setConfirmation(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              {confirmation?.action === "make-primary"
                ? "Make this your primary organization / institution?"
                : confirmation?.row.status === "PENDING"
                  ? "Withdraw this join request?"
                  : "Leave this organization / institution?"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {confirmation?.row.organization_name}.{" "}
              {confirmation?.action === "make-primary"
                ? "Your other memberships will remain available."
                : "This affiliation will move to your history. You can request to join again later."}
            </AlertDialogDescription>
            {mutation.isError && (
              <p role="alert" className="text-sm text-destructive">
                {managementError(mutation.error)}
              </p>
            )}
            <div className="flex flex-wrap justify-end gap-3">
              <Button
                variant="outline"
                disabled={mutation.isPending}
                onClick={() => setConfirmation(null)}
              >
                Cancel
              </Button>
              <Button
                variant={
                  confirmation?.action === "leave" ? "destructive" : "default"
                }
                disabled={mutation.isPending}
                onClick={() => {
                  if (confirmation) mutation.mutate(confirmation)
                }}
              >
                {mutation.isPending ? "Saving…" : "Confirm"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
