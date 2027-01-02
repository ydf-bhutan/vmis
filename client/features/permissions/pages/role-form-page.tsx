"use client"

import { useMemo, useRef, useState, type FormEvent } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { z } from "zod"
import { toast } from "sonner"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, SlidersHorizontal, Trash2 } from "lucide-react"

import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { PageTitle } from "@/components/page-title"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import type {
  Permission,
  PermissionCode,
} from "@/features/permissions/types/permission"
import { PermissionSelector } from "@/features/permissions/components/permission-selector"
import { getPermissionGroups } from "@/features/permissions/data/permission-groups"
import { usePermissionCatalog } from "@/features/permissions/hooks/use-permission-catalog"
import { useRole, useRoles } from "@/features/permissions/hooks/use-roles"
import {
  createRole,
  deleteRole,
  updateRole,
  updateRolePermissions,
} from "@/features/permissions/api/rbac-api"
import { rolePermissionKeys } from "@/features/permissions/api/query-keys"
import type { Role } from "@/features/permissions/types/role"
import { ApiError } from "@/lib/api/http"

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
}

const roleSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, "Role name is required.")
    .max(150, "Role name must be 150 characters or fewer."),
  description: z
    .string()
    .trim()
    .max(1500, "Description must be 1500 characters or fewer."),
  permissions: z.array(z.string()),
})

