"use client"

import { useEffect, useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ChevronDown, Globe, ListFilter, EllipsisVertical, Plus, Search } from "lucide-react"
import { toast } from "sonner"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuLabel, DropdownMenuRadioGroup, DropdownMenuRadioItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { opportunityCatalogKeys, setOpportunityCatalogStatus, type OpportunityCatalogFilters } from "@/features/opportunity-catalogs/api/catalog-api"
import { useOpportunityCatalog, useDebouncedCatalogSearch } from "@/features/opportunity-catalogs/hooks/use-opportunity-catalog"

function Content() {
  const access = usePermissions()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState<OpportunityCatalogFilters["status"]>("all")
  const [sortBy, setSortBy] = useState<OpportunityCatalogFilters["sort_by"]>("name")
  const [page, setPage] = useState(1)
  const debouncedSearch = useDebouncedCatalogSearch(search)
  const query = useOpportunityCatalog("sdgs", { page, search: debouncedSearch, status, sort_by: sortBy, sort_order: "asc" })
  const statusMutation = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) => setOpportunityCatalogStatus("sdgs", id, active),
    onSuccess: async (record) => {
      toast.success(`SDG ${record.is_active ? "activated" : "deactivated"}.`)
      await queryClient.invalidateQueries({ queryKey: opportunityCatalogKeys.all("sdgs") })
    },
    onError: (error) => toast.error(error.message),
  })
  const totalPages = Math.max(1, query.data?.meta.total_pages ?? 1)
  useEffect(() => { if (page > totalPages) setPage(totalPages) }, [page, totalPages])

  return (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <div className="mb-6 flex flex-wrap justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-medium tracking-tight"><Globe className="size-5" />SDGs</h1>
          <p className="mt-1 text-sm text-muted-foreground">Manage the Sustainable Development Goals used for volunteer opportunities.</p>
        </div>
        {access.can("sdgs.create") && <Button nativeButton={false} render={<Link href="/dashboard/sdgs/new" />} className="h-9 gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"><Plus className="size-4" />Add SDG</Button>}
      </div>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative w-full sm:w-[280px]"><Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" /><Input value={search} maxLength={255} onChange={(event) => { setSearch(event.target.value); setPage(1) }} placeholder="Search SDGs by name or description..." aria-label="Search SDGs" className="h-9 bg-card pl-9" /></div>
        <DropdownMenu><DropdownMenuTrigger render={<Button variant="outline" className="h-9 gap-2 bg-card" />}><ListFilter className="size-4" />{status === "all" ? "All statuses" : status === "active" ? "Active" : "Inactive"}<ChevronDown className="size-4" /></DropdownMenuTrigger><DropdownMenuContent align="start" className="w-48"><DropdownMenuGroup><DropdownMenuLabel>Status</DropdownMenuLabel><DropdownMenuRadioGroup value={status} onValueChange={(value) => { setStatus(value as OpportunityCatalogFilters["status"]); setPage(1) }}><DropdownMenuRadioItem value="all">All statuses</DropdownMenuRadioItem><DropdownMenuRadioItem value="active">Active</DropdownMenuRadioItem><DropdownMenuRadioItem value="inactive">Inactive</DropdownMenuRadioItem></DropdownMenuRadioGroup></DropdownMenuGroup><DropdownMenuGroup><DropdownMenuLabel>Sort by</DropdownMenuLabel><DropdownMenuRadioGroup value={sortBy} onValueChange={(value) => { setSortBy(value as OpportunityCatalogFilters["sort_by"]); setPage(1) }}><DropdownMenuRadioItem value="name">Name (A–Z)</DropdownMenuRadioItem></DropdownMenuRadioGroup></DropdownMenuGroup></DropdownMenuContent></DropdownMenu>
      </div>
      {query.isError ? <div role="alert" className="rounded-lg border bg-card p-5"><p>{query.error.message || "Could not load SDGs."}</p><Button variant="outline" className="mt-3" onClick={() => void query.refetch()}>Retry</Button></div> : query.isPending ? <div role="status" aria-label="Loading SDGs" className="space-y-3 rounded-lg border bg-card p-4">{Array.from({ length: 7 }, (_, index) => <Skeleton key={index} className="h-7 w-full" />)}</div> : <div className="overflow-hidden rounded-lg border border-border bg-card"><div className="overflow-x-auto"><Table className="w-full min-w-[900px] border-collapse text-left text-sm"><TableHeader><TableRow><TableHead className="w-[25%] px-3 py-2">SDG Name</TableHead><TableHead className="px-3 py-2">SDG Description</TableHead><TableHead className="w-36 px-3 py-2">Status</TableHead><TableHead className="w-20 px-3 py-2">Action</TableHead></TableRow></TableHeader><TableBody>{query.data.data.map((sdg) => <TableRow key={sdg.id}><TableCell className="px-3 py-2 font-medium"><Link href={`/dashboard/sdgs/${sdg.id}/edit`} className="hover:underline">{sdg.name}</Link></TableCell><TableCell className="px-3 py-2">{sdg.description || <span className="italic text-muted-foreground">No description</span>}</TableCell><TableCell className="px-3 py-2"><div className="flex items-center gap-2"><Switch checked={sdg.is_active} disabled={!access.can("sdgs.deactivate") || statusMutation.isPending} onCheckedChange={(active) => statusMutation.mutate({ id: sdg.id, active })} aria-label={`${sdg.is_active ? "Deactivate" : "Activate"} ${sdg.name}`} /><Badge variant={sdg.is_active ? "active" : "inactive"}>{sdg.is_active ? "Active" : "Inactive"}</Badge></div></TableCell><TableCell className="px-3 py-2"><div className="flex items-center gap-1">{access.can("sdgs.update") && <Button variant="ghost" size="icon-sm" nativeButton={false} render={<Link href={`/dashboard/sdgs/${sdg.id}/edit`} />} aria-label={`Edit ${sdg.name}`} title="Edit SDG"><EllipsisVertical className="size-4" /></Button>}</div></TableCell></TableRow>)}{query.data.data.length === 0 && <TableRow><TableCell colSpan={4} className="py-14 text-center"><Globe className="mx-auto mb-3 size-8 text-muted-foreground" /><p className="font-medium">No SDGs found</p><p className="mt-1 text-muted-foreground">{search || status !== "all" ? "Try a different search or filter." : "Add an SDG to get started."}</p></TableCell></TableRow>}</TableBody></Table></div><DataTablePagination page={Math.min(page, totalPages)} pageSize={query.data.meta.page_size} totalItems={query.data.meta.total_items} onPageChange={setPage} /></div>}
    </main>
  )
}

export function SdgsPage() {
  return <PermissionGate permissions="sdgs.read"><Content /></PermissionGate>
}
