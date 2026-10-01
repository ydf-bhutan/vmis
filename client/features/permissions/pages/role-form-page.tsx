"use client"

import { useMemo, useState, type FormEvent } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { z } from "zod"
import { toast } from "sonner"
import { ArrowLeft, Trash2 } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import type { PermissionCode } from "@/features/permissions/types/permission"
import type { Permission } from "@/features/permissions/types/permission"
import { PermissionSelector } from "@/features/permissions/components/permission-selector"
import {
  demoRoles,
  getPermissionGroups,
} from "@/features/permissions/data/demo-roles"
import { useDemoRoleOverrides } from "@/features/permissions/hooks/use-demo-role-overrides"
import { usePermissionCatalog } from "@/features/permissions/hooks/use-permission-catalog"
import { useRole, useRoles } from "@/features/permissions/hooks/use-roles"
import { deleteDemoRole, mergeDemoRoleOverrides, upsertDemoRole } from "@/features/permissions/lib/demo-role-storage"
import { createRole, updateRole } from "@/features/permissions/api/rbac-api"
import { rolePermissionKeys } from "@/features/permissions/api/query-keys"
import type { Role } from "@/features/permissions/types/role"

type RoleFormPageProps = { mode: "create" } | { mode: "edit"; roleId: string }
type FormErrors = { name?: string; description?: string; permissions?: string }
type PermissionGroup = ReturnType<typeof getPermissionGroups>[number]
type RoleEditorProps = {
  mode: "create" | "edit"
  roleId?: string
  initialRole?: Role
  roles: Role[]
  groups: PermissionGroup[]
  permissionCatalog: Permission[]
  apiEnabled: boolean
}

const roleSchema = z.object({
  name: z.string().trim().min(2, "Role name must contain at least 2 characters.").max(60, "Role name must be 60 characters or fewer."),
  description: z.string().trim().max(240, "Description must be 240 characters or fewer."),
  permissions: z.array(z.string()).min(1, "Select at least one permission for this role."),
})

export function RoleFormPage(props: RoleFormPageProps) {
  const rolesQuery = useRoles()
  const singleRoleQuery = useRole(props.mode === "edit" ? props.roleId : "")
  const permissionQuery = usePermissionCatalog()
  const overrides = useDemoRoleOverrides()
  const baseRoles = rolesQuery.data ?? demoRoles
  const roles = useMemo(
    () => mergeDemoRoleOverrides(baseRoles, overrides),
    [baseRoles, overrides]
  )
  const groups = useMemo(
    () => getPermissionGroups(permissionQuery.data),
    [permissionQuery.data]
  )
  const apiEnabled = rolesQuery.isSuccess

  if (props.mode === "create") {
    return (
      <RoleEditor key="new-role" mode="create" roles={roles} groups={groups} permissionCatalog={permissionQuery.data ?? []} apiEnabled={apiEnabled} />
    )
  }

  const role = singleRoleQuery.data ?? roles.find((item) => item.id === props.roleId)
  if (!role && !singleRoleQuery.isFetched && !singleRoleQuery.isError) {
    return (
      <main className="mx-auto w-full max-w-[900px] px-5 py-7 sm:px-8 sm:py-9" role="status" aria-label="Loading role">
        <Skeleton className="h-8 w-20" />
        <div className="mt-5 mb-7 space-y-2"><Skeleton className="h-5 w-32" /><Skeleton className="h-4 w-80" /></div>
        <div className="space-y-6">
          <div className="space-y-2"><Skeleton className="h-4 w-24" /><Skeleton className="h-10 w-full" /></div>
          <div className="space-y-2"><Skeleton className="h-4 w-32" /><Skeleton className="h-20 w-full" /></div>
          <div className="space-y-2"><Skeleton className="h-4 w-24" /><Skeleton className="h-64 w-full" /></div>
        </div>
      </main>
    )
  }
  if (!role) {
    return (
      <main className="mx-auto w-full max-w-[860px] p-6 sm:p-8">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/roles-permissions" />}
        >
          <ArrowLeft data-icon="inline-start" /> Back to roles
        </Button>
        <h1 className="mt-6 text-xl font-semibold">Role not found</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          This role is no longer in the API catalog or local demo data.
        </p>
      </main>
    )
  }

  return (
    <RoleEditor
      key={props.roleId}
      mode="edit"
      roleId={props.roleId}
      initialRole={role}
      roles={role && !roles.some((item) => item.id === role.id) ? [...roles, role] : roles}
      groups={groups}
      permissionCatalog={permissionQuery.data ?? []}
      apiEnabled={apiEnabled}
    />
  )
}

