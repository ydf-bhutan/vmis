"use client"

import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useMemo, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import Link from "next/link"
import {
  EllipsisVertical,
  Plus,
  Search,
  SlidersHorizontal,
  UserRoundPlus,
} from "lucide-react"

import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { UserStatusBadge } from "@/features/users/components/user-status-badge"
import { DeleteUserButton } from "@/features/users/components/delete-user-button"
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
const initials = (name: string) =>
  name
    .split(/\s+/)
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase()

export function UsersPage() {
  const access = usePermissions()
  const queryClient = useQueryClient()
  const apiUsers = useManagedUsers()
  const users = useMemo(() => apiUsers.data ?? [], [apiUsers.data])
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState<Filter>("ALL")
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
  const filtered = useMemo(
    () =>
      users.filter((user) => {
        const text = `${user.fullName} ${user.email} ${user.role}`.toLowerCase()
        return (
          text.includes(search.trim().toLowerCase()) &&
          (filter === "ALL" || user.status === filter)
        )
      }),
    [filter, search, users]
  )
  const pageSize = 10
  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize))
  const currentPage = Math.min(page, pageCount)
  const visibleUsers = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  const hasFilters = Boolean(search.trim() || filter !== "ALL")
  const showEmptyCreate =
    apiUsers.isSuccess && filtered.length === 0 && !hasFilters

  function toggle(user: ManagedUser, checked: boolean) {
    statusMutation.mutate({ id: user.id, active: checked })
  }
  return (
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
      <ListToolbar
        className="mb-4"
        actions={
          !showEmptyCreate &&
          access.can(["users.create", "roles.assign"]) && (
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/users/new" />}
              className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
            >
              <Plus className="size-4" /> New User
            </Button>
          )
        }
      >
        <div className="relative w-full max-w-sm">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setPage(1)
            }}
            placeholder="Search by name, email or role"
            aria-label="Search users"
            className="bg-card pl-9"
          />
        </div>
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <Button variant="outline" className="gap-2 bg-card">
                <SlidersHorizontal className="size-4 text-muted-foreground" />
                {filter === "ALL" ? "Status" : statusName[filter]}
              </Button>
            }
          />
          <DropdownMenuContent align="start" className="w-40">
            <DropdownMenuRadioGroup
              value={filter}
              onValueChange={(value) => {
                setFilter(value as Filter)
                setPage(1)
              }}
            >
              <DropdownMenuRadioItem value="ALL">All</DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="ACTIVE">
                Active
              </DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="INACTIVE">
                Inactive
              </DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="PENDING">
                Pending
              </DropdownMenuRadioItem>
            </DropdownMenuRadioGroup>
          </DropdownMenuContent>
        </DropdownMenu>
      </ListToolbar>
      {apiUsers.isPending ? (
        <div
          role="status"
          aria-label="Loading user accounts"
          className="overflow-hidden rounded-lg border border-border bg-card"
        >
          <div className="grid grid-cols-4 gap-4 border-b border-border bg-muted/60 px-4 py-3 sm:grid-cols-6">
            {Array.from({ length: 6 }, (_, index) => (
              <Skeleton key={index} className="h-4" />
            ))}
          </div>
          <div className="divide-y divide-border">
            {Array.from({ length: 5 }, (_, row) => (
              <div
                key={row}
                className="grid grid-cols-4 items-center gap-4 px-4 py-4 sm:grid-cols-6"
              >
                {Array.from({ length: 6 }, (_, column) => (
                  <Skeleton
                    key={column}
                    className={column === 0 ? "h-7 w-28" : "h-4 w-full"}
                  />
                ))}
              </div>
            ))}
          </div>
        </div>
      ) : apiUsers.isError && filtered.length === 0 ? null : filtered.length ===
        0 ? (
        <ListEmptyState
          icon={UserRoundPlus}
          title={"No user accounts yet"}
          description={
            "User accounts will appear here once they have been created."
          }
          filtered={hasFilters}
          onReset={() => {
            setSearch("")
            setFilter("ALL")
            setPage(1)
          }}
          createAction={
            access.can(["users.create", "roles.assign"]) && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/users/new" />}
                className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
              >
                <Plus className="size-4" /> New User
              </Button>
            )
          }
        />
      ) : (
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <div className="overflow-x-auto">
            <Table className="w-full min-w-[1050px] table-fixed border-collapse text-left text-sm">
              <colgroup>
                <col className="w-[21%]" />
                <col className="w-[19%]" />
                <col className="w-[18%]" />
                <col className="w-[17%]" />
                <col className="w-[17%]" />
                <col className="w-[8%]" />
              </colgroup>
              <TableHeader className="bg-muted/60 text-xs font-medium text-muted-foreground">
                <TableRow>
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
                {visibleUsers.map((user) => (
                  <TableRow key={user.id} className="hover:bg-muted/30">
                    <TableCell className="px-3 py-2.5">
                      <Link
                        href={`/dashboard/users/${user.id}`}
                        className="flex min-w-0 items-center gap-2 hover:underline"
                      >
                        <Avatar className="size-7 shrink-0">
                          <AvatarFallback className="bg-orange-100 text-[10px] text-orange-800">
                            {initials(user.fullName)}
                          </AvatarFallback>
                        </Avatar>
                        <span className="truncate font-medium">
                          {user.fullName}
                        </span>
                      </Link>
                    </TableCell>
                    <TableCell className="truncate px-3 py-2.5">
                      {user.email}
                    </TableCell>
                    <TableCell className="px-3 py-2.5">
                      <span className="inline-block max-w-full truncate rounded-full border border-border bg-background px-2 py-0.5 text-xs">
                        {user.role}
                      </span>
                    </TableCell>
                    <TableCell className="truncate px-3 py-2.5 text-muted-foreground">
                      {user.lastLogin}
                    </TableCell>
                    <TableCell className="px-3 py-2.5">
                      <div className="flex items-center gap-2">
                        {access.can(
                          user.status === "ACTIVE"
                            ? "users.deactivate"
                            : "users.activate"
                        ) && (
                          <Switch
                            checked={user.status === "ACTIVE"}
                            onCheckedChange={(checked) => toggle(user, checked)}
                            disabled={statusMutation.isPending}
                            aria-label={`${user.status === "ACTIVE" ? "Deactivate" : "Activate"} ${user.fullName}`}
                            className="shrink-0"
                          />
                        )}
                        <UserStatusBadge status={user.status} />
                      </div>
                    </TableCell>
                    <TableCell className="px-2 py-2.5">
                      <div className="flex items-center gap-1">
                        <Button
                          variant="ghost"
                          size="icon-sm"
                          nativeButton={false}
                          render={<Link href={`/dashboard/users/${user.id}`} />}
                          aria-label={`View ${user.fullName}`}
                        >
                          <EllipsisVertical className="size-4" />
                        </Button>
                        <DeleteUserButton user={user} compact />
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <DataTablePagination
            page={currentPage}
            pageSize={pageSize}
            totalItems={filtered.length}
            onPageChange={setPage}
          />
        </div>
      )}
    </main>
  )
}
