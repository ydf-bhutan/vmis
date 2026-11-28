"use client"

import { useState } from "react"
import { toast } from "sonner"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import Link from "next/link"
import { useParams, useRouter } from "next/navigation"
import { ArrowLeft, Mail, Pencil, ShieldCheck, UserRound } from "lucide-react"

import { PageTitle } from "@/components/page-title"
import { ProfileField, ProfileSection } from "@/components/profile-section"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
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
  const [editing, setEditing] = useState(false)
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
        className="mx-auto w-full max-w-[1150px] space-y-5 p-5 sm:p-7 lg:p-8"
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
  function changeStatus(active: boolean) {
    statusMutation.mutate(active)
  }

  function resendInvitation() {
    resendMutation.mutate()
  }

  const accountStatusControl = (
    <ProfileSection title="Account status" icon={ShieldCheck}>
      <div className="space-y-4">
        <p className="text-sm leading-relaxed text-muted-foreground">
          Disabling the account immediately prevents the user from logging in.
        </p>
        <div className="flex items-center justify-between gap-4">
          <UserStatusBadge status={currentUser.status} />
          {access.can(
            currentUser.status === "ACTIVE"
              ? "users.deactivate"
              : "users.activate"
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
      </div>
    </ProfileSection>
  )

  return (
    <main className="mx-auto w-full max-w-[1150px] min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="mb-6">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/users" />}
          className="mb-6 gap-2"
        >
          <ArrowLeft className="size-4" /> Back
        </Button>
        <Card>
          <CardContent className="flex min-w-0 flex-col gap-5 md:flex-row md:items-center md:justify-between">
            <div className="flex min-w-0 items-start gap-4">
              <ReviewAvatar
                className="size-16"
                name={user.fullName}
                fileId={user.avatarFileId}
                path={`/api/v1/users/${encodeURIComponent(user.id)}/avatar-url`}
              />
              <div className="min-w-0">
                <PageTitle>{user.fullName}</PageTitle>
                <p className="mt-1 text-sm [overflow-wrap:anywhere] text-muted-foreground">
                  {user.email}
                </p>
                {user.role && (
                  <Badge variant="secondary" className="mt-3">
                    {user.role}
                  </Badge>
                )}
              </div>
            </div>
            {!editing && (
              <div className="flex flex-wrap items-center gap-2">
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
                    >
                      <Mail className="size-4" />
                      {user.apiStatus === "ACTIVE" ||
                      user.apiStatus === "SUSPENDED"
                        ? "Send recovery link"
                        : "Resend invitation"}
                    </Button>
                  )}
                {canEdit && (
                  <Button type="button" onClick={() => setEditing(true)}>
                    <Pencil className="size-4" /> Edit
                  </Button>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {canEdit && editing ? (
        <UserForm
          mode="edit"
          user={currentUser}
          showHeader={false}
          formId="user-detail-form"
          statusControl={accountStatusControl}
          onCancel={() => setEditing(false)}
          onSaved={() => setEditing(false)}
        />
      ) : (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
          <ProfileSection title="Account details" icon={UserRound}>
            <dl className="grid gap-5 sm:grid-cols-2">
              <ProfileField label="First name" value={user.firstName} />
              <ProfileField label="Middle name" value={user.middleName} />
              <ProfileField label="Last name" value={user.lastName} />
              <ProfileField label="Username" value={user.username} />
            </dl>
          </ProfileSection>
          {accountStatusControl}
        </div>
      )}
    </main>
  )
}
