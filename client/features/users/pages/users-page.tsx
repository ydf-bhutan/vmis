"use client"
import {
  BulkSelectionCell,
  BulkSelectionColumn,
  BulkSelectionHead,
  CatalogBulkActions,
  CatalogBulkProvider,
  type BulkAction,
} from "@/features/catalog-management/components/catalog-bulk-actions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"

import { SearchField } from "@/components/search-field"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useMemo, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import Link from "next/link"
import { UserRoundPlus } from "lucide-react"

import { ListEmptyState } from "@/components/empty-state"
import { StatusCards } from "@/features/management/components/status-cards"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { ToolbarFilter } from "@/components/toolbar-filter"
import {
  DataTableSkeletonFooter,
  DataTableSkeletonRows,
} from "@/components/data-table-skeleton"
import { isTransientApiError } from "@/lib/api/http"
import { Switch } from "@/components/ui/switch"
import {
  Table,
  TableFrame,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { UserStatusBadge } from "@/features/users/components/user-status-badge"
import { UserRowActions } from "@/features/users/components/user-row-actions"
import { useManagedUsers } from "@/features/users/hooks/use-managed-users"
import { updateManagedUserStatus } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import type {
  ManagedUser,
  ManagedUserStatus,
} from "@/features/users/types/managed-user"

type Filter = "ALL" | ManagedUserStatus
const statusName: Record<ManagedUserStatus, string> = {
  ACTIVE: "Active",
  INACTIVE: "Inactive",
  PENDING: "Pending",
}

const statusOptions = [
  { value: "ALL", label: "All statuses" },
  ...Object.entries(statusName).map(([value, label]) => ({ value, label })),
]
const cardStatuses: ManagedUserStatus[] = ["PENDING", "ACTIVE", "INACTIVE"]
const ALL_ROLES = "all"
const NO_ROLE = "__unassigned__"

export function UsersPage() {
  const access = usePermissions()
  // Nobody can deactivate their own account, so their row has no switch.
  const signedInUser = useCurrentUser()
  const queryClient = useQueryClient()
  const apiUsers = useManagedUsers()
  const usableUsers = !apiUsers.error || isTransientApiError(apiUsers.error)
  const users = useMemo(
    () => (usableUsers ? (apiUsers.data ?? []) : []),
    [apiUsers.data, usableUsers]
  )
  // The page already holds every account it lists, so it counts them itself.
  const counts = useMemo(
    () =>
      apiUsers.data && usableUsers
        ? Object.fromEntries(
            cardStatuses.map((status) => [
              status,
              users.filter((user) => user.status === status).length,
            ])
          )
        : undefined,
    [apiUsers.data, usableUsers, users]
  )
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState<Filter>("ALL")
  const [role, setRole] = useState(ALL_ROLES)
  const [page, setPage] = useState(1)

  const statusMutation = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      updateManagedUserStatus(id, active),
    onSuccess: async (_, variables) => {
      toast.success(variables.active ? "User activated." : "User deactivated.")
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.all })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error ? error.message : "Could not update user status."
      ),
  })
  const roleOptions = useMemo(() => {
    const names = new Map(
      users.flatMap((user) =>
        (user.roles ?? []).map(({ code, name }) => [code, name] as const)
      )
    )
    return [
      { value: ALL_ROLES, label: "All roles" },
      ...[...names]
        .map(([value, label]) => ({ value, label }))
        .sort((a, b) => a.label.localeCompare(b.label)),
      ...(users.some((user) => !user.roles?.length)
        ? [{ value: NO_ROLE, label: "Unassigned" }]
        : []),
    ]
  }, [users])
  // A refresh can remove the last person holding the selected role.
  const activeRole = roleOptions.some((option) => option.value === role)
    ? role
    : ALL_ROLES
  const filtered = useMemo(
    () =>
      users.filter((user) => {
        const text = `${user.fullName} ${user.email} ${user.role}`.toLowerCase()
        return (
          text.includes(search.trim().toLowerCase()) &&
          (filter === "ALL" || user.status === filter) &&
          (activeRole === ALL_ROLES ||
            (activeRole === NO_ROLE
              ? !user.roles?.length
              : user.roles?.some(({ code }) => code === activeRole)))
        )
      }),
    [activeRole, filter, search, users]
  )
  const pageSize = 10
  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize))
  const currentPage = Math.min(page, pageCount)
  const visibleUsers = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  const hasFilters = Boolean(
    search.trim() || filter !== "ALL" || activeRole !== ALL_ROLES
  )
  const showEmptyCreate =
    apiUsers.isSuccess && filtered.length === 0 && !hasFilters

  function changeStatus(next: string) {
    setFilter(next as Filter)
    setPage(1)
  }
  function toggle(user: ManagedUser, checked: boolean) {
    statusMutation.mutate({ id: user.id, active: checked })
  }
  const actor = useCurrentUser()
  const canActivate = access.can("users.activate")
  const canDeactivate = access.can("users.deactivate")
  const canBulk = canActivate || canDeactivate
  const bulkUsers = visibleUsers.filter(
    (row) =>
      actor.data &&
      row.id !== actor.data.id &&
      row.roleCodes &&
      !row.roleCodes.includes("ADMIN")
  )
  const active = new Set(
    bulkUsers.filter((row) => row.status === "ACTIVE").map((row) => row.id)
  )
  const inactive = new Set(
    bulkUsers
      .filter((row) => row.apiStatus === "DEACTIVATED")
      .map((row) => row.id)
  )
  const operations: BulkAction[] = []
  if (canActivate)
    operations.push({
      id: "activate",
      label: "Activate",
      completed: "activated",
      description: "These deactivated accounts will be able to sign in again.",
      eligible: (id) => inactive.has(id),
      run: (id) => updateManagedUserStatus(id, true),
    })
  if (canDeactivate)
    operations.push({
      id: "deactivate",
      label: "Deactivate",
      completed: "deactivated",
      destructive: true,
      description:
        "These accounts will lose sign-in access and their current sessions will be revoked.",
      eligible: (id) => active.has(id),
      run: (id) => updateManagedUserStatus(id, false),
    })
  const content = (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <PageTitle icon={UserRoundPlus}>User Accounts</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage user accounts, roles, invitations, and access permissions
            across the platform.
          </p>
        </div>
      </div>
      {apiUsers.isError ? (
        <div
          role="alert"
          className="mb-4 rounded-md border border-border bg-card px-3 py-2 text-sm text-muted-foreground"
        >
          Could not load users from the API.
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => void apiUsers.refetch()}
            className="ml-1 h-auto p-0"
          >
            Retry
          </Button>
        </div>
      ) : null}
      <StatusCards
        label="User accounts by status"
        className="mb-6"
        counts={{ data: counts, isPending: apiUsers.isPending }}
        statuses={cardStatuses}
        options={statusOptions}
        value={filter}
        cleared="ALL"
        onChange={changeStatus}
      />
      <ListToolbar
        onRefresh={() => void apiUsers.refetch()}
        refreshing={apiUsers.isFetching}
        secondaryActions={canBulk && <CatalogBulkActions />}
        className="mb-4"
        activeCount={
          Number(filter !== "ALL") + Number(activeRole !== ALL_ROLES)
        }
        actions={
          !showEmptyCreate &&
          access.can(["users.create", "roles.assign"]) && (
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/users/new" />}
              className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
            >
              <UserRoundPlus className="size-4" /> Invite user
            </Button>
          )
        }
        primaryControl={
          <SearchField
            label="Search users"
            placeholder="Search by name, email or role"
            value={search}
            onChange={(next) => {
              setSearch(next)
              setPage(1)
            }}
          />
        }
      >
        <ToolbarFilter
          label="Role"
          options={roleOptions}
          value={activeRole}
          onChange={(value) => {
            setRole(value)
            setPage(1)
          }}
        />
        <ToolbarFilter
          label="Status"
          options={statusOptions}
          value={filter}
          onChange={changeStatus}
        />
      </ListToolbar>
      {apiUsers.isError && filtered.length === 0 ? null : !apiUsers.isPending &&
        filtered.length === 0 ? (
        <ListEmptyState
          icon={UserRoundPlus}
          title={"No user accounts yet"}
          description={
            "User accounts will appear here once people are invited or register."
          }
          filtered={hasFilters}
          onReset={() => {
            setSearch("")
            setFilter("ALL")
            setRole(ALL_ROLES)
            setPage(1)
          }}
          createAction={
            access.can(["users.create", "roles.assign"]) && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/users/new" />}
                className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
              >
                <UserRoundPlus className="size-4" /> Invite user
              </Button>
            )
          }
        />
      ) : (
        <TableFrame aria-busy={apiUsers.isFetching}>
          <Table
            responsive
            className="w-full min-w-[1050px] table-fixed border-collapse text-left text-sm"
          >
            <colgroup>
              <BulkSelectionColumn />
              <col className="w-[22%]" />
              <col className="w-[23%]" />
              <col className="w-[17%]" />
              <col className="w-[19%]" />
              <col className="w-[14%]" />
              <col className="w-[5%]" />
            </colgroup>
            <TableHeader className="bg-muted/60 text-xs font-medium text-muted-foreground">
              <TableRow>
                <BulkSelectionHead />
                <TableHead className="px-3 py-2">User Details</TableHead>
                <TableHead className="px-3 py-2">Email</TableHead>
                <TableHead className="px-3 py-2">User Roles</TableHead>
                <TableHead className="px-3 py-2">Last Login</TableHead>
                <TableHead className="px-3 py-2">Status</TableHead>
                <TableHead className="px-2 py-2">
                  <span className="sr-only">User actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody className="divide-y divide-border">
              {apiUsers.isPending ? (
                <DataTableSkeletonRows columns={6} rows={5} avatar />
              ) : (
                visibleUsers.map((user) => (
                  <TableRow key={user.id} className="hover:bg-muted/30">
                    <BulkSelectionCell id={user.id} name={user.fullName} />
                    <TableCell mobile="title" className="px-3 py-2.5">
                      <Link
                        href={`/dashboard/users/${user.id}`}
                        className="flex min-w-0 items-center gap-2 hover:text-primary-text"
                      >
                        <ReviewAvatar
                          name={user.fullName}
                          fileId={user.avatarFileId}
                          path={`/api/v1/users/${encodeURIComponent(user.id)}/avatar-url`}
                        />
                        <span className="truncate font-medium">
                          {user.fullName}
                        </span>
                      </Link>
                    </TableCell>
                    <TableCell
                      mobile="wide"
                      mobileLabel="Email"
                      className="truncate px-3 py-2.5"
                    >
                      {user.email}
                    </TableCell>
                    <TableCell mobileLabel="User Roles" className="px-3 py-2.5">
                      <span className="inline-block max-w-full truncate rounded-full border border-border bg-background px-2 py-0.5 align-middle text-xs">
                        {user.role}
                      </span>
                    </TableCell>
                    <TableCell
                      mobileLabel="Last Login"
                      className="truncate px-3 py-2.5 text-muted-foreground"
                    >
                      {user.lastLogin}
                    </TableCell>
                    <TableCell mobile="status" className="px-3 py-2.5">
                      <div className="flex items-center gap-2">
                        {user.id !== signedInUser.data?.id &&
                          access.can(
                            user.status === "ACTIVE"
                              ? "users.deactivate"
                              : "users.activate"
                          ) && (
                            <Switch
                              checked={user.status === "ACTIVE"}
                              onCheckedChange={(checked) =>
                                toggle(user, checked)
                              }
                              disabled={statusMutation.isPending}
                              aria-label={`${user.status === "ACTIVE" ? "Deactivate" : "Activate"} ${user.fullName}`}
                              className="shrink-0"
                            />
                          )}
                        <UserStatusBadge status={user.status} />
                      </div>
                    </TableCell>
                    <TableCell mobile="action" className="px-2 py-2.5">
                      <div className="flex justify-end">
                        <UserRowActions user={user} />
                      </div>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>

          {apiUsers.isPending ? (
            <DataTableSkeletonFooter />
          ) : (
            <DataTablePagination
              page={currentPage}
              pageSize={pageSize}
              totalItems={filtered.length}
              onPageChange={setPage}
            />
          )}
        </TableFrame>
      )}
    </main>
  )
  return (
    <CatalogBulkProvider
      records={bulkUsers.map(({ id, fullName }) => ({ id, name: fullName }))}
      scope={JSON.stringify([search, filter, activeRole, currentPage])}
      operations={operations}
      disabled={statusMutation.isPending}
      onComplete={() =>
        queryClient.invalidateQueries({ queryKey: userQueryKeys.all })
      }
    >
      {content}
    </CatalogBulkProvider>
  )
}
