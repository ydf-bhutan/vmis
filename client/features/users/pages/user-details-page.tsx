"use client"

import { BannerPattern } from "@/components/banner-pattern"
import { useState } from "react"
import { toast } from "sonner"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import Link from "next/link"
import { useParams, useRouter } from "next/navigation"
import {
  ArrowLeft,
  ClipboardList,
  HeartHandshake,
  IdCard,
  Pencil,
  ShieldCheck,
  Trash2,
} from "lucide-react"

import { PageTitle } from "@/components/page-title"
import { ProfileField, ProfileSection } from "@/components/profile-section"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { confirmLeave } from "@/lib/leave-guard"
import { Card, CardContent } from "@/components/ui/card"
import { Switch } from "@/components/ui/switch"
import { Skeleton } from "@/components/ui/skeleton"
import { UserForm } from "@/features/users/components/user-form"
import {
  AccountActions,
  type AccountAction,
} from "@/features/users/components/account-actions"
import {
  DeleteUserDialog,
  useUserDeletion,
} from "@/features/users/components/delete-user-dialog"
import { formatDay } from "@/features/management/lib/workflow"
import {
  ManagedProfileDetails,
  ManagedProfileSidebar,
} from "@/features/portfolios/components/managed-profile-details"
import { useManagedPortfolio } from "@/features/portfolios/hooks"
import { UserStatusBadge } from "@/features/users/components/user-status-badge"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { useManagedUser } from "@/features/users/hooks/use-managed-users"
import { useAccessLinkAction } from "@/features/users/hooks/use-access-link-action"
import { updateManagedUserStatus } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"

export function UserDetailsPage({
  startEditing = false,
}: {
  startEditing?: boolean
}) {
  const [editRequested, setEditing] = useState(startEditing)
  const access = usePermissions()
  const canEdit = access.can(["users.update", "roles.assign"])
  const editing = canEdit && editRequested
  const router = useRouter()
  const params = useParams<{ userId: string }>()
  const queryClient = useQueryClient()
  const apiUserQuery = useManagedUser(params.userId)
  const user = apiUserQuery.data
  const [deleting, setDeleting] = useState(false)
  const deletion = useUserDeletion(user)
  const signedInUser = useCurrentUser()
  const profileQuery = useManagedPortfolio(
    params.userId,
    Boolean(user?.canManageProfile)
  )
  const profile = user?.canManageProfile ? profileQuery.data : undefined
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
  const accessLink = useAccessLinkAction(user)
  // The form keeps the profile it opens with, so wait until that has loaded.
  const profilePending = Boolean(
    user?.canManageProfile && profileQuery.isPending
  )
  function stopEditing() {
    setEditing(false)
    // Drop ?edit=true so refreshing does not reopen the form.
    if (startEditing)
      router.replace(`/dashboard/users/${encodeURIComponent(params.userId)}`)
  }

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
  const ownAccount = signedInUser.data?.id === user.id
  function changeStatus(active: boolean) {
    statusMutation.mutate(active)
  }

  const actions: AccountAction[] = []
  const profilePath = encodeURIComponent(user.id)
  if (user.canViewVolunteerProfile)
    actions.push({
      label: "View volunteer profile",
      icon: HeartHandshake,
      href: `/dashboard/volunteers/${profilePath}`,
    })
  if (user.canViewCoordinatorProfile)
    actions.push({
      label: "View coordinator profile",
      icon: ClipboardList,
      href: `/dashboard/coordinators/${profilePath}`,
    })
  if (accessLink) actions.push(accessLink)
  if (deletion.visible && !deletion.disabled)
    actions.push({
      label: "Delete account",
      icon: Trash2,
      onSelect: () => setDeleting(true),
      destructive: true,
    })

  const accountStatusControl = (
    <ProfileSection title="Account status" icon={ShieldCheck}>
      <div className="space-y-4">
        <p className="text-sm leading-relaxed text-muted-foreground">
          {ownAccount
            ? "You cannot deactivate your own account. Another administrator can do it for you."
            : "Disabling the account immediately prevents the user from logging in."}
        </p>
        <div className="flex items-center justify-between gap-4">
          <UserStatusBadge status={currentUser.status} />
          {!ownAccount &&
            access.can(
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
        <Card className="relative">
          <BannerPattern variant="spaced" />
          <CardContent className="relative flex min-w-0 flex-col gap-5 md:flex-row md:items-center md:justify-between">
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
            {editing && !profilePending && (
              <Button
                type="button"
                variant="outline"
                className="shrink-0"
                onClick={() => confirmLeave(stopEditing)}
              >
                Close
              </Button>
            )}
            {!editing && (actions.length > 0 || canEdit) && (
              <div className="flex shrink-0 flex-wrap items-center gap-2">
                <AccountActions actions={actions} />
                {canEdit && (
                  <Button
                    type="button"
                    onClick={() => setEditing(true)}
                    disabled={profilePending}
                  >
                    <Pencil className="size-4" /> Edit
                  </Button>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {editing && !profilePending ? (
        <UserForm
          user={currentUser}
          profile={profile}
          formId="user-detail-form"
          statusControl={accountStatusControl}
          onSaved={stopEditing}
        />
      ) : (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0 space-y-6">
            <ProfileSection title="Account details" icon={IdCard}>
              <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
                <ProfileField label="First name" value={user.firstName} />
                <ProfileField label="Last name" value={user.lastName} />
                <ProfileField label="Username" value={user.username} />
                <ProfileField
                  label="Email verified"
                  value={
                    user.emailVerifiedAt
                      ? formatDay(user.emailVerifiedAt)
                      : "No"
                  }
                />
                <ProfileField label="Last sign-in" value={user.lastLogin} />
                <ProfileField
                  label="Account created"
                  value={formatDay(user.createdAt)}
                />
              </dl>
            </ProfileSection>
            {profilePending && (
              <div role="status" aria-label="Loading profile details">
                <Skeleton className="h-64 w-full rounded-xl" />
              </div>
            )}
            {profileQuery.isError && (
              <p role="alert" className="text-sm text-destructive">
                Profile details could not be loaded.{" "}
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => void profileQuery.refetch()}
                >
                  Try again
                </Button>
              </p>
            )}
            {profile && <ManagedProfileDetails data={profile} />}
          </div>
          <div className="min-w-0 space-y-6">
            {accountStatusControl}
            {profile && <ManagedProfileSidebar data={profile} />}
          </div>
        </div>
      )}
      <DeleteUserDialog
        user={currentUser}
        open={deleting}
        onOpenChange={setDeleting}
        onDeleted={() => router.replace("/dashboard/users")}
      />
    </main>
  )
}
