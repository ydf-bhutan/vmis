"use client"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { EllipsisVertical, LibraryBig, Plus, Search } from "lucide-react"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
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
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { setResourceActive } from "../api/resources-api"
import { ResourceStatusBadge } from "../components/resource-status-badge"
import { resourceKeys, useManagedResources } from "../hooks/use-resources"
import type { ResourceFilters, ResourceSummary } from "../types/resource"

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "long",
    year: "numeric",
  }).format(new Date(value))
}

export function ResourcesManagementPage() {
  const access = usePermissions()
  const manager = access.can("resources.read")
  const queryClient = useQueryClient()
  const [search, setSearch] = useState("")
  const [changingStatus, setChangingStatus] = useState<{
    id: string
    active: boolean
  } | null>(null)
  const debounced = useDebouncedSearch(search.trim())
  const [filters, setFilters] = useState<Omit<ResourceFilters, "search">>({
    page: 1,
    status: "ALL",
    category_id: "ALL",
    sort_by: "created_at",
    sort_order: "desc",
  })
  const query = useManagedResources({ ...filters, search: debounced })
  const setFilter = <K extends keyof typeof filters>(
    key: K,
    value: (typeof filters)[K]
  ) =>
    setFilters((current) => ({
      ...current,
      [key]: value,
      page: key === "page" ? (value as number) : 1,
    }))

  const statusMutation = useMutation({
    mutationFn: ({
      record,
      active,
    }: {
      record: ResourceSummary
      active: boolean
    }) => setResourceActive(record.id, active),
    onMutate: ({ record, active }) =>
      setChangingStatus({ id: record.id, active }),
    onSuccess: async (resource) => {
      toast.success(
        resource.status === "ACTIVE"
          ? "Resource activated."
          : "Resource made inactive."
      )
      await queryClient.invalidateQueries({ queryKey: resourceKeys.all })
      setChangingStatus(null)
    },
    onError: (error) => {
      setChangingStatus(null)
      toast.error(error.message)
    },
  })

  return (
    <main className="w-full min-w-0 p-5 sm:p-7 lg:p-8">
      <PageTitle icon={LibraryBig}>Resources Library</PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        {manager
          ? "Manage documents, guides, and learning materials for volunteers and coordinators."
          : "Browse documents, guides, and learning materials available to you."}
      </p>

      <ListToolbar
        className="mt-7 mb-4"
        actions={
          access.can("resources.create") && (
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/resources/new" />}
            >
              <Plus className="size-4" /> New Resource
            </Button>
          )
        }
      >
        <div className="relative w-full sm:w-96">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setFilter("page", 1)
            }}
            placeholder="Search..."
            aria-label="Search resources"
            className="bg-card pl-9"
          />
        </div>
        {manager && (
          <Select
            value={filters.status}
            onValueChange={(value) =>
              setFilter("status", (value ?? "ALL") as ResourceFilters["status"])
            }
          >
            <SelectTrigger
              aria-label="Filter resources by status"
              className="w-full bg-card sm:w-36"
            >
              <SelectValue>
                {filters.status === "ALL"
                  ? "Status"
                  : filters.status === "DRAFT"
                    ? "Inactive"
                    : filters.status.charAt(0) +
                      filters.status.slice(1).toLowerCase()}
              </SelectValue>
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="ALL">All statuses</SelectItem>
              <SelectItem value="DRAFT">Inactive</SelectItem>
              <SelectItem value="ACTIVE">Active</SelectItem>
              <SelectItem value="ARCHIVED">Archived</SelectItem>
            </SelectContent>
          </Select>
        )}
      </ListToolbar>

      {query.isError ? (
        <div role="alert" className="rounded-lg border bg-card p-5">
          <p>{query.error.message}</p>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() => void query.refetch()}
          >
            Retry
          </Button>
        </div>
      ) : query.isPending ? (
        <div className="space-y-4 rounded-lg border bg-card p-5" role="status">
          {Array.from({ length: 5 }, (_, index) => (
            <Skeleton key={index} className="h-7 w-full" />
          ))}
        </div>
      ) : query.data.data.length === 0 ? (
        <ListEmptyState
          icon={LibraryBig}
          title="No resources yet"
          description="Documents, guides, and learning materials will appear here once they are available."
          filtered={Boolean(
            search.trim() ||
            filters.status !== "ALL" ||
            filters.category_id !== "ALL" ||
            filters.page > 1
          )}
          onReset={() => {
            setSearch("")
            setFilters({
              ...filters,
              page: 1,
              status: "ALL",
              category_id: "ALL",
            })
          }}
          createAction={
            access.can("resources.create") && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/resources/new" />}
              >
                <Plus />
                New Resource
              </Button>
            )
          }
        />
      ) : (
        <div className="min-w-0 overflow-hidden rounded-lg border bg-card">
          <Table className="min-w-[900px] table-fixed text-sm">
            <TableHeader>
              <TableRow>
                <TableHead className="w-[22%] pl-4">Resources Name</TableHead>
                <TableHead className="w-[15%]">Category</TableHead>
                <TableHead className="w-[22%]">Date Added</TableHead>
                <TableHead className="w-[20%]">Access</TableHead>
                <TableHead className="w-[17%]">Status</TableHead>
                <TableHead className="w-14 text-center">
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {query.data.data.map((record) => (
                <TableRow key={record.id}>
                  <TableCell
                    className="truncate pl-4 font-medium"
                    title={record.name}
                  >
                    {record.name}
                  </TableCell>
                  <TableCell className="truncate" title={record.category.name}>
                    {record.category.name}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {formatDate(record.created_at)}
                  </TableCell>
                  <TableCell
                    className="max-w-56 truncate"
                    title={record.access_label}
                  >
                    {record.access_label}
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <Switch
                        checked={
                          changingStatus?.id === record.id
                            ? changingStatus.active
                            : record.status === "ACTIVE"
                        }
                        disabled={
                          !access.can("resources.update") ||
                          record.status === "ARCHIVED" ||
                          statusMutation.isPending
                        }
                        onCheckedChange={(active) =>
                          statusMutation.mutate({ record, active })
                        }
                        aria-label={`${record.status === "ACTIVE" ? "Make inactive" : "Activate"} ${record.name}`}
                      />
                      <ResourceStatusBadge
                        status={record.status}
                        draftLabel="Inactive"
                      />
                    </div>
                  </TableCell>
                  <TableCell className="text-center">
                    {access.can("resources.update") ? (
                      <Button
                        nativeButton={false}
                        render={
                          <Link
                            href={`/dashboard/resources/${record.id}/edit`}
                          />
                        }
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`Edit ${record.name}`}
                        title="Edit resource"
                      >
                        <EllipsisVertical className="size-4" />
                      </Button>
                    ) : (
                      <span className="text-muted-foreground">—</span>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <DataTablePagination
            page={filters.page}
            pageSize={query.data.meta.page_size}
            totalItems={query.data.meta.total_items}
            onPageChange={(page) => setFilter("page", page)}
          />
        </div>
      )}
    </main>
  )
}
