"use client"

import { useState } from "react"
import Link from "next/link"
import { Megaphone, EllipsisVertical, Plus, Search } from "lucide-react"
import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Choice } from "@/features/locations/components/management-controls"
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { AnnouncementStatusBadge } from "../components/status-badge"
import { useAnnouncements } from "../hooks/use-announcements"
import { formatAnnouncementDate } from "../lib/format"
import type { AnnouncementFilters } from "../types/announcement"

export function AnnouncementsPage() {
  const access = usePermissions()
  const manager = access.can("announcements.read")
  const [search, setSearch] = useState("")
  const debounced = useDebouncedSearch(search.trim())
  const [filters, setFilters] = useState<Omit<AnnouncementFilters, "search">>({
    page: 1,
    status: "ALL",
    audience: "ANY",
    sort_order: "desc",
  })
  const query = useAnnouncements({ ...filters, search: debounced })
  const setFilter = <K extends keyof typeof filters>(
    key: K,
    value: (typeof filters)[K]
  ) =>
    setFilters((current) => ({
      ...current,
      [key]: value,
      page: key === "page" ? (value as number) : 1,
    }))
  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <PageTitle icon={Megaphone}>Announcements</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {manager
              ? "Create and manage announcements for the VMIS."
              : "Updates and notices selected for you."}
          </p>
        </div>
      </div>
      <ListToolbar
        className="mt-7 mb-4 [&_label]:sr-only"
        actions={
          access.can("announcements.create") && (
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/announcements/new" />}
            >
              <Plus className="size-4" />
              Create Announcement
            </Button>
          )
        }
      >
        <div className="relative w-full sm:max-w-xs">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setFilter("page", 1)
            }}
            placeholder="Search announcements…"
            aria-label="Search announcements"
            className="bg-card pl-9"
          />
        </div>
        {manager && (
          <>
            <Choice
              label="Status"
              value={filters.status}
              onChange={(value) =>
                setFilter("status", value as AnnouncementFilters["status"])
              }
              options={[
                { value: "ALL", label: "All statuses" },
                { value: "DRAFT", label: "Draft" },
                { value: "SCHEDULED", label: "Scheduled" },
                { value: "PUBLISHED", label: "Published" },
                { value: "ARCHIVED", label: "Archived" },
              ]}
            />
            <Choice
              label="Audience"
              value={filters.audience}
              onChange={(value) =>
                setFilter("audience", value as AnnouncementFilters["audience"])
              }
              options={[
                { value: "ANY", label: "All audiences" },
                { value: "ALL", label: "All users" },
                { value: "TARGETED", label: "Targeted" },
              ]}
            />
          </>
        )}
        <Choice
          label="Sort by date"
          value={filters.sort_order}
          onChange={(value) => setFilter("sort_order", value as "asc" | "desc")}
          options={[
            { value: "desc", label: "Newest first" },
            { value: "asc", label: "Oldest first" },
          ]}
        />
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
        <div
          role="status"
          aria-label="Loading announcements"
          className="space-y-4 rounded-lg border bg-card p-5"
        >
          {Array.from({ length: 5 }, (_, index) => (
            <Skeleton key={index} className="h-7 w-full" />
          ))}
        </div>
      ) : query.data.data.length === 0 ? (
        <ListEmptyState
          icon={Megaphone}
          title="No announcements yet"
          description="Announcements will appear here once they are available."
          filtered={Boolean(
            search.trim() ||
            filters.status !== "ALL" ||
            filters.audience !== "ANY" ||
            filters.page > 1
          )}
          onReset={() => {
            setSearch("")
            setFilters({ ...filters, page: 1, status: "ALL", audience: "ANY" })
          }}
          createAction={
            access.can("announcements.create") && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/announcements/new" />}
              >
                <Plus />
                Create Announcement
              </Button>
            )
          }
        />
      ) : (
        <div className="overflow-hidden rounded-lg border bg-card">
          <div className="overflow-x-auto">
            <Table className="min-w-[760px]">
              <TableHeader>
                <TableRow>
                  <TableHead>Announcement</TableHead>
                  <TableHead>Target Audience</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Publish Date</TableHead>
                  <TableHead className="w-16">
                    <span className="sr-only">View</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.data.map((record) => (
                  <TableRow key={record.id}>
                    <TableCell className="font-medium">
                      <Link
                        href={`/dashboard/announcements/${record.id}`}
                        className="hover:underline"
                      >
                        {record.title || "Untitled draft"}
                      </Link>
                    </TableCell>
                    <TableCell
                      className="max-w-xs truncate"
                      title={record.audience_label}
                    >
                      {record.audience_label}
                    </TableCell>
                    <TableCell>
                      <AnnouncementStatusBadge status={record.status} />
                    </TableCell>
                    <TableCell>
                      {formatAnnouncementDate(
                        record.publish_at,
                        record.status === "SCHEDULED"
                      )}
                    </TableCell>
                    <TableCell>
                      <Button
                        nativeButton={false}
                        render={
                          <Link
                            href={`/dashboard/announcements/${record.id}`}
                          />
                        }
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`View ${record.title || "untitled draft"}`}
                        title="View announcement"
                      >
                        <EllipsisVertical className="size-4" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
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
