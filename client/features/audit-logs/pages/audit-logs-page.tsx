"use client"

import { useMemo, useState } from "react"
import Link from "next/link"
import { toast } from "sonner"
import {
  ChevronDown,
  Download,
  Eye,
  FileClock,
  ListFilter,
  MoreVertical,
  RefreshCw,
  Search,
} from "lucide-react"

import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table"
import { Button } from "@/components/ui/button"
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
import { Input } from "@/components/ui/input"
import { AuditStatusBadge } from "@/features/audit-logs/components/audit-status-badge"
import { demoAuditLogs } from "@/features/audit-logs/data/demo-audit-logs"
import { downloadAuditLogs } from "@/features/audit-logs/lib/export-audit-logs"
import type { AuditLogStatus } from "@/features/audit-logs/types/audit-log"

type Filter = "ALL" | AuditLogStatus
const statusName: Record<Filter, string> = {
  ALL: "Filter",
  SUCCESS: "Successful",
  FAILED: "Failed",
}

export function AuditLogsPage() {
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState<Filter>("ALL")
  const [page, setPage] = useState(1)
  const filtered = useMemo(
    () =>
      demoAuditLogs.filter((log) => {
        const text =
          `${log.actor.name} ${log.actor.email} ${log.timestamp} ${log.action} ${log.module} ${log.target.id} ${log.target.name} ${log.description}`.toLowerCase()
        return (
          text.includes(search.trim().toLowerCase()) &&
          (filter === "ALL" || log.status === filter)
        )
      }),
    [filter, search]
  )
  const pageSize = 5
  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize))
  const currentPage = Math.min(page, pageCount)
  const visibleLogs = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  )

  function resetView() {
    setSearch("")
    setFilter("ALL")
    setPage(1)
    toast.success("Demo audit logs reloaded. Filters cleared.")
  }

  return (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <h1 className="mb-7 flex items-center gap-2 text-xl font-medium tracking-tight">
        <FileClock className="size-5" />
        Audit Logs
      </h1>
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
              placeholder="Search by keyword..."
              aria-label="Search audit logs"
              className="h-9 bg-card pl-9"
            />
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger
              render={
                <Button variant="outline" className="h-9 gap-2 bg-card">
                  <ListFilter className="size-4" />
                  {statusName[filter]}
                  <ChevronDown className="size-4" />
                </Button>
              }
            />
            <DropdownMenuContent align="start" className="w-44">
              <DropdownMenuGroup>
                <DropdownMenuLabel>Status</DropdownMenuLabel>
                <DropdownMenuRadioGroup
                  value={filter}
                  onValueChange={(value) => {
                    setFilter(value as Filter)
                    setPage(1)
                  }}
                >
                  <DropdownMenuRadioItem value="ALL">
                    All statuses
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="SUCCESS">
                    Successful
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="FAILED">
                    Failed
                  </DropdownMenuRadioItem>
                </DropdownMenuRadioGroup>
              </DropdownMenuGroup>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="icon-sm"
            onClick={resetView}
            aria-label="Reload demo audit logs and clear filters"
            className="bg-card"
          >
            <RefreshCw className="size-4" />
          </Button>
          <Button
            variant="outline"
            disabled={filtered.length === 0}
            onClick={() => {
              downloadAuditLogs(filtered)
              toast.success(`Exported ${filtered.length} demo audit records.`)
            }}
            className="h-9 gap-2 bg-card"
          >
            <Download className="size-4" />
            Export Logs (CSV)
          </Button>
        </div>
      </div>
      <div className="overflow-hidden rounded-lg border border-border bg-card">
        <div className="overflow-x-auto">
          <Table className="w-full min-w-[1000px] border-collapse text-left text-sm">
            <TableHeader className="border-b border-border bg-background text-xs font-medium text-muted-foreground">
              <TableRow>
                {[
                  "User",
                  "Timestamp",
                  "Action",
                  "Module",
                  "Affected record",
                  "Status",
                ].map((label) => (
                  <TableHead key={label} className="px-3 py-3">
                    {label}
                  </TableHead>
                ))}
                <TableHead className="w-12 px-2 py-3">
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody className="divide-y divide-border">
              {visibleLogs.map((log) => (
                <TableRow key={log.id} className="hover:bg-muted">
                  <TableCell className="px-3 py-3">
                    <Link
                      href={`/dashboard/audit-logs/${log.id}`}
                      className="flex items-center gap-2 hover:underline"
                    >
                      <Avatar className="size-7 shrink-0">
                        <AvatarFallback className="bg-accent text-[10px] text-accent-foreground dark:bg-orange-950 dark:text-orange-100">
                          {log.actor.name
                            .split(/\s+/)
                            .slice(0, 2)
                            .map((part) => part[0])
                            .join("")
                            .toUpperCase()}
                        </AvatarFallback>
                      </Avatar>
                      <span className="font-medium whitespace-nowrap">
                        {log.actor.name}
                      </span>
                    </Link>
                  </TableCell>
                  <TableCell className="px-3 py-3 whitespace-nowrap">
                    {log.timestamp}
                  </TableCell>
                  <TableCell className="px-3 py-3">
                    <span className="rounded-full border border-border bg-background px-2 py-0.5 text-xs whitespace-nowrap">
                      {log.action}
                    </span>
                  </TableCell>
                  <TableCell className="px-3 py-3 whitespace-nowrap">
                    {log.module}
                  </TableCell>
                  <TableCell className="px-3 py-3 whitespace-nowrap">
                    {log.target.id}
                  </TableCell>
                  <TableCell className="px-3 py-3">
                    <AuditStatusBadge status={log.status} />
                  </TableCell>
                  <TableCell className="px-2 py-3">
                    <DropdownMenu>
                      <DropdownMenuTrigger
                        render={
                          <Button
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Actions for ${log.actor.name}: ${log.action}`}
                          >
                            <MoreVertical className="size-4" />
                          </Button>
                        }
                      />
                      <DropdownMenuContent align="end" className="w-44">
                        <DropdownMenuItem
                          render={
                            <Link href={`/dashboard/audit-logs/${log.id}`} />
                          }
                        >
                          <Eye className="size-4" />
                          View details
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </TableCell>
                </TableRow>
              ))}
              {filtered.length === 0 ? (
                <TableRow>
                  <TableCell
                    colSpan={7}
                    className="px-4 py-12 text-center text-sm text-muted-foreground"
                  >
                    No audit logs match your search or status filter.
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
      <p className="mt-3 text-xs text-muted-foreground">
        Demo records · Audit logs are read-only.
      </p>
    </main>
  )
}
