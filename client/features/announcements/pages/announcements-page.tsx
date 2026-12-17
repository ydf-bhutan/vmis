"use client"
import {
  BulkSelectionCell,
  BulkSelectionHead,
  CatalogBulkActions,
  CatalogBulkProvider,
  type BulkAction,
} from "@/features/catalog-management/components/catalog-bulk-actions"
import { useQueryClient } from "@tanstack/react-query"
import { announcementAction } from "../api/announcements-api"

import { useState } from "react"
import Link from "next/link"
import {
  CheckCheck,
  Megaphone,
  EllipsisVertical,
  Plus,
  Paperclip,
  ChevronRight,
} from "lucide-react"
import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { StatusBadge } from "@/components/ui/status-badge"
import { toast } from "sonner"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { SearchField } from "@/components/search-field"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableFrame,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Choice } from "@/features/locations/components/management-controls"
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { SortableTableHead } from "@/components/ui/table-sort"
import { nextSortDirection } from "@/lib/table-sort"
import { AnnouncementStatusBadge } from "../components/status-badge"
import {
  announcementKeys,
  useAnnouncementFeed,
  useAnnouncements,
  useMarkAllAnnouncementsRead,
} from "../hooks/use-announcements"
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
    unread_only: false,
  })
  const query = useAnnouncements({ ...filters, search: debounced })
  const feed = useAnnouncementFeed(!access.isLoading && !manager)
  const unreadCount = feed.data?.unread_count ?? 0
  const markAll = useMarkAllAnnouncementsRead()
  const lastPage = Math.max(1, query.data?.meta.total_pages ?? 1)
  if (query.isSuccess && !query.isPlaceholderData && filters.page > lastPage)
    setFilters((current) => ({ ...current, page: lastPage }))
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
    filters.unread_only ||
    filters.page > 1
  )
  const showEmptyCreate =
    query.isSuccess && !query.data.data.length && !hasFilters
  const client = useQueryClient()
  const bulkRecords = query.data?.data ?? []
  const published = new Set(
    bulkRecords.filter((row) => row.status === "PUBLISHED").map((row) => row.id)
  )
  const scheduled = new Set(
    bulkRecords.filter((row) => row.status === "SCHEDULED").map((row) => row.id)
  )
  const operations: BulkAction[] = []
  if (manager && access.can("announcements.archive"))
    operations.push({
      id: "archive",
      label: "Archive",
      completed: "archived",
      description:
        "Archived announcements are removed from the published feed.",
      eligible: (id) => published.has(id),
      run: (id) => announcementAction(id, "archive"),
    })
  if (manager && access.can("announcements.publish"))
    operations.push({
      id: "cancel-schedule",
      label: "Unschedule",
      completed: "returned to draft",
      description:
        "These scheduled announcements will return to draft and will stay unpublished.",
      eligible: (id) => scheduled.has(id),
      run: (id) => announcementAction(id, "cancel-schedule"),
    })
  const content = (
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
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        secondaryActions={
          operations.length > 0 ? (
            <CatalogBulkActions />
          ) : (
            !manager &&
            unreadCount > 0 && (
              <Button
                variant="outline"
                disabled={markAll.isPending}
                onClick={() =>
                  markAll.mutate(undefined, {
                    onSuccess: () => toast.success("All caught up."),
                    onError: (error) => toast.error(error.message),
                  })
                }
              >
                <CheckCheck aria-hidden="true" />
                Mark all as read
              </Button>
            )
          )
        }
        className="mt-7 mb-4"
        actions={
          !showEmptyCreate &&
          access.can("announcements.create") && (
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/announcements/new" />}
            >
              <Plus className="size-4" />
              Create announcement
            </Button>
          )
        }
        primaryControl={
          <SearchField
            label="Search announcements"
            value={search}
            onChange={(value) => {
              setSearch(value)
              setFilter("page", 1)
            }}
          />
        }
      >
        {manager && (
          <>
            <Choice
              toolbar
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
              toolbar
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
        {!manager && (
          <Choice
            toolbar
            label="Show"
            value={filters.unread_only ? "UNREAD" : "ALL"}
            onChange={(value) => setFilter("unread_only", value === "UNREAD")}
            options={[
              { value: "ALL", label: "All announcements" },
              { value: "UNREAD", label: "Unread only" },
            ]}
          />
        )}
        {!manager && (
          <Choice
            toolbar
            label="Sort by date"
            value={filters.sort_order}
            onChange={(value) =>
              setFilter("sort_order", value as "asc" | "desc")
            }
            options={[
              { value: "desc", label: "Newest first" },
              { value: "asc", label: "Oldest first" },
            ]}
          />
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
            filters.unread_only && !search.trim()
              ? "You're all caught up"
              : hasFilters
                ? "No matching announcements"
                : "No announcements yet"
          }
          description={
            filters.unread_only && !search.trim()
              ? "You have read every recent announcement."
              : hasFilters
                ? "Try a different search or clear your filters."
                : "Announcements selected for you will appear here."
          }
          filtered={hasFilters}
          onReset={() => {
            setSearch("")
            setFilters({
              ...filters,
              page: 1,
              status: "ALL",
              audience: "ANY",
              unread_only: false,
            })
          }}
          createAction={
            access.can("announcements.create") && (
              <Button
                nativeButton={false}
                render={<Link href="/dashboard/announcements/new" />}
              >
                <Plus />
                Create announcement
              </Button>
            )
          }
        />
      ) : (
        <TableFrame>
          {manager ? (
            <Table responsive className="min-w-[760px]">
              <TableHeader>
                <TableRow>
                  <BulkSelectionHead />
                  <TableHead>Announcement</TableHead>
                  <TableHead>Audience</TableHead>
                  <TableHead>Status</TableHead>
                  <SortableTableHead
                    label="Date"
                    direction={filters.sort_order}
                    onSort={() =>
                      setFilter(
                        "sort_order",
                        nextSortDirection(filters.sort_order)
                      )
                    }
                  />
                  <TableHead className="w-16">
                    <span className="sr-only">View</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.data.map((record) => (
                  <TableRow key={record.id}>
                    <BulkSelectionCell
                      id={record.id}
                      name={record.title || "Untitled draft"}
                    />
                    <TableCell mobile="title" className="font-medium">
                      <Link
                        href={`/dashboard/announcements/${record.id}`}
                        className="hover:text-primary-text"
                      >
                        {record.title || "Untitled draft"}
                      </Link>
                      {record.is_pinned && (
                        <Badge variant="outline" className="ml-2">
                          Pinned
                        </Badge>
                      )}
                      {record.edited_at && (
                        <Badge variant="outline" className="ml-2">
                          Edited
                        </Badge>
                      )}
                    </TableCell>
                    <TableCell
                      mobileLabel="Audience"
                      className="max-w-xs truncate"
                      title={record.audience_label ?? undefined}
                    >
                      {record.audience_label ?? "—"}
                    </TableCell>
                    <TableCell mobile="status">
                      <AnnouncementStatusBadge status={record.status} />
                    </TableCell>
                    <TableCell mobileLabel="Date">
                      {formatAnnouncementDate(
                        record.publish_at ?? record.created_at,
                        record.status === "SCHEDULED"
                      )}
                    </TableCell>
                    <TableCell mobile="action">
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
          ) : (
            <div className="divide-y">
              {query.data.data.map((record) => (
                <article key={record.id}>
                  <Link
                    href={`/dashboard/announcements/${record.id}`}
                    className="group flex min-w-0 items-center gap-4 p-5 transition-colors hover:bg-muted/30 focus-visible:bg-muted/30 sm:px-6"
                  >
                    <div className="min-w-0 flex-1 space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-base font-semibold tracking-tight [overflow-wrap:anywhere] group-hover:text-primary-text">
                          {record.title}
                        </h2>
                        {record.is_pinned && (
                          <Badge variant="outline">Pinned</Badge>
                        )}
                        {record.is_unread && <StatusBadge>New</StatusBadge>}
                      </div>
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
        </TableFrame>
      )}
    </main>
  )
  return (
    <CatalogBulkProvider
      records={bulkRecords.map(({ id, title }) => ({
        id,
        name: title || "Untitled draft",
      }))}
      scope={JSON.stringify([filters, search])}
      operations={operations}
      disabled={query.isFetching || search.trim() !== debounced}
      onComplete={() =>
        client.invalidateQueries({ queryKey: announcementKeys.all })
      }
    >
      {content}
    </CatalogBulkProvider>
  )
}
