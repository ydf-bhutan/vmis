"use client"
import {
  BulkSelectionCell,
  BulkSelectionColumn,
  BulkSelectionHead,
  CatalogBulkActions,
  CatalogBulkProvider,
} from "@/features/catalog-management/components/catalog-bulk-actions"

import { SearchField } from "@/components/search-field"
import { Badge } from "@/components/ui/badge"
import { StatusBadge } from "@/components/ui/status-badge"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useMemo, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import Link from "next/link"
import { EllipsisVertical, Plus, SlidersHorizontal } from "lucide-react"

import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Skeleton } from "@/components/ui/skeleton"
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
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { useRoles } from "@/features/permissions/hooks/use-roles"
import { usePermissionCatalog } from "@/features/permissions/hooks/use-permission-catalog"
import { updateRoleStatus } from "@/features/permissions/api/rbac-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { rolePermissionKeys } from "@/features/permissions/api/query-keys"

type StatusFilter = "all" | "active" | "inactive"

export function RolesPermissionsPage() {
  const access = usePermissions()
  const rolesQuery = useRoles()
  const canReadPermissions = access.can("permissions.read")
  const canManageRoles = access.can([
    "roles.read",
    "roles.update",
    "permissions.update",
    "permissions.read",
  ])
  const permissionsQuery = usePermissionCatalog(canReadPermissions)
  const queryClient = useQueryClient()
  const [query, setQuery] = useState("")
  const [status, setStatus] = useState<StatusFilter>("all")
  const [page, setPage] = useState(1)

  const roles = useMemo(() => rolesQuery.data ?? [], [rolesQuery.data])
  const permissionCount = permissionsQuery.data?.length ?? 0
  const statusMutation = useMutation({
    mutationFn: ({ roleId, isActive }: { roleId: string; isActive: boolean }) =>
      updateRoleStatus(roleId, isActive),
    onSuccess: async (_role, variables) => {
      toast.success(
        variables.isActive ? "Role activated." : "Role deactivated."
      )
      await queryClient.invalidateQueries({ queryKey: rolePermissionKeys.all })
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.current() })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error ? error.message : "Could not update role status."
      ),
  })
  const filteredRoles = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase()
    return roles.filter((role) => {
      const matchesQuery =
        !normalizedQuery ||
        role.name.toLowerCase().includes(normalizedQuery) ||
        (role.description ?? "").toLowerCase().includes(normalizedQuery)
      const matchesStatus =
        status === "all" ||
        (status === "active" ? role.is_active : !role.is_active)
      return matchesQuery && matchesStatus
    })
  }, [query, roles, status])
  const pageSize = 10
  const pageCount = Math.max(1, Math.ceil(filteredRoles.length / pageSize))
  const currentPage = Math.min(page, pageCount)
  const visibleRoles = filteredRoles.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  const hasFilters = Boolean(query.trim() || status !== "all")
  const showEmptyCreate =
    rolesQuery.isSuccess &&
    (!canReadPermissions || permissionsQuery.isSuccess) &&
    filteredRoles.length === 0 &&
    !hasFilters

  function toggleStatus(roleId: string, isActive: boolean) {
    statusMutation.mutate({ roleId, isActive })
  }

  const statusLabel =
    status === "all" ? "Status" : status === "active" ? "Active" : "Inactive"

  const canBulk = access.can("roles.update")
  const bulkRoles = visibleRoles.filter((role) => !role.is_system_role)
  const content = (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <PageTitle icon={SlidersHorizontal}>
            Roles &amp; Permissions
          </PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage roles, permissions, and access levels across the platform.
          </p>
        </div>
      </div>

      {rolesQuery.isError ||
      (canReadPermissions && permissionsQuery.isError) ? (
        <div
          role="alert"
          className="mb-4 rounded-md border border-border bg-card px-3 py-2 text-sm text-muted-foreground"
        >
          Could not load roles or permissions from the API.
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => {
              void rolesQuery.refetch()
              if (canReadPermissions) void permissionsQuery.refetch()
            }}
            className="ml-1 h-auto p-0"
          >
            Retry
          </Button>
        </div>
      ) : null}

      <ListToolbar
        onRefresh={() => void rolesQuery.refetch()}
        refreshing={rolesQuery.isFetching}
        secondaryActions={canBulk && <CatalogBulkActions />}
        className="mb-4"
        actions={
          !showEmptyCreate &&
          access.can([
            "roles.create",
            "permissions.update",
            "permissions.read",
          ]) && (
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/roles-permissions/new" />}
              className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
            >
              <Plus className="size-4" /> New Role
            </Button>
          )
        }
        primaryControl={
          <SearchField
            label="Search roles"
            value={query}
            onChange={(next) => {
              setQuery(next)
              setPage(1)
            }}
          />
        }
      >
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <Button variant="outline" className="gap-2 bg-card px-3">
                <SlidersHorizontal className="size-4 text-muted-foreground" />
                {statusLabel}
              </Button>
            }
          />
          <DropdownMenuContent align="start" className="min-w-40">
            <DropdownMenuRadioGroup
              value={status}
              onValueChange={(value) => {
                setStatus(value as StatusFilter)
                setPage(1)
              }}
            >
              <DropdownMenuRadioItem value="all">All</DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="active">
                Active
              </DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="inactive">
                Inactive
              </DropdownMenuRadioItem>
            </DropdownMenuRadioGroup>
          </DropdownMenuContent>
        </DropdownMenu>
      </ListToolbar>

      {rolesQuery.isPending ||
      (canReadPermissions && permissionsQuery.isPending) ? (
        <div
          role="status"
          aria-label="Loading roles"
          className="space-y-3 rounded-lg border border-border bg-card p-4"
        >
          {Array.from({ length: 5 }, (_, index) => (
            <Skeleton key={index} className="h-11 w-full" />
          ))}
        </div>
      ) : (rolesQuery.isError ||
          (canReadPermissions && permissionsQuery.isError)) &&
        filteredRoles.length === 0 ? null : filteredRoles.length === 0 ? (
        <ListEmptyState
          icon={SlidersHorizontal}
          title={"No roles yet"}
          description={"Roles will appear here once they have been created."}
          filtered={hasFilters}
          onReset={() => {
            setQuery("")
            setStatus("all")
            setPage(1)
          }}
          createAction={
            access.can([
              "roles.create",
              "permissions.update",
              "permissions.read",
            ]) && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/roles-permissions/new" />}
                className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
              >
                <Plus className="size-4" /> New Role
              </Button>
            )
          }
        />
      ) : (
        <TableFrame>
          <Table
            responsive
            className="w-full min-w-[740px] table-fixed border-collapse text-left text-sm"
          >
            <colgroup>
              <BulkSelectionColumn />
              <col className="w-[20%]" />
              <col className="w-[38%]" />
              <col className="w-[14%]" />
              <col className="w-[21%]" />
              <col className="w-[7%]" />
            </colgroup>
            <TableHeader className="bg-muted/60 text-xs font-medium text-muted-foreground">
              <TableRow>
                <BulkSelectionHead />
                <TableHead scope="col" className="px-4 py-2">
                  Role Name
                </TableHead>
                <TableHead scope="col" className="px-4 py-2">
                  Description
                </TableHead>
                <TableHead scope="col" className="px-4 py-2">
                  Permissions
                </TableHead>
                <TableHead scope="col" className="px-4 py-2">
                  Status
                </TableHead>
                <TableHead scope="col" className="w-12 px-3 py-2">
                  <span className="sr-only">Edit role</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody className="divide-y divide-border">
              {visibleRoles.map((role) => (
                <TableRow
                  key={role.id}
                  className="align-middle hover:bg-muted/30"
                >
                  <BulkSelectionCell id={role.id} name={role.name} />
                  <TableHead
                    mobile="title"
                    scope="row"
                    className="min-w-0 px-4 py-2.5 font-medium"
                  >
                    <div className="flex items-center gap-2">
                      <span className="truncate">{role.name}</span>
                      {role.is_system_role && (
                        <Badge variant="secondary">System</Badge>
                      )}
                    </div>
                  </TableHead>
                  <TableCell
                    mobile="wide"
                    mobileLabel="Description"
                    className="truncate px-4 py-2.5 text-muted-foreground"
                  >
                    {role.description || "—"}
                  </TableCell>
                  <TableCell mobileLabel="Permissions" className="px-4 py-2.5">
                    <span className="rounded-full border border-border bg-muted/40 px-2.5 py-1 text-xs tabular-nums">
                      {role.permissions.length}
                      {canReadPermissions ? `/${permissionCount}` : ""}
                    </span>
                  </TableCell>
                  <TableCell mobile="status" className="px-4 py-2.5">
                    <div className="flex items-center gap-2">
                      {access.can("roles.update") && !role.is_system_role && (
                        <Switch
                          className="shrink-0"
                          checked={role.is_active}
                          onCheckedChange={(checked) =>
                            toggleStatus(role.id, checked)
                          }
                          disabled={statusMutation.isPending}
                          aria-label={`${role.is_active ? "Deactivate" : "Activate"} ${role.name}`}
                        />
                      )}
                      <StatusBadge>
                        {role.is_active ? "Active" : "Inactive"}
                      </StatusBadge>
                    </div>
                  </TableCell>
                  <TableCell mobile="action" className="px-3 py-2">
                    {canManageRoles && (
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        nativeButton={false}
                        render={
                          <Link
                            href={`/dashboard/roles-permissions/${role.id}/edit`}
                          />
                        }
                        aria-label={`Edit ${role.name}`}
                      >
                        <EllipsisVertical className="size-4" />
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>

          <DataTablePagination
            page={currentPage}
            pageSize={pageSize}
            totalItems={filteredRoles.length}
            onPageChange={setPage}
          />
        </TableFrame>
      )}
    </main>
  )
  return (
    <CatalogBulkProvider
      records={bulkRoles}
      scope={JSON.stringify([query, status, currentPage])}
      disabled={statusMutation.isPending}
      onDeactivate={canBulk ? (id) => updateRoleStatus(id, false) : undefined}
      onReactivate={canBulk ? (id) => updateRoleStatus(id, true) : undefined}
      onComplete={() =>
        Promise.all([
          queryClient.invalidateQueries({ queryKey: rolePermissionKeys.all }),
          queryClient.invalidateQueries({ queryKey: userQueryKeys.current() }),
        ])
      }
    >
      {content}
    </CatalogBulkProvider>
  )
}
