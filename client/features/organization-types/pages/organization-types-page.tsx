"use client"

import { useMemo, useState } from "react"
import Link from "next/link"
import { toast } from "sonner"
import {
  ChevronDown,
  Building2,
  ListFilter,
  MoreHorizontal,
  Plus,
  Search,
} from "lucide-react"

import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { Skeleton } from "@/components/ui/skeleton"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { useOrganizationTypes } from "@/features/organization-types/hooks/use-organization-types"
import {
  updateOrganizationTypeStatus,
  importBrowserOrganizationTypes,
} from "@/features/organization-types/api/organization-types-api"

type Sort = "NUMBER" | "NAME"

export function OrganizationTypesPage() {
  const organizationTypes = useOrganizationTypes()
  const [search, setSearch] = useState("")
  const [sort, setSort] = useState<Sort>("NUMBER")
  const [range, setRange] = useState("ALL")
  const [page, setPage] = useState(1)
  const [importing, setImporting] = useState(false)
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

  return (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <div className="mb-6 flex flex-wrap justify-between">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-medium tracking-tight">
            <Building2 className="size-5" />
            Cluster Type Management
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Create and manage cluster types used to categorize institutions and
            participating organizations.
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="outline"
            disabled={importing}
            onClick={async () => {
              setImporting(true)
              try {
                toast.success(
                  `Imported ${await importBrowserOrganizationTypes()} browser records.`
                )
              } catch (cause) {
                toast.error(
                  cause instanceof Error ? cause.message : "Import failed."
                )
              } finally {
                setImporting(false)
              }
            }}
          >
            Import browser records
          </Button>
          <Button
            nativeButton={false}
            render={<Link href="/dashboard/organization-types/new" />}

            className="h-9 gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
          >
            <Plus className="size-4" />
            Add Cluster Type
          </Button>
        </div>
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
            <Table className="w-full min-w-[800px] table-fixed border-collapse text-left text-sm">
              <colgroup>
                <col className="w-[6%]" />
                <col className="w-[25%]" />
                <col className="w-[44%]" />
                <col className="w-[18%]" />
                <col className="w-[7%]" />
              </colgroup>
              <TableHeader className="border-b border-border bg-background text-xs font-medium text-muted-foreground">
                <TableRow>
                  <TableHead className="w-20 px-3 py-2">No</TableHead>
                  <TableHead className="w-[25%] px-3 py-2">
                    Cluster Type Name
                  </TableHead>
                  <TableHead className="px-3 py-2">
                    Cluster Type Description
                  </TableHead>
                  <TableHead className="px-3 py-2">Status</TableHead>
                  <TableHead className="px-3 py-2">
                    <span className="sr-only">Actions</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody className="divide-y divide-border">
                {visible.map((organizationType) => (
                  <TableRow
                    key={organizationType.id}
                    className="hover:bg-muted"
                  >
                    <TableCell className="px-3 py-2">
                      {organizationType.number}
                    </TableCell>
                    <TableCell className="px-3 py-2">
                      <Link
                        href={`/dashboard/organization-types/${organizationType.id}/edit`}
                        className="hover:underline"
                      >
                        {organizationType.name}
                      </Link>
                    </TableCell>
                    <TableCell
                      className="truncate px-3 py-2 text-sm"
                      title={organizationType.description}
                    >
                      {organizationType.description}
                    </TableCell>
                    <TableCell className="px-3 py-2">
                      <div className="flex items-center gap-2 whitespace-nowrap">
                        <Switch
                          checked={organizationType.active}
                          aria-label={`${organizationType.active ? "Deactivate" : "Activate"} ${organizationType.name}`}
                          onCheckedChange={async (active) => {
                            try {
                              await updateOrganizationTypeStatus(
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
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        nativeButton={false}
                        render={
                          <Link
                            href={`/dashboard/organization-types/${organizationType.id}/edit`}
                          />
                        }
                        aria-label={`Edit ${organizationType.name}`}
                        title="Edit organization type"
                      >
                        <MoreHorizontal className="size-4" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
                {filtered.length === 0 ? (
                  <TableRow>
                    <TableCell
                      colSpan={5}
                      className="px-4 py-12 text-center text-muted-foreground"
                    >
                      No cluster types match your search or filters.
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
        Catalog shared with registration.
      </p>
    </main>
  )
}