export function RoleFormPage(props: RoleFormPageProps) {
  const access = usePermissions()
  const canReadRoles = access.can("roles.read")
  const rolesQuery = useRoles(canReadRoles)
  const permissionQuery = usePermissionCatalog()
  const singleRoleQuery = useRole(props.mode === "edit" ? props.roleId : "")
  const roles = rolesQuery.data ?? []
  const groups = useMemo(
    () => getPermissionGroups(permissionQuery.data ?? []),
    [permissionQuery.data]
  )

  if (
    (canReadRoles && rolesQuery.isPending) ||
    permissionQuery.isPending ||
    (props.mode === "edit" && singleRoleQuery.isPending)
  ) {
    return (
      <main
        className="mx-auto w-full max-w-[900px] space-y-5 px-5 py-7 sm:px-8 sm:py-9"
        role="status"
        aria-label="Loading role form"
      >
        <Skeleton className="h-8 w-20" />
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-64 w-full" />
      </main>
    )
  }
  if (
    (canReadRoles && rolesQuery.isError) ||
    permissionQuery.isError ||
    (props.mode === "edit" && singleRoleQuery.isError)
  ) {
    return (
      <main className="mx-auto w-full max-w-[900px] px-5 py-7 sm:px-8 sm:py-9">
        <p
          role="alert"
          className="rounded-md border border-border bg-card p-4 text-sm"
        >
          Could not load role and permission data from the API.
        </p>
        <Button
          type="button"
          className="mt-3"
          onClick={() => {
            if (canReadRoles) void rolesQuery.refetch()
            void permissionQuery.refetch()
            if (props.mode === "edit") void singleRoleQuery.refetch()
          }}
        >
          Retry
        </Button>
      </main>
    )
  }

  if (props.mode === "create") {
    return (
      <RoleEditor
        key="new-role"
        mode="create"
        roles={roles}
        groups={groups}
        permissionCatalog={permissionQuery.data ?? []}
      />
    )
  }

  const role = singleRoleQuery.data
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
        <PageTitle className="mt-6">Role not found</PageTitle>
        <p className="mt-2 text-sm text-muted-foreground">
          This role is not available in the API.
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
      roles={roles}
      groups={groups}
      permissionCatalog={permissionQuery.data ?? []}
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
}: RoleEditorProps) {
  const access = usePermissions()
  const router = useRouter()
  const queryClient = useQueryClient()
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false)
  const [name, setName] = useState(initialRole?.name ?? "")
  const [description, setDescription] = useState(initialRole?.description ?? "")
  const [permissions, setPermissions] = useState<PermissionCode[]>(
    initialRole?.permissions ?? []
  )
  const [errors, setErrors] = useState<FormErrors>({})
  const nameRef = useRef<HTMLInputElement>(null)
  const descriptionRef = useRef<HTMLTextAreaElement>(null)
  const permissionsRef = useRef<HTMLDivElement>(null)
  const isEdit = mode === "edit"
  const systemRole = initialRole?.is_system_role === true
  const saveMutation = useMutation({
    mutationFn: (input: {
      roleId?: string
      code: string
      name: string
      description: string | null
      permissionIds: string[]
    }) =>
      input.roleId && systemRole
        ? updateRolePermissions(input.roleId, input.permissionIds)
        : input.roleId
          ? updateRole(input.roleId, {
              name: input.name,
              description: input.description,
              permission_ids: input.permissionIds,
            })
          : createRole({
              code: input.code,
              name: input.name,
              description: input.description,
              permission_ids: input.permissionIds,
            }),
    onSuccess: async () => {
      toast.success(isEdit ? "Role updated." : "Role created.")
      await queryClient.invalidateQueries({ queryKey: rolePermissionKeys.all })
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.current() })
      router.push("/dashboard/roles-permissions")
    },
    onError: (error) =>
      toast.error(
        error instanceof Error ? error.message : "Could not save the role."
      ),
  })
  const deleteMutation = useMutation({
    mutationFn: (id: string) => deleteRole(id),
    onSuccess: async () => {
      toast.success("Role deleted.")
      await queryClient.invalidateQueries({ queryKey: rolePermissionKeys.all })
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.current() })
      router.push("/dashboard/roles-permissions")
    },
    onError: (error) => {
      if (error instanceof ApiError && error.status === 409) {
        setDeleteDialogOpen(false)
        toast.error(error.message)
        return
      }
      toast.error(
        error instanceof Error ? error.message : "Could not delete the role."
      )
    },
  })

  const changes = useFormChanges(
    { name, description, permissions },
    (values) => {
      setName(values.name)
      setDescription(values.description)
      setPermissions(values.permissions)
      setErrors({})
    }
  )
  const selectionSummary = `${permissions.length} ${permissions.length === 1 ? "permission" : "permissions"} selected`

  function changePermissions(nextPermissions: PermissionCode[]) {
    setPermissions(nextPermissions)
    setErrors((current) => ({ ...current, permissions: undefined }))
  }

  function validate() {
    const nextErrors: FormErrors = {}
    if (!isEdit && permissions.length === 0) {
      nextErrors.permissions = "Select at least one permission for this role."
    }
    const result = roleSchema.safeParse({ name, description, permissions })
    if (!result.success) {
      for (const issue of result.error.issues) {
        const key = issue.path[0] as keyof FormErrors | undefined
        if (key && !nextErrors[key]) nextErrors[key] = issue.message
      }
    } else if (
      roles.some(
        (role) =>
          role.id !== roleId &&
          role.name.trim().toLowerCase() === result.data.name.toLowerCase()
      )
    ) {
      nextErrors.name = "A role with this name already exists."
    }
    setErrors(nextErrors)
    // Save may be far from the field, so bring the first problem to the user.
    if (nextErrors.name) nameRef.current?.focus()
    else if (nextErrors.description) descriptionRef.current?.focus()
    else if (nextErrors.permissions) permissionsRef.current?.focus()
    return Object.keys(nextErrors).length === 0
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!validate()) return

    const normalizedName = name.trim()
    const roleCode = normalizedName
      .toUpperCase()
      .replace(/[^A-Z0-9]+/g, "_")
      .replace(/^_|_$/g, "")
    const permissionIds = permissions.map(
      (code) =>
        permissionCatalog.find((permission) => permission.code === code)?.id
    )
    if (permissionIds.some((id) => !id)) {
      setErrors((current) => ({
        ...current,
        permissions:
          "The permission catalog has not loaded completely. Refresh and try again.",
      }))
      return
    }
    saveMutation.mutate({
      roleId,
      code: roleCode,
      name: normalizedName,
      description: description.trim() || null,
      permissionIds: permissionIds as string[],
    })
  }
  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
      <Button
        variant="outline"
        nativeButton={false}
        render={<Link href="/dashboard/roles-permissions" />}
      >
        <ArrowLeft className="size-4" /> Back
      </Button>

      <div className="mt-6 mb-8 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <PageTitle icon={SlidersHorizontal}>
            {systemRole
              ? initialRole?.name
              : isEdit
                ? "Edit Role"
                : "Add New Role"}
          </PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {systemRole
              ? initialRole?.description
              : "Name the role, then choose what people with it can do."}
          </p>
        </div>
        {isEdit && !systemRole && access.can("roles.delete") ? (
          <AlertDialog
            open={deleteDialogOpen}
            onOpenChange={setDeleteDialogOpen}
          >
            <AlertDialogTrigger
              render={
                <Button
                  type="button"
                  variant="outline"
                  disabled={deleteMutation.isPending}
                />
              }
            >
              <Trash2 className="size-4" /> Delete Role
            </AlertDialogTrigger>
            <AlertDialogPortal>
              <AlertDialogBackdrop />
              <AlertDialogPopup>
                <div className="space-y-2">
                  <AlertDialogTitle>Delete this role?</AlertDialogTitle>
                  <AlertDialogDescription>
                    This permanently deletes “{initialRole?.name}”. This action
                    cannot be undone. Roles assigned to users cannot be deleted;
                    reassign those users first.
                  </AlertDialogDescription>
                </div>
                <div className="flex justify-end gap-2">
                  <AlertDialogCancel
                    render={
                      <Button
                        type="button"
                        variant="outline"
                        disabled={deleteMutation.isPending}
                      />
                    }
                  >
                    Cancel
                  </AlertDialogCancel>
                  <Button
                    type="button"
                    variant="destructive"
                    loading={deleteMutation.isPending}
                    disabled={deleteMutation.isPending}
                    onClick={() => roleId && deleteMutation.mutate(roleId)}
                  >
                    Delete Role
                  </Button>
                </div>
              </AlertDialogPopup>
            </AlertDialogPortal>
          </AlertDialog>
        ) : null}
      </div>

      <form noValidate onSubmit={handleSubmit} className="space-y-8">
        {!systemRole && (
          <div className="space-y-5 border-b border-border pb-8">
            <div className="space-y-2">
              <Label htmlFor="role-name">
                Role Name <span aria-hidden="true">*</span>
              </Label>
              <Input
                ref={nameRef}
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
                maxLength={150}
                className="bg-card"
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
              <Label htmlFor="role-description">
                Brief Description{" "}
                <span className="font-normal text-muted-foreground">
                  (optional)
                </span>
              </Label>
              <Textarea
                ref={descriptionRef}
                id="role-description"
                name="description"
                value={description}
                onChange={(event) => {
                  setDescription(event.target.value)
                  setErrors((current) => ({
                    ...current,
                    description: undefined,
                  }))
                }}
                placeholder="e.g. Coordinates volunteers and events for one school"
                rows={3}
                maxLength={1500}
                aria-invalid={Boolean(errors.description)}
                aria-describedby={
                  errors.description
                    ? "role-description-error"
                    : "role-description-help"
                }
                className="resize-y bg-card"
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
                  {description.length}/1500
                </p>
              )}
            </div>
          </div>
        )}

        <div
          ref={permissionsRef}
          tabIndex={-1}
          className="scroll-mt-20 outline-none"
        >
          <PermissionSelector
            groups={groups}
            value={permissions}
            onChange={changePermissions}
            required={initialRole?.required_permissions}
            error={errors.permissions}
          />
        </div>

        <FormActions
          changes={changes}
          editing={isEdit}
          pending={saveMutation.isPending}
          saved={saveMutation.isSuccess || deleteMutation.isSuccess}
          detail={selectionSummary}
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p
              className="text-sm text-muted-foreground tabular-nums"
              aria-live="polite"
            >
              {selectionSummary}
            </p>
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
                loading={saveMutation.isPending}
                disabled={saveMutation.isPending}
                className="bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
              >
                Create Role
              </Button>
            </div>
          </div>
        </FormActions>
      </form>
    </main>
  )
}
