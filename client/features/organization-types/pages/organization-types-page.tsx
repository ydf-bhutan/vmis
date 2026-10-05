"use client"

import { useMemo, useState } from "react"
import Link from "next/link"
import { toast } from "sonner"
import {
  ChevronDown,
  Building2,
  ListFilter,
  MoreVertical,
  Pencil,
  Plus,
  Search,
  Trash2,
} from "lucide-react"

import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table"
import { ConfirmDeleteDialog } from "@/features/dashboard/components/confirm-delete-dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { Skeleton } from "@/components/ui/skeleton"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { useDemoOrganizationTypes } from "@/features/organization-types/hooks/use-demo-organization-types"
import {
  deleteDemoOrganizationType,
  updateDemoOrganizationTypeStatus,
} from "@/features/organization-types/lib/demo-organization-type-storage"

type Sort = "NUMBER" | "NAME"

export function OrganizationTypesPage() {
  const organizationTypes = useDemoOrganizationTypes()
  const [search, setSearch] = useState("")
  const [sort, setSort] = useState<Sort>("NUMBER")
  const [range, setRange] = useState("ALL")
  const [deleteTarget, setDeleteTarget] = useState<{
    id: string
    name: string
  } | null>(null)
  const [page, setPage] = useState(1)
  const filtered = useMemo(
    () =>
      (organizationTypes ?? [])
        .filter((organizationType) => {
          return (
            `${organizationType.number} ${organizationType.name} ${organizationType.description}`
              .toLowerCase()
              .includes(search.trim().toLowerCase()) &&
            (range === "ALL" ||
              (range === "ACTIVE"
                ? organizationType.active
                : !organizationType.active))
          )
        })
        .sort((a, b) =>
          sort === "NAME" ? a.name.localeCompare(b.name) : a.number - b.number
        ),
    [organizationTypes, search, sort, range]
  )
  const pageSize = 10
  const currentPage = Math.min(
    page,
    Math.max(1, Math.ceil(filtered.length / pageSize))
  )
  const visible = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  function remove(id: string) {
    try {
      deleteDemoOrganizationType(id)
      setDeleteTarget(null)
      toast.success("Focus area deleted from demo records.")
    } catch {
      toast.error("Unable to save changes in this browser. Please try again.")
    }
  }

  return (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <div className="mb-6">
        <h1 className="flex items-center gap-2 text-xl font-medium tracking-tight">
          <Building2 className="size-5" />
          Organization Type Management
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Create and manage organization types used to categorize institutions
          and participating organizations.
        </p>
      </div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex w-full flex-wrap items-center gap-3 sm:w-auto">
          <div className="relative w-full sm:w-[280px]">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              onChange={(event) => {
                setSearch(event.target.value)
                setPage(1)
              }}
              placeholder="Search Organization Types"
              aria-label="Search organization types"
              className="h-9 bg-card pl-9"
            />
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger
              render={
                <Button variant="outline" className="h-9 gap-2 bg-card">
                  <ListFilter className="size-4" />
                  Filters{range !== "ALL" ? " (1)" : ""}
                  <ChevronDown className="size-4" />
                </Button>
              }
            />
            <DropdownMenuContent align="start" className="w-48">
              <DropdownMenuGroup>
                <DropdownMenuLabel>Status</DropdownMenuLabel>
                <DropdownMenuRadioGroup
                  value={range}
                  onValueChange={(value) => {
                    setRange(value)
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
              </DropdownMenuGroup>
              <DropdownMenuGroup>
                <DropdownMenuLabel>Sort by</DropdownMenuLabel>
                <DropdownMenuRadioGroup
                  value={sort}
                  onValueChange={(value) => {
                    setSort(value as Sort)
                    setPage(1)
                  }}
                >
                  <DropdownMenuRadioItem value="NUMBER">
                    Area number
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="NAME">
                    Name (A–Z)
                  </DropdownMenuRadioItem>
                </DropdownMenuRadioGroup>
              </DropdownMenuGroup>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
        <Button
          nativeButton={false}
          render={<Link href="/dashboard/organization-types/new" />}

          className="h-9 gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
        >
          <Plus className="size-4" />
          Add Organization Type
        </Button>
      </div>
      {organizationTypes === null ? (
        <div
          role="status"
          aria-label="Loading organization types"
          className="space-y-3 rounded-lg border border-border bg-card p-4"
        >
          {Array.from({ length: 7 }, (_, index) => (
            <Skeleton key={index} className="h-7 w-full" />
          ))}
        </div>
      ) : (
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <div className="overflow-x-auto">
            <Table className="w-full min-w-[800px] border-collapse text-left text-sm">
              <TableHeader className="border-b border-border bg-background text-xs font-medium text-muted-foreground">
                <TableRow>
                  <TableHead className="w-20 px-3 py-3">No</TableHead>
                  <TableHead className="w-[35%] px-3 py-3">
                    Organization Type Name
                  </TableHead>
                  <TableHead className="px-3 py-3">
                    Organization Type Description
                  </TableHead>
                  <TableHead className="w-36 px-3 py-3">Status</TableHead>
                  <TableHead className="w-20 px-3 py-3">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody className="divide-y divide-border">
                {visible.map((organizationType) => (
                  <TableRow
                    key={organizationType.id}
                    className="hover:bg-muted"
                  >
                    <TableCell className="px-3 py-3">
                      {organizationType.number}
                    </TableCell>
                    <TableCell className="px-3 py-3">
                      <Link
                        href={`/dashboard/organization-types/${organizationType.id}/edit`}
                        className="hover:underline"
                      >
                        {organizationType.name}
                      </Link>
                    </TableCell>
                    <TableCell className="px-3 py-3 text-sm">
                      {organizationType.description}
                    </TableCell>
                    <TableCell className="px-3 py-3">
                      <div className="flex items-center gap-2">
                        <Switch
                          checked={organizationType.active}
                          aria-label={`${organizationType.active ? "Deactivate" : "Activate"} ${organizationType.name}`}
                          onCheckedChange={(active) => {
                            try {
                              updateDemoOrganizationTypeStatus(
                                organizationType.id,
                                active
                              )
                            } catch {
                              toast.error("Unable to save the status change.")
                            }
                          }}
                        />
                        <span
                          className={`rounded-full border px-2 py-0.5 text-xs ${organizationType.active ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-300" : "border-border bg-muted text-muted-foreground"}`}
                        >
                          {organizationType.active ? "Active" : "Inactive"}
                        </span>
                      </div>
                    </TableCell>
                    <TableCell className="px-3 py-2">
                      <DropdownMenu>
                        <DropdownMenuTrigger
                          render={
                            <Button
                              variant="ghost"
                              size="icon-sm"
                              aria-label={`Actions for ${organizationType.name}`}
                            >
                              <MoreVertical className="size-4" />
                            </Button>
                          }
                        />
                        <DropdownMenuContent align="end" className="w-36">
                          <DropdownMenuItem
                            render={
                              <Link
                                href={`/dashboard/organization-types/${organizationType.id}/edit`}
                              />
                            }
                          >
                            <Pencil className="size-4" />
                            Edit
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            variant="destructive"
                            onClick={() =>
                              setDeleteTarget({
                                id: organizationType.id,
                                name: organizationType.name,
                              })
                            }
                          >
                            <Trash2 className="size-4" />
                            Delete
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </TableCell>
                  </TableRow>
                ))}
                {filtered.length === 0 ? (
                  <TableRow>
                    <TableCell
                      colSpan={5}
                      className="px-4 py-12 text-center text-muted-foreground"
                    >
                      No organization types match your search or filters.
                    </TableCell>
                  </TableRow>
                ) : null}
              </TableBody>
            </Table>
          </div>
          {filtered.length > pageSize ? (
            <DataTablePagination
              page={currentPage}
              pageSize={pageSize}
              totalItems={filtered.length}
              onPageChange={setPage}
            />
          ) : null}
        </div>
      )}
      <p className="mt-3 text-xs text-muted-foreground">
        Demo records · Changes are saved in this browser.
      </p>
      <ConfirmDeleteDialog
        target={deleteTarget}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => {
          if (deleteTarget) remove(deleteTarget.id)
        }}
      />
    </main>
  )
}