function RoleEditor({
  mode,
  roleId,
  initialRole,
  roles,
  groups,
  permissionCatalog,
  apiEnabled,
}: RoleEditorProps) {
  const router = useRouter()
  const queryClient = useQueryClient()
  const [name, setName] = useState(initialRole?.name ?? "")
  const [description, setDescription] = useState(initialRole?.description ?? "")
  const [permissions, setPermissions] = useState<PermissionCode[]>(
    initialRole?.permissions ?? []
  )
  const [errors, setErrors] = useState<FormErrors>({})
  const isEdit = mode === "edit"
  const saveMutation = useMutation({
    mutationFn: (input: { roleId?: string; code: string; name: string; description: string | null; permissionIds: string[] }) =>
      input.roleId
        ? updateRole(input.roleId, { name: input.name, description: input.description, permission_ids: input.permissionIds })
        : createRole({ code: input.code, name: input.name, description: input.description, permission_ids: input.permissionIds }),
    onSuccess: async () => {
      toast.success(isEdit ? "Role updated." : "Role created.")
      await queryClient.invalidateQueries({ queryKey: rolePermissionKeys.all })
      router.push("/dashboard/roles-permissions")
    },
    onError: (error) => toast.error(error instanceof Error ? error.message : "Could not save the role."),
  })

  function togglePermission(code: PermissionCode) {
    setPermissions((current) =>
      current.includes(code)
        ? current.filter((permission) => permission !== code)
        : [...current, code]
    )
    setErrors((current) => ({ ...current, permissions: undefined }))
  }

  function validate() {
    const nextErrors: FormErrors = {}
    const result = roleSchema.safeParse({ name, description, permissions })
    if (!result.success) {
      for (const issue of result.error.issues) {
        const key = issue.path[0] as keyof FormErrors | undefined
        if (key && !nextErrors[key]) nextErrors[key] = issue.message
      }
    } else if (
      roles.some(
        (role) => role.id !== roleId && role.name.trim().toLowerCase() === result.data.name.toLowerCase()
      )
    ) {
      nextErrors.name = "A role with this name already exists."
    }
    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!validate()) return

    const normalizedName = name.trim()
    const nextRole: Role = {
      id: roleId ?? `role-${crypto.randomUUID()}`,
      code: normalizedName
        .toUpperCase()
        .replace(/[^A-Z0-9]+/g, "_")
        .replace(/^_|_$/g, ""),
      name: normalizedName,
      description: description.trim() || null,
      is_system_role: initialRole?.is_system_role ?? false,
      is_active: initialRole?.is_active ?? true,
      permissions,
    }
    if (apiEnabled) {
      const permissionIds = permissions.map((code) => permissionCatalog.find((permission) => permission.code === code)?.id)
      if (permissionIds.some((id) => !id)) {
        setErrors((current) => ({ ...current, permissions: "The permission catalog has not loaded completely. Refresh and try again." }))
        return
      }
      saveMutation.mutate({
        roleId,
        code: nextRole.code,
        name: nextRole.name,
        description: nextRole.description,
        permissionIds: permissionIds as string[],
      })
    } else {
      upsertDemoRole(nextRole)
      toast.success(isEdit ? "Role changes saved in this browser." : "Role created in this browser.")
      router.push("/dashboard/roles-permissions")
    }
  }

  function handleDelete() {
    if (!initialRole) return
    if (apiEnabled) {
      toast.error("The API does not provide a role deletion endpoint.")
      return
    }
    const confirmed = window.confirm(
      `Delete the “${initialRole.name}” role? This removes it from the role list in this browser.`
    )
    if (!confirmed) return
    deleteDemoRole(initialRole.id)
    toast.success("Role deleted from this browser.")
    router.push("/dashboard/roles-permissions")
  }

  return (
    <main className="mx-auto w-full max-w-[900px] px-5 py-7 sm:px-8 sm:py-9">
      <Button
        variant="outline"
        size="sm"
        nativeButton={false}
        render={<Link href="/dashboard/roles-permissions" />}
        className="h-8 gap-1.5 px-2.5"
      >
        <ArrowLeft className="size-3.5" /> Back
      </Button>

      <div className="mt-4 mb-7">
        <h1 className="text-lg font-semibold tracking-tight">
          {isEdit ? "Edit Role" : "Add New Role"}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {isEdit
            ? "Update the role details and adjust the permissions assigned to this role."
            : "Set the role name, description and the permission level for each module."}
        </p>
      </div>

      <form noValidate onSubmit={handleSubmit} className="space-y-6">
        <div className="space-y-2">
          <Label htmlFor="role-name">
            Role Name <span aria-hidden="true">*</span>
          </Label>
          <Input
            id="role-name"
            name="name"
            value={name}
            onChange={(event) => {
              setName(event.target.value)
              setErrors((current) => ({ ...current, name: undefined }))
            }}
            placeholder="e.g. School Coordinator"
            aria-invalid={Boolean(errors.name)}
            aria-describedby={errors.name ? "role-name-error" : undefined}
            maxLength={60}
            className="h-10 bg-card"
          />
          {errors.name ? (
            <p
              id="role-name-error"
              role="alert"
              className="text-xs text-destructive"
            >
              {errors.name}
            </p>
          ) : null}
        </div>

        <div className="space-y-2">
          <Label htmlFor="role-description">Brief Description</Label>
          <textarea
            id="role-description"
            name="description"
            value={description}
            onChange={(event) => {
              setDescription(event.target.value)
              setErrors((current) => ({ ...current, description: undefined }))
            }}
            placeholder="Short description..."
            rows={3}
            maxLength={240}
            aria-invalid={Boolean(errors.description)}
            aria-describedby={
              errors.description
                ? "role-description-error"
                : "role-description-help"
            }
            className="flex min-h-20 w-full rounded-md border border-input bg-card px-3 py-2 text-sm shadow-xs transition-[color,box-shadow] outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive aria-invalid:ring-destructive/20"
          />
          {errors.description ? (
            <p
              id="role-description-error"
              role="alert"
              className="text-xs text-destructive"
            >
              {errors.description}
            </p>
          ) : (
            <p
              id="role-description-help"
              className="text-right text-xs text-muted-foreground"
            >
              {description.length}/240
            </p>
          )}
        </div>

        <PermissionSelector
          groups={groups}
          value={permissions}
          onChange={togglePermission}
          error={errors.permissions}
        />

        <p className="text-xs text-muted-foreground">
          {apiEnabled
            ? "Role creation and updates are saved through the API. The API does not currently support role deletion or status changes."
            : "The role API is unavailable. Changes made in demo mode are saved in this browser."}
        </p>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-5">
          <div>
            {isEdit ? (
              <Button
                type="button"
                variant="destructive"
                onClick={handleDelete}
              disabled={apiEnabled}
              title={apiEnabled ? "Role deletion is not available in the API." : undefined}
              >
                <Trash2 className="size-4" /> Delete Role
              </Button>
            ) : null}
          </div>
          <div className="flex gap-2">
            <Button
              variant="outline"
              nativeButton={false}
              render={<Link href="/dashboard/roles-permissions" />}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={saveMutation.isPending}
              className="bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
            >
              {isEdit ? "Save Changes" : "Create Role"}
            </Button>
          </div>
        </div>
      </form>
    </main>
  )
}
