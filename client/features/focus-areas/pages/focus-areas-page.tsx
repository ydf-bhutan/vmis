"use client"

import { useMemo, useState } from "react"
import Link from "next/link"
import {
  ChevronDown,
  Goal,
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
import { useRecords } from "@/features/focus-areas/hooks/use-focus-areas"
import { Can } from "@/features/permissions/components/can"
import { FrameworkError } from "@/features/frameworks/components/framework-error"

type Sort = "NUMBER" | "NAME"

export function FocusAreasPage() {
  const query = useRecords()
  const focusAreas = query.data
  const [search, setSearch] = useState("")
  const [sort, setSort] = useState<Sort>("NUMBER")
  const [range, setRange] = useState("ALL")
  const [page, setPage] = useState(1)
  const filtered = useMemo(
    () =>
      (focusAreas ?? [])
        .filter((focusArea) => {
          return (
            `${focusArea.number} ${focusArea.name} ${focusArea.description}`
              .toLowerCase()
              .includes(search.trim().toLowerCase()) &&
            (range === "ALL" ||
              (range === "FIRST"
                ? focusArea.number <= 4
                : focusArea.number > 4))
          )
        })
        .sort((a, b) =>
          sort === "NAME" ? a.name.localeCompare(b.name) : a.number - b.number
        ),
    [focusAreas, search, sort, range]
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
            <Goal className="size-5" />
            Focus Areas
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Create and manage focus areas for volunteer activities.
          </p>
        </div>
        <div>
          <Can permission="focus_areas.create">
            {" "}
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/focus-areas/new" />}

              className="h-9 gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
            >
              <Plus className="size-4" />
              Add Focus Area
            </Button>
          </Can>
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
              placeholder="Search Focus Areas"
              aria-label="Search focus areas"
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
                <DropdownMenuLabel>Area number</DropdownMenuLabel>
                <DropdownMenuRadioGroup
                  value={range}
                  onValueChange={(value) => {
                    setRange(value)
                    setPage(1)
                  }}
                >
                  <DropdownMenuRadioItem value="ALL">
                    All areas
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="FIRST">
                    Areas 1–4
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="OTHER">
                    Areas 5 and above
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
      {query.isPending ? (
        <div
          role="status"
          aria-label="Loading focus areas"
          className="space-y-3 rounded-lg border border-border bg-card p-4"
        >
          {Array.from({ length: 7 }, (_, index) => (
            <Skeleton key={index} className="h-7 w-full" />
          ))}
        </div>
      ) : query.isError ? (
        <FrameworkError
          error={query.error}
          retry={() => void query.refetch()}
          busy={query.isFetching}
        />
      ) : (
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <div className="overflow-x-auto">
            <Table className="w-full min-w-[800px] border-collapse text-left text-sm">
              <TableHeader className="border-b border-border bg-background text-xs font-medium text-muted-foreground">
                <TableRow>
                  <TableHead className="w-20 px-3 py-2">No</TableHead>
                  <TableHead className="w-[35%] px-3 py-2">
                    Focus Area Name
                  </TableHead>
                  <TableHead className="px-3 py-2">
                    Focus Area Description
                  </TableHead>
                  <TableHead className="w-20 px-3 py-2">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody className="divide-y divide-border">
                {visible.map((focusArea) => (
                  <TableRow key={focusArea.id} className="hover:bg-muted">
                    <TableCell className="px-3 py-2">
                      {focusArea.number}
                    </TableCell>
                    <TableCell className="px-3 py-2">
                      <Can
                        permission="focus_areas.update"
                        fallback={<span>{focusArea.name}</span>}
                      >
                        {" "}
                        <Link
                          href={`/dashboard/focus-areas/${focusArea.id}/edit`}
                          className="hover:underline"
                        >
                          {focusArea.name}
                        </Link>
                      </Can>
                    </TableCell>
                    <TableCell className="px-3 py-2 text-sm">
                      {focusArea.description}
                    </TableCell>
                    <TableCell className="px-3 py-2">
                      <Can permission="focus_areas.update">
                        {" "}
                        <Button
                          variant="ghost"
                          size="icon-sm"
                          nativeButton={false}
                          render={
                            <Link
                              href={`/dashboard/focus-areas/${focusArea.id}/edit`}
                            />
                          }
                          aria-label={`Edit ${focusArea.name}`}
                          title="Edit focus area"
                        >
                          <MoreHorizontal className="size-4" />
                        </Button>
                      </Can>
                    </TableCell>
                  </TableRow>
                ))}
                {filtered.length === 0 ? (
                  <TableRow>
                    <TableCell
                      colSpan={4}
                      className="px-4 py-12 text-center text-muted-foreground"
                    >
                      No focus areas match your search or filters.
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
        Records are saved on the VMIS server.
      </p>
    </main>
  )
}
