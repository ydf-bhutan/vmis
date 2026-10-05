"use client"

import { useMemo, useState } from "react"
import Link from "next/link"
import { toast } from "sonner"
import {
  ChevronDown,
  Heart,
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
import { useDemoGnhPillars } from "@/features/gnh-pillars/hooks/use-demo-gnh-pillars"
import { deleteDemoGnhPillar } from "@/features/gnh-pillars/lib/demo-gnh-pillar-storage"

type Sort = "NUMBER" | "NAME"

export function GnhPillarsPage() {
  const gnhPillars = useDemoGnhPillars()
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
      (gnhPillars ?? [])
        .filter((gnhPillar) => {
          return (
            `${gnhPillar.number} ${gnhPillar.name} ${gnhPillar.description}`
              .toLowerCase()
              .includes(search.trim().toLowerCase()) &&
            (range === "ALL" ||
              (range === "FIRST"
                ? gnhPillar.number <= 4
                : gnhPillar.number > 4))
          )
        })
        .sort((a, b) =>
          sort === "NAME" ? a.name.localeCompare(b.name) : a.number - b.number
        ),
    [gnhPillars, search, sort, range]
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
      deleteDemoGnhPillar(id)
      setDeleteTarget(null)
      toast.success("GNH pillar deleted from demo records.")
    } catch {
      toast.error("Unable to save changes in this browser. Please try again.")
    }
  }

  return (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <div className="mb-6">
        <h1 className="flex items-center gap-2 text-xl font-medium tracking-tight">
          <Heart className="size-5" />
          GNH
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage the Gross National Happiness pillars used for volunteer
          opportunities.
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
              placeholder="Search GNH..."
              aria-label="Search GNH pillars"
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
                <DropdownMenuLabel>GNH number</DropdownMenuLabel>
                <DropdownMenuRadioGroup
                  value={range}
                  onValueChange={(value) => {
                    setRange(value)
                    setPage(1)
                  }}
                >
                  <DropdownMenuRadioItem value="ALL">
                    All pillars
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="FIRST">
                    Pillars 1–4
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="OTHER">
                    Pillars 5 and above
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
                    GNH number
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
          render={<Link href="/dashboard/gnh-pillars/new" />}

          className="h-9 gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
        >
          <Plus className="size-4" />
          Add GNH
        </Button>
      </div>
      {gnhPillars === null ? (
        <div
          role="status"
          aria-label="Loading GNH pillars"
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
                  <TableHead className="w-20 px-3 py-3">GNH No</TableHead>
                  <TableHead className="w-[35%] px-3 py-3">
                    GNH Pillar Name
                  </TableHead>
                  <TableHead className="px-3 py-3">GNH Description</TableHead>
                  <TableHead className="w-20 px-3 py-3">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody className="divide-y divide-border">
                {visible.map((gnhPillar) => (
                  <TableRow key={gnhPillar.id} className="hover:bg-muted">
                    <TableCell className="px-3 py-3">
                      {gnhPillar.number}
                    </TableCell>
                    <TableCell className="px-3 py-3">
                      <Link
                        href={`/dashboard/gnh-pillars/${gnhPillar.id}/edit`}
                        className="hover:underline"
                      >
                        {gnhPillar.name}
                      </Link>
                    </TableCell>
                    <TableCell className="px-3 py-3 text-sm">
                      {gnhPillar.description}
                    </TableCell>
                    <TableCell className="px-3 py-2">
                      <DropdownMenu>
                        <DropdownMenuTrigger
                          render={
                            <Button
                              variant="ghost"
                              size="icon-sm"
                              aria-label={`Actions for ${gnhPillar.name}`}
                            >
                              <MoreVertical className="size-4" />
                            </Button>
                          }
                        />
                        <DropdownMenuContent align="end" className="w-36">
                          <DropdownMenuItem
                            render={
                              <Link
                                href={`/dashboard/gnh-pillars/${gnhPillar.id}/edit`}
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
                                id: gnhPillar.id,
                                name: gnhPillar.name,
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
                      colSpan={4}
                      className="px-4 py-12 text-center text-muted-foreground"
                    >
                      No GNH pillars match your search or filters.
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
