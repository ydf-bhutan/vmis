"use client"

import { useMemo, useState } from "react"
import Link from "next/link"
import { toast } from "sonner"
import {
  ChevronDown,
  Globe,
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
import { useDemoSdgs } from "@/features/sdgs/hooks/use-demo-sdgs"
import { deleteDemoSdg } from "@/features/sdgs/lib/demo-sdg-storage"

type Sort = "NUMBER" | "NAME"

export function SdgsPage() {
  const sdgs = useDemoSdgs()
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
      (sdgs ?? [])
        .filter((sdg) => {
          return (
            `${sdg.number} ${sdg.name} ${sdg.description}`
              .toLowerCase()
              .includes(search.trim().toLowerCase()) &&
            (range === "ALL" ||
              (range === "FIRST" ? sdg.number <= 6 : sdg.number > 6))
          )
        })
        .sort((a, b) =>
          sort === "NAME" ? a.name.localeCompare(b.name) : a.number - b.number
        ),
    [sdgs, search, sort, range]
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
      deleteDemoSdg(id)
      setDeleteTarget(null)
      toast.success("SDG deleted from demo records.")
    } catch {
      toast.error("Unable to save changes in this browser. Please try again.")
    }
  }

  return (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <div className="mb-6">
        <h1 className="flex items-center gap-2 text-xl font-medium tracking-tight">
          <Globe className="size-5" />
          SDG
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage the Sustainable Development Goals used for volunteer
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
              placeholder="Search SDGs by name or description..."
              aria-label="Search SDGs"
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
                <DropdownMenuLabel>SDG number</DropdownMenuLabel>
                <DropdownMenuRadioGroup
                  value={range}
                  onValueChange={(value) => {
                    setRange(value)
                    setPage(1)
                  }}
                >
                  <DropdownMenuRadioItem value="ALL">
                    All SDGs
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="FIRST">
                    SDGs 1–6
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="OTHER">
                    SDGs 7 and above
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
                    SDG number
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
          render={<Link href="/dashboard/sdgs/new" />}

          className="h-9 gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
        >
          <Plus className="size-4" />
          Add SDG
        </Button>
      </div>
      {sdgs === null ? (
        <div
          role="status"
          aria-label="Loading SDGs"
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
                  <TableHead className="w-20 px-3 py-3">SDG No</TableHead>
                  <TableHead className="w-[25%] px-3 py-3">SDG Name</TableHead>
                  <TableHead className="px-3 py-3">SDG Description</TableHead>
                  <TableHead className="w-20 px-3 py-3">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody className="divide-y divide-border">
                {visible.map((sdg) => (
                  <TableRow key={sdg.id} className="hover:bg-muted">
                    <TableCell className="px-3 py-3">{sdg.number}</TableCell>
                    <TableCell className="px-3 py-3">
                      <Link
                        href={`/dashboard/sdgs/${sdg.id}/edit`}
                        className="hover:underline"
                      >
                        {sdg.name}
                      </Link>
                    </TableCell>
                    <TableCell className="px-3 py-3 text-sm">
                      {sdg.description}
                    </TableCell>
                    <TableCell className="px-3 py-2">
                      <DropdownMenu>
                        <DropdownMenuTrigger
                          render={
                            <Button
                              variant="ghost"
                              size="icon-sm"
                              aria-label={`Actions for ${sdg.name}`}
                            >
                              <MoreVertical className="size-4" />
                            </Button>
                          }
                        />
                        <DropdownMenuContent align="end" className="w-36">
                          <DropdownMenuItem
                            render={
                              <Link href={`/dashboard/sdgs/${sdg.id}/edit`} />
                            }
                          >
                            <Pencil className="size-4" />
                            Edit
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            variant="destructive"
                            onClick={() =>
                              setDeleteTarget({ id: sdg.id, name: sdg.name })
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
                      No SDGs match your search or filters.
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
