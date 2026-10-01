"use client"

import { useMemo, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import Link from "next/link"
import { Mail, MoreHorizontal, Plus, Search, ShieldCheck, UserRoundPlus } from "lucide-react"

import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { DropdownMenu, DropdownMenuContent, DropdownMenuRadioGroup, DropdownMenuRadioItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { UserStatusBadge } from "@/features/users/components/user-status-badge"
import { demoUsers } from "@/features/users/data/demo-users"
import { useDemoUsers } from "@/features/users/hooks/use-demo-users"
import { useManagedUsers } from "@/features/users/hooks/use-managed-users"
import { resendDemoActivation, updateDemoUserStatus } from "@/features/users/lib/demo-user-storage"
import { resendManagedUserAccessLink, updateManagedUserStatus } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/query-keys"
import type { ManagedUser, ManagedUserStatus } from "@/features/users/types/managed-user"

type Filter = "ALL" | ManagedUserStatus
const statusName: Record<ManagedUserStatus, string> = { ACTIVE: "Active", INACTIVE: "Inactive", PENDING: "Pending" }
const initials = (name: string) => name.split(/\s+/).map((part) => part[0]).slice(0, 2).join("").toUpperCase()

export function UsersPage() {
  const queryClient = useQueryClient()
  const apiUsers = useManagedUsers()
  const demoStore = useDemoUsers()
  const isUsingApi = apiUsers.isSuccess
  const users = apiUsers.data ?? (apiUsers.isError ? (demoStore ?? demoUsers) : [])
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState<Filter>("ALL")
  const [page, setPage] = useState(1)

  const statusMutation = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) => updateManagedUserStatus(id, active),
    onSuccess: async (_, variables) => {
      toast.success(variables.active ? "User activated." : "User deactivated.")
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.all })
    },
    onError: (error) => toast.error(error instanceof Error ? error.message : "Could not update user status."),
  })
  const resendMutation = useMutation({
    mutationFn: resendManagedUserAccessLink,
    onSuccess: async () => {
      toast.success("Account access link sent.")
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.all })
    },
    onError: (error) => toast.error(error instanceof Error ? error.message : "Could not send the account access link."),
  })

  const filtered = useMemo(() => users.filter((user) => {
    const text = `${user.fullName} ${user.email} ${user.role}`.toLowerCase()
    return text.includes(search.trim().toLowerCase()) && (filter === "ALL" || user.status === filter)
  }), [filter, search, users])
  const pageSize = 5
  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize))
  const currentPage = Math.min(page, pageCount)
  const visibleUsers = filtered.slice((currentPage - 1) * pageSize, currentPage * pageSize)

  function toggle(user: ManagedUser, checked: boolean) {
    if (isUsingApi) statusMutation.mutate({ id: user.id, active: checked })
    else updateDemoUserStatus(user.id, checked)
  }
  function resend(user: ManagedUser) {
    if (isUsingApi) resendMutation.mutate(user.id)
    else {
      resendDemoActivation(user.id)
      toast.success(`Demo invitation resent to ${user.email}.`)
    }
  }

  return <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4"><div><h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight sm:text-2xl"><UserRoundPlus className="size-5" /> User Accounts</h1><p className="mt-1 text-sm text-muted-foreground">Manage user accounts, roles, invitations, and access permissions across the platform.</p></div><Button nativeButton={false} render={<Link href="/dashboard/users/new" />} className="h-9 gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"><Plus className="size-4" /> New User</Button></div>
    {apiUsers.isError ? <div role="alert" className="mb-4 rounded-md border border-border bg-card px-3 py-2 text-sm text-muted-foreground">The user API is unavailable. Showing demo users; changes here are saved only in this browser.<Button type="button" variant="link" size="sm" onClick={() => void apiUsers.refetch()} className="ml-1 h-auto p-0">Retry</Button></div> : null}
    <div className="mb-4 flex flex-wrap items-center gap-3"><div className="relative w-full max-w-sm"><Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" /><Input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1) }} placeholder="Search by name, email or role" aria-label="Search users" className="h-9 bg-card pl-9" /></div><DropdownMenu><DropdownMenuTrigger render={<Button variant="outline" className="h-9 gap-2 bg-card"><ShieldCheck className="size-4 text-muted-foreground" />{filter === "ALL" ? "Status" : statusName[filter]}</Button>} /><DropdownMenuContent align="start" className="w-40"><DropdownMenuRadioGroup value={filter} onValueChange={(value) => { setFilter(value as Filter); setPage(1) }}><DropdownMenuRadioItem value="ALL">All statuses</DropdownMenuRadioItem><DropdownMenuRadioItem value="ACTIVE">Active</DropdownMenuRadioItem><DropdownMenuRadioItem value="INACTIVE">Inactive</DropdownMenuRadioItem><DropdownMenuRadioItem value="PENDING">Pending</DropdownMenuRadioItem></DropdownMenuRadioGroup></DropdownMenuContent></DropdownMenu></div>
    {apiUsers.isPending ? (
      <div role="status" aria-label="Loading user accounts" className="overflow-hidden rounded-lg border border-border bg-card"><div className="grid grid-cols-4 gap-4 border-b border-border bg-muted/60 px-4 py-3 sm:grid-cols-7">{Array.from({ length: 7 }, (_, index) => <Skeleton key={index} className="h-4" />)}</div><div className="divide-y divide-border">{Array.from({ length: 5 }, (_, row) => <div key={row} className="grid grid-cols-4 items-center gap-4 px-4 py-4 sm:grid-cols-7">{Array.from({ length: 7 }, (_, column) => <Skeleton key={column} className={column === 0 ? "h-7 w-28" : "h-4 w-full"} />)}</div>)}</div></div>
    ) : (
      <div className="overflow-hidden rounded-lg border border-border bg-card"><div className="overflow-x-auto"><table className="w-full min-w-[1050px] table-fixed border-collapse text-left text-sm"><colgroup><col className="w-[18%]"/><col className="w-[17%]"/><col className="w-[16%]"/><col className="w-[17%]"/><col className="w-[15%]"/><col className="w-[12%]"/><col className="w-[5%]"/></colgroup><thead className="bg-muted/60 text-xs font-medium text-muted-foreground"><tr><th className="px-3 py-3">User Details</th><th className="px-3 py-3">Email</th><th className="px-3 py-3">User Roles</th><th className="px-3 py-3">Last Login</th><th className="px-3 py-3">Status</th><th className="px-3 py-3">Invitation</th><th className="px-2 py-3"><span className="sr-only">Edit user</span></th></tr></thead><tbody className="divide-y divide-border">{visibleUsers.map((user) => <tr key={user.id} className="hover:bg-muted/30"><td className="px-3 py-2.5"><Link href={`/dashboard/users/${user.id}`} className="flex min-w-0 items-center gap-2 hover:underline"><Avatar className="size-7 shrink-0"><AvatarFallback className="bg-orange-100 text-[10px] text-orange-800">{initials(user.fullName)}</AvatarFallback></Avatar><span className="truncate font-medium">{user.fullName}</span></Link></td><td className="truncate px-3 py-2.5">{user.email}</td><td className="px-3 py-2.5"><span className="inline-block max-w-full truncate rounded-full border border-border bg-background px-2 py-0.5 text-xs">{user.role}</span></td><td className="truncate px-3 py-2.5 text-muted-foreground">{user.lastLogin}</td><td className="px-3 py-2.5"><div className="flex items-center gap-2"><Switch checked={user.status === "ACTIVE"} onCheckedChange={(checked) => toggle(user, checked)} disabled={statusMutation.isPending} aria-label={`${user.status === "ACTIVE" ? "Deactivate" : "Activate"} ${user.fullName}`} className="shrink-0"/><UserStatusBadge status={user.status}/></div></td><td className="px-3 py-2.5"><Button type="button" variant="ghost" size="sm" onClick={() => resend(user)} disabled={resendMutation.isPending || (isUsingApi && user.apiStatus === "DEACTIVATED")} className="h-8 gap-2 px-2"><Mail className="size-4"/><span>{isUsingApi && user.apiStatus === "ACTIVE" ? "Recovery" : "Resend"}</span></Button></td><td className="px-2 py-2.5"><Button variant="ghost" size="icon-sm" nativeButton={false} render={<Link href={`/dashboard/users/${user.id}`} />} aria-label={`View ${user.fullName}`}><MoreHorizontal className="size-4"/></Button></td></tr>)}{filtered.length === 0 ? <tr><td colSpan={7} className="px-4 py-12 text-center text-sm text-muted-foreground">No users match your search. Try another name or status.</td></tr> : null}</tbody></table></div><DataTablePagination page={currentPage} pageSize={pageSize} totalItems={filtered.length} onPageChange={setPage}/></div>
    )}
  </main>
}
