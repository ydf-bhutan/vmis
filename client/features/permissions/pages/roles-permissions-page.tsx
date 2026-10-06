"use client"

import { useMemo, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import Link from "next/link"
import { MoreHorizontal, Plus, Search, SlidersHorizontal } from "lucide-react"

import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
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
import { rolePermissionKeys } from "@/features/permissions/api/query-keys"

type StatusFilter = "all" | "active" | "inactive"

export function RolesPermissionsPage() {
  const rolesQuery = useRoles()
  const permissionsQuery = usePermissionCatalog()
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

  function toggleStatus(roleId: string, isActive: boolean) {
    statusMutation.mutate({ roleId, isActive })
  }

  const statusLabel =
    status === "all" ? "Status" : status === "active" ? "Active" : "Inactive"

  return (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight sm:text-2xl">
            <SlidersHorizontal className="size-5" /> Roles &amp; Permissions
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage roles, permissions, and access levels across the platform.
          </p>
        </div>
        <Button
          nativeButton={false}
          render={<Link href="/dashboard/roles-permissions/new" />}
          className="h-9 gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
        >
          <Plus className="size-4" /> New Role
        </Button>
      </div>

      {rolesQuery.isError || permissionsQuery.isError ? (
        <div
          role="alert"
          className="mb-4 rounded-md border border-border bg-card px-3 py-2 text-sm text-muted-foreground"
        >
          Could not load roles or permissions from the API.
          <Button
            type="button"
            variant="link"
            size="sm"
            onClick={() => {
              void rolesQuery.refetch()
              void permissionsQuery.refetch()
            }}
            className="ml-1 h-auto p-0"
          >
            Retry
          </Button>
        </div>
      ) : null}

      <div className="mb-4 flex flex-wrap gap-3">
        <div className="relative w-full max-w-sm">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={query}
            onChange={(event) => {
              setQuery(event.target.value)
              setPage(1)
            }}
            placeholder="Search roles..."
            aria-label="Search roles"
            className="h-9 bg-card pl-9"
          />
        </div>
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <Button variant="outline" className="h-9 gap-2 bg-card px-3">
                <SlidersHorizontal className="size-4 text-muted-foreground" />
                {statusLabel}
              </Button>
            }
          />
          <DropdownMenuContent align="start" className="w-40">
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
      </div>

      {rolesQuery.isPending || permissionsQuery.isPending ? (
        <div
          role="status"
          aria-label="Loading roles"
          className="space-y-3 rounded-lg border border-border bg-card p-4"
        >
          {Array.from({ length: 5 }, (_, index) => (
            <Skeleton key={index} className="h-11 w-full" />
          ))}
        </div>
      ) : (
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <div className="overflow-x-auto">
            <Table className="w-full min-w-[740px] table-fixed border-collapse text-left text-sm">
              <colgroup>
                <col className="w-[20%]" />
                <col className="w-[38%]" />
                <col className="w-[14%]" />
                <col className="w-[21%]" />
                <col className="w-[7%]" />
              </colgroup>
              <TableHeader className="bg-muted/60 text-xs font-medium text-muted-foreground">
                <TableRow>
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
                    <TableHead
                      scope="row"
                      className="min-w-0 px-4 py-2.5 font-medium"
                    >
                      <span className="flex min-w-0 items-center gap-2">
                        <span className="truncate">{role.name}</span>
                        {role.is_system_role ? (
                          <span className="shrink-0 rounded-full border border-border px-2 py-0.5 text-[10px] text-muted-foreground">
                            System
                          </span>
                        ) : null}
                      </span>
                    </TableHead>
                    <TableCell className="truncate px-4 py-2.5 text-muted-foreground">
                      {role.description || "—"}
                    </TableCell>
                    <TableCell className="px-4 py-2.5">
                      <span className="rounded-full border border-border bg-muted/40 px-2.5 py-1 text-xs tabular-nums">
                        {role.permissions.length}/{permissionCount}
                      </span>
                    </TableCell>
                    <TableCell className="px-4 py-2.5">
                      <div className="flex items-center gap-2">
                        <Switch
                          className="shrink-0"
                          checked={role.is_active}
                          onCheckedChange={(checked) =>
                            toggleStatus(role.id, checked)
                          }
                          disabled={
                            statusMutation.isPending || role.code === "ADMIN"
                          }
                          aria-label={`${role.is_active ? "Deactivate" : "Activate"} ${role.name}`}
                        />
                        <span
                          className={`w-[76px] shrink-0 rounded-full border px-2 py-0.5 text-center text-xs ${role.is_active ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-border bg-muted/30 text-muted-foreground"}`}
                        >
                          {role.is_active ? "Active" : "Inactive"}
                        </span>
                      </div>
                    </TableCell>
                    <TableCell className="px-3 py-2">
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
                        <MoreHorizontal className="size-4" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
                {filteredRoles.length === 0 ? (
                  <TableRow>
                    <TableCell
                      colSpan={5}
                      className="px-4 py-12 text-center text-sm text-muted-foreground"
                    >
                      No roles match your search. Try another name or status.
                    </TableCell>
                  </TableRow>
                ) : null}
              </TableBody>
            </Table>
          </div>
          <DataTablePagination
            page={currentPage}
            pageSize={pageSize}
            totalItems={filteredRoles.length}
            onPageChange={setPage}
          />
        </div>
      )}
    </main>
  )
}
