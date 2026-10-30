"use client"

import { toast } from "sonner"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import Link from "next/link"
import { useParams, useRouter } from "next/navigation"
import { ArrowLeft, Mail } from "lucide-react"

import { PageTitle } from "@/components/page-title"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { Skeleton } from "@/components/ui/skeleton"
import { UserForm } from "@/features/users/components/user-form"
import { DeleteUserButton } from "@/features/users/components/delete-user-button"
import { UserStatusBadge } from "@/features/users/components/user-status-badge"
import { useManagedUser } from "@/features/users/hooks/use-managed-users"
import {
  resendManagedUserAccessLink,
  updateManagedUserStatus,
} from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"

export function UserDetailsPage() {
  const access = usePermissions()
  const canEdit = access.can(["users.update", "roles.assign"])
  const router = useRouter()
  const params = useParams<{ userId: string }>()
  const queryClient = useQueryClient()
  const apiUserQuery = useManagedUser(params.userId)
  const user = apiUserQuery.data
  const statusMutation = useMutation({
    mutationFn: (active: boolean) =>
      updateManagedUserStatus(params.userId, active),
    onSuccess: async () => {
      toast.success("User status updated.")
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.all })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error ? error.message : "Could not update user status."
      ),
  })
  const resendMutation = useMutation({
    mutationFn: () => {
      if (!user?.apiStatus || user.apiStatus === "DEACTIVATED") {
        throw new Error("Activate this account before sending an access link.")
      }
      return resendManagedUserAccessLink(params.userId, user.apiStatus)
    },
    onSuccess: async (result) => {
      toast.success(
        result.purpose === "RECOVERY"
          ? `Recovery link sent to ${result.sent_to}.`
          : `Invitation sent to ${result.sent_to}.`
      )
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.all })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not send the account access link."
      ),
  })

  if (apiUserQuery.isPending) {
    return (
      <main
        role="status"
        aria-label="Loading user account"
        className="mx-auto w-full max-w-[1050px] space-y-5 p-5 sm:p-7 lg:p-10"
      >
        <Skeleton className="h-8 w-20" />
        <div className="flex items-center gap-3">
          <Skeleton className="size-11 rounded-full" />
          <div className="space-y-2">
            <Skeleton className="h-5 w-40" />
            <Skeleton className="h-4 w-64" />
          </div>
        </div>
        <Skeleton className="h-14 w-full" />
        <div className="grid grid-cols-1 gap-5 rounded-xl border border-border bg-card p-5 sm:grid-cols-2">
          {Array.from({ length: 14 }, (_, index) => (
            <div key={index} className="space-y-2">
              <Skeleton className="h-4 w-24" />
              <Skeleton className="h-9 w-full" />
            </div>
          ))}
        </div>
      </main>
    )
  }

  if (apiUserQuery.isError) {
    return (
      <main className="mx-auto max-w-3xl p-8">
        <PageTitle>Could not load this user</PageTitle>
        <p className="mt-2 text-sm text-muted-foreground">
          The user details could not be retrieved from the API.
        </p>
        <div className="mt-5 flex gap-2">
          <Button type="button" onClick={() => void apiUserQuery.refetch()}>
            Retry
          </Button>
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href="/dashboard/users" />}
          >
            Back to users
          </Button>
        </div>
      </main>
    )
  }

  if (!user) {
    return (
      <main className="mx-auto max-w-3xl p-8">
        <PageTitle>User not found</PageTitle>
        <p className="mt-2 text-sm text-muted-foreground">
          This user is not available in the API.
        </p>
        <Button
          nativeButton={false}
          render={<Link href="/dashboard/users" />}
          variant="outline"
          className="mt-5 gap-2"
        >
          <ArrowLeft className="size-4" /> Back to users
        </Button>
      </main>
    )
  }

  const currentUser = user
  const initials = currentUser.fullName
    .split(/\s+/)
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase()
  function changeStatus(active: boolean) {
    statusMutation.mutate(active)
  }

  function resendInvitation() {
    resendMutation.mutate()
  }

  const accountStatusControl = (
    <div className="flex items-center justify-between gap-4 rounded-lg border border-orange-100 bg-orange-50/80 px-3 py-3 sm:px-4">
      <div className="min-w-0">
        <p className="text-sm font-semibold text-orange-800">Account Status</p>
        <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
          When enabled, the user has active access to the VMIS. Disabling this
          will immediately revoke their ability to log in.
        </p>
      </div>
      <UserStatusBadge status={currentUser.status} />
      {access.can(
        currentUser.status === "ACTIVE" ? "users.deactivate" : "users.activate"
      ) && (
        <Switch
          checked={currentUser.status === "ACTIVE"}
          onCheckedChange={changeStatus}
          disabled={statusMutation.isPending}
          aria-label="User account active status"
          className="shrink-0"
        />
      )}
    </div>
  )

  return (
    <main className="mx-auto w-full max-w-[1050px] p-5 sm:p-7 lg:p-10">
      <div className="mb-5">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/users" />}
          className="mb-4 gap-2 bg-card"
        >
          <ArrowLeft className="size-4" /> Back
        </Button>
        <div className="flex items-center gap-3">
          <Avatar className="size-11">
            <AvatarFallback className="bg-orange-100 font-medium text-orange-800">
              {initials}
            </AvatarFallback>
          </Avatar>
          <div>
            <div className="flex items-center gap-2">
              <PageTitle>{user.fullName}</PageTitle>
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              {user.email} · {user.role}
            </p>
          </div>
        </div>
      </div>

      {canEdit ? (
        <UserForm
          mode="edit"
          user={currentUser}
          showHeader={false}
          showActions={false}
          formId="user-detail-form"
          statusControl={accountStatusControl}
        />
      ) : (
        <div className="rounded-lg border bg-card p-5">
          <dl className="grid gap-5 sm:grid-cols-2">
            {Object.entries({
              "Full name": user.fullName,
              Email: user.email,
              Phone: user.phone,
              Role: user.role,
              Country: user.country,
              Qualification: user.qualification,
              Organization: user.organization,
              "Volunteer term": user.volunteerTerm,
            }).map(([label, value]) => (
              <div key={label}>
                <dt className="text-sm text-muted-foreground">{label}</dt>
                <dd className="mt-1 text-sm">{value || "—"}</dd>
              </div>
            ))}
          </dl>
          <div className="mt-5">{accountStatusControl}</div>
        </div>
      )}
      <div className="mt-5 flex flex-wrap items-center justify-end gap-3 border-t border-border pt-4">
        <DeleteUserButton
          user={currentUser}
          onDeleted={() => router.replace("/dashboard/users")}
        />
        {user.apiStatus !== "DEACTIVATED" &&
          access.can(
            user.apiStatus === "PENDING"
              ? "users.resend_invitation"
              : "users.send_recovery_link"
          ) && (
            <Button
              type="button"
              variant="outline"
              loading={resendMutation.isPending}
              onClick={resendInvitation}
              disabled={resendMutation.isPending}
              className="gap-2"
            >
              <Mail className="size-4" />{" "}
              {user.apiStatus === "ACTIVE" || user.apiStatus === "SUSPENDED"
                ? "Send recovery link"
                : "Resend invitation"}
            </Button>
          )}
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/users" />}
        >
          {canEdit ? "Cancel" : "Back to users"}
        </Button>
        {canEdit && (
          <Button
            type="submit"
            form="user-detail-form"
            disabled={apiUserQuery.isFetching}
            className="bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
          >
            Save Changes
          </Button>
        )}
      </div>
    </main>
  )
}
