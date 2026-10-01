"use client"

import { toast } from "sonner"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import Link from "next/link"
import { useParams } from "next/navigation"
import { ArrowLeft, Mail } from "lucide-react"

import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { Skeleton } from "@/components/ui/skeleton"
import { UserForm } from "@/features/users/components/user-form"
import { UserStatusBadge } from "@/features/users/components/user-status-badge"
import { useDemoUsers } from "@/features/users/hooks/use-demo-users"
import { useManagedUser } from "@/features/users/hooks/use-managed-users"
import { resendManagedUserAccessLink, updateManagedUserStatus } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/query-keys"
import {
  resendDemoActivation,
  updateDemoUserStatus,
} from "@/features/users/lib/demo-user-storage"

export function UserDetailsPage() {
  const params = useParams<{ userId: string }>()
  const queryClient = useQueryClient()
  const apiUserQuery = useManagedUser(params.userId)
  const demoUsers = useDemoUsers()
  const apiBacked = Boolean(apiUserQuery.data)
  const user = apiUserQuery.data ?? demoUsers?.find((item) => item.id === params.userId)
  const statusMutation = useMutation({
    mutationFn: (active: boolean) => updateManagedUserStatus(params.userId, active),
    onSuccess: async () => {
      toast.success("User status updated.")
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.all })
    },
    onError: (error) => toast.error(error instanceof Error ? error.message : "Could not update user status."),
  })
  const resendMutation = useMutation({
    mutationFn: () => resendManagedUserAccessLink(params.userId),
    onSuccess: async () => {
      toast.success("Account access link sent.")
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.all })
    },
    onError: (error) => toast.error(error instanceof Error ? error.message : "Could not send the account access link."),
  })

  if (apiUserQuery.isPending || (!apiBacked && demoUsers === null)) {
    return (
      <main role="status" aria-label="Loading user account" className="mx-auto w-full max-w-[1050px] space-y-5 p-5 sm:p-7 lg:p-10">
        <Skeleton className="h-8 w-20" />
        <div className="flex items-center gap-3"><Skeleton className="size-11 rounded-full" /><div className="space-y-2"><Skeleton className="h-5 w-40" /><Skeleton className="h-4 w-64" /></div></div>
        <Skeleton className="h-14 w-full" />
        <div className="grid grid-cols-1 gap-5 rounded-xl border border-border bg-card p-5 sm:grid-cols-2">{Array.from({ length: 14 }, (_, index) => <div key={index} className="space-y-2"><Skeleton className="h-4 w-24" /><Skeleton className="h-9 w-full" /></div>)}</div>
      </main>
    )
  }

  if (!user) {
    return (
      <main className="mx-auto max-w-3xl p-8">
        <h1 className="text-xl font-semibold">User not found</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          This demo account may have been cleared from this browser.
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
    if (apiBacked) statusMutation.mutate(active)
    else updateDemoUserStatus(currentUser.id, active)
  }

  function resendInvitation() {
    if (apiBacked) resendMutation.mutate()
    else {
      resendDemoActivation(currentUser.id)
      toast.success(`Demo invitation resent to ${currentUser.email}.`)
    }
  }

  return (
    <main className="mx-auto w-full max-w-[1050px] p-5 sm:p-7 lg:p-10">
      <div className="mb-5">
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/users" />}
          className="mb-4 h-8 gap-2 bg-card"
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
              <h1 className="font-semibold">{user.fullName}</h1>
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              {user.email} · {user.role}
            </p>
          </div>
        </div>
      </div>

      <div className="mb-4 flex items-center gap-3 rounded-lg border border-border bg-card px-4 py-3">
        <Switch
          checked={user.status === "ACTIVE"}
          onCheckedChange={changeStatus}
          disabled={statusMutation.isPending}
          aria-label="User account active status"
        />
        <UserStatusBadge status={user.status} />
        <span className="ml-auto text-xs text-muted-foreground">Change account status</span>
      </div>

      {apiBacked ? (
        <section className="rounded-xl border border-border bg-card p-5 sm:p-6" aria-label="User account details">
          <div className="grid gap-4 sm:grid-cols-2">
            <ReadOnlyDetail label="Full name" value={user.fullName} />
            <ReadOnlyDetail label="Email" value={user.email} />
            <ReadOnlyDetail label="Contact number" value={user.phone || "Not provided"} />
            <ReadOnlyDetail label="Assigned role" value={user.role} />
          </div>
          <p className="mt-4 text-xs text-muted-foreground">The documented API does not provide the additional profile fields or a user profile update endpoint.</p>
        </section>
      ) : (
        <UserForm mode="edit" user={user} showHeader={false} showActions={false} formId="user-detail-form" />
      )}
      <section className="mt-5 rounded-xl border border-border bg-card p-5 sm:p-6" aria-labelledby="account-activity-heading">
        <h2 id="account-activity-heading" className="text-sm font-semibold">Account activity</h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <ReadOnlyDetail label="Activation link sent" value={user.activationSent} />
          <ReadOnlyDetail label="Last login" value={user.lastLogin} />
        </div>
      </section>
      <div className="mt-5 flex flex-wrap items-center justify-end gap-3 border-t border-border pt-4">
        <Button type="button" variant="outline" onClick={resendInvitation} disabled={resendMutation.isPending || (apiBacked && user.apiStatus === "DEACTIVATED")} className="gap-2">
          <Mail className="size-4" /> {user.apiStatus === "ACTIVE" || user.apiStatus === "SUSPENDED" ? "Send recovery link" : "Resend invitation"}
        </Button>
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href="/dashboard/users" />}
        >
          Cancel
        </Button>
        {!apiBacked ? <Button
          type="submit"
          form="user-detail-form"
          className="bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
        >
          Save Changes
        </Button> : null}
      </div>
    </main>
  )
}

function ReadOnlyDetail({ label, value }: { label: string; value: string }) {
  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">{label}</p>
      <div className="rounded-lg border border-border bg-card px-3 py-2 text-sm text-muted-foreground">
        {value}
      </div>
    </div>
  )
}
