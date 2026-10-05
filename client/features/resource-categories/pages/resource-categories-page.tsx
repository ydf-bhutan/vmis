"use client"

import { useMemo, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import Link from "next/link"
import {
  Folder,
  MoreHorizontal,
  Plus,
  Search,
  SlidersHorizontal,
} from "lucide-react"

import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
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
import { updateResourceCategoryStatus } from "@/features/resource-categories/api/resource-categories-api"
import { resourceCategoryKeys } from "@/features/resource-categories/api/query-keys"
import { useResourceCategories } from "@/features/resource-categories/hooks/use-resource-categories"

type StatusFilter = "ALL" | "ACTIVE" | "INACTIVE"

export function ResourceCategoriesPage() {
  const queryClient = useQueryClient()
  const categoriesQuery = useResourceCategories()
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState<StatusFilter>("ALL")
  const [page, setPage] = useState(1)
  const pageSize = 10
  const categories = useMemo(
    () => categoriesQuery.data ?? [],
    [categoriesQuery.data]
  )

  const statusMutation = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      updateResourceCategoryStatus(id, active),
    onSuccess: async (_, variables) => {
      toast.success(
        variables.active
          ? "Resource category activated."
          : "Resource category deactivated."
      )
      await queryClient.invalidateQueries({
        queryKey: resourceCategoryKeys.all,
      })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not update category status."
      ),
  })

  const filtered = useMemo(
    () =>
      categories.filter((category) => {
        const matchesSearch = `${category.name} ${category.description ?? ""}`
          .toLowerCase()
          .includes(search.trim().toLowerCase())
        const matchesStatus =
          status === "ALL" || (status === "ACTIVE") === category.is_active
        return matchesSearch && matchesStatus
      }),
    [categories, search, status]
  )
  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize))
  const currentPage = Math.min(page, pageCount)
  const visible = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  return (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight sm:text-2xl">
            <Folder className="size-5" /> Resource Category Management
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Organize the categories used to classify volunteer resources.
          </p>
        </div>
        <Button
          nativeButton={false}
          render={<Link href="/dashboard/resource-categories/new" />}
          className="h-9 gap-2"
        >
          <Plus className="size-4" /> Add Resource Category
        </Button>
      </div>

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="relative w-full max-w-sm">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              onChange={(event) => {
                setSearch(event.target.value)
                setPage(1)
              }}
              placeholder="Search resource categories"
              aria-label="Search resource categories"
              className="h-9 bg-card pl-9"
            />
          </div>
          <div>
            <DropdownMenu>
              <DropdownMenuTrigger
                render={
                  <Button variant="outline" className="h-9 gap-2 bg-card" />
                }
              >
                <SlidersHorizontal className="size-4 text-muted-foreground" />
                {status === "ALL"
                  ? "Status"
                  : status === "ACTIVE"
                    ? "Active"
                    : "Inactive"}
              </DropdownMenuTrigger>
              <DropdownMenuContent align="start" className="w-40">
                <DropdownMenuRadioGroup
                  value={status}
                  onValueChange={(value) => {
                    setStatus(value as StatusFilter)
                    setPage(1)
                  }}
                >
                  <DropdownMenuRadioItem value="ALL">
                    All statuses
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="ACTIVE">
                    Active
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="INACTIVE">
                    Inactive
                  </DropdownMenuRadioItem>
                </DropdownMenuRadioGroup>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>
      </div>

      {categoriesQuery.isError ? (
        <div
          role="alert"
          className="mb-4 rounded-md border border-destructive/30 bg-card px-4 py-3 text-sm"
        >
          <span>Resource categories could not be loaded.</span>
          <Button
            type="button"
            variant="link"
            size="sm"
            onClick={() => void categoriesQuery.refetch()}
            className="ml-2 h-auto p-0"
          >
            Retry
          </Button>
        </div>
      ) : null}

      {categoriesQuery.isPending ? (
        <div
          role="status"
          aria-label="Loading resource categories"
          className="overflow-hidden rounded-lg border border-border bg-card"
        >
          <div className="grid grid-cols-4 gap-4 border-b border-border bg-muted/60 px-4 py-3">
            {Array.from({ length: 4 }, (_, index) => (
              <Skeleton key={index} className="h-4" />
            ))}
          </div>
          <div className="divide-y divide-border">
            {Array.from({ length: 6 }, (_, row) => (
              <div
                key={row}
                className="grid grid-cols-4 items-center gap-4 px-4 py-4"
              >
                {Array.from({ length: 4 }, (_, column) => (
                  <Skeleton
                    key={column}
                    className={column === 0 ? "h-4 w-8" : "h-4 w-full"}
                  />
                ))}
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <div className="overflow-x-auto">
            <Table className="w-full min-w-[760px] table-fixed border-collapse text-left text-sm">
              <colgroup>
                <col className="w-[29%]" />
                <col className="w-[40%]" />
                <col className="w-[25%]" />
                <col className="w-[6%]" />
              </colgroup>
              <TableHeader className="bg-muted/60 text-xs font-medium text-muted-foreground">
                <TableRow>
                  <TableHead className="px-4 py-2">
                    Resource Category Name
                  </TableHead>
                  <TableHead className="px-4 py-2">Description</TableHead>
                  <TableHead className="px-4 py-2">Status</TableHead>
                  <TableHead className="px-2 py-2">
                    <span className="sr-only">Actions</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody className="divide-y divide-border">
                {visible.map((category, index) => (
                  <TableRow key={category.id} className="hover:bg-muted/30">
                    <TableCell
                      className="truncate px-4 py-2 font-medium"
                      title={category.name}
                    >
                      {category.name}
                    </TableCell>
                    <TableCell
                      className="truncate px-4 py-2 text-muted-foreground"
                      title={category.description ?? "No description"}
                    >
                      {category.description || (
                        <span className="italic">No description</span>
                      )}
                    </TableCell>
                    <TableCell className="px-4 py-2">
                      <div className="flex items-center gap-2">
                        <Switch
                          checked={category.is_active}
                          onCheckedChange={(active) =>
                            statusMutation.mutate({ id: category.id, active })
                          }
                          disabled={statusMutation.isPending}
                          aria-label={`${category.is_active ? "Deactivate" : "Activate"} ${category.name}`}
                        />
                        <span
                          className={`rounded-full border px-2 py-0.5 text-xs ${category.is_active ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-border bg-muted text-muted-foreground"}`}
                        >
                          {category.is_active ? "Active" : "Inactive"}
                        </span>
                      </div>
                    </TableCell>
                    <TableCell className="px-2 py-2">
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        nativeButton={false}
                        render={
                          <Link
                            href={`/dashboard/resource-categories/${category.id}/edit`}
                          />
                        }
                        aria-label={`Edit ${category.name}`}
                        title="Edit category"
                      >
                        <MoreHorizontal className="size-4" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
                {filtered.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={5} className="px-4 py-14 text-center">
                      <Folder className="mx-auto mb-3 size-8 text-muted-foreground/50" />
                      <p className="font-medium">
                        No resource categories found
                      </p>
                      <p className="mt-1 text-sm text-muted-foreground">
                        Try a different search or add a category.
                      </p>
                    </TableCell>
                  </TableRow>
                ) : null}
              </TableBody>
            </Table>
          </div>
          <DataTablePagination
            page={currentPage}
            pageSize={pageSize}
            totalItems={filtered.length}
            onPageChange={setPage}
          />
        </div>
      )}
    </main>
  )
}
