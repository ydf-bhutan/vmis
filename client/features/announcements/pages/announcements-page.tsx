"use client"

import { useState } from "react"
import Link from "next/link"
import {
  Megaphone,
  EllipsisVertical,
  Plus,
  Search,
  Paperclip,
  ChevronRight,
} from "lucide-react"
import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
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
  const hasFilters = Boolean(
    search.trim() ||
    filters.status !== "ALL" ||
    filters.audience !== "ANY" ||
    filters.page > 1
  )
  const showEmptyCreate =
    query.isSuccess && !query.data.data.length && !hasFilters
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
          !showEmptyCreate &&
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
            placeholder={
              manager ? "Search announcements…" : "Search your announcements…"
            }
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
          title={
            hasFilters ? "No matching announcements" : "No announcements yet"
          }
          description={
            hasFilters
              ? "Try a different search or clear your filters."
              : "Announcements selected for you will appear here."
          }
          filtered={hasFilters}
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
          {manager ? (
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
                          className="hover:text-primary-text"
                        >
                          {record.title || "Untitled draft"}
                        </Link>
                        {record.edited_at && (
                          <Badge variant="outline" className="ml-2">
                            Edited
                          </Badge>
                        )}
                      </TableCell>
                      <TableCell
                        className="max-w-xs truncate"
                        title={record.audience_label ?? undefined}
                      >
                        {record.audience_label ?? "—"}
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
          ) : (
            <div className="divide-y">
              {query.data.data.map((record) => (
                <article key={record.id}>
                  <Link
                    href={`/dashboard/announcements/${record.id}`}
                    className="group flex min-w-0 items-center gap-4 p-5 transition-colors hover:bg-muted/30 focus-visible:bg-muted/30 sm:px-6"
                  >
                    <div className="min-w-0 flex-1 space-y-2">
                      <h2 className="text-base font-semibold tracking-tight [overflow-wrap:anywhere] group-hover:text-primary-text">
                        {record.title}
                      </h2>
                      <p className="line-clamp-2 text-sm leading-6 text-muted-foreground">
                        {record.excerpt ||
                          "Open this announcement to read the details."}
                      </p>
                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                        <time dateTime={record.publish_at ?? undefined}>
                          Published {formatAnnouncementDate(record.publish_at)}
                        </time>
                        {record.edited_at && (
                          <Badge variant="outline">Edited</Badge>
                        )}
                        {record.attachment_count > 0 && (
                          <span className="inline-flex items-center gap-1.5">
                            <Paperclip
                              className="size-3.5"
                              aria-hidden="true"
                            />
                            {record.attachment_count}{" "}
                            {record.attachment_count === 1
                              ? "attachment"
                              : "attachments"}
                          </span>
                        )}
                      </div>
                    </div>
                    <ChevronRight
                      className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5"
                      aria-hidden="true"
                    />
                  </Link>
                </article>
              ))}
            </div>
          )}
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
