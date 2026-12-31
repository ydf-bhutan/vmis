"use client"

import { useState } from "react"
import Link from "next/link"
import { BookOpenText, MessageCircleQuestion, Plus } from "lucide-react"
import { DataTableSkeletonRows } from "@/components/data-table-skeleton"
import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { SearchField } from "@/components/search-field"
import { ToolbarFilter } from "@/components/toolbar-filter"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  Table,
  TableBody,
  TableCell,
  TableFrame,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { SortableTableHead } from "@/components/ui/table-sort"
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { nextSortDirection } from "@/lib/table-sort"
import { useKnowledgeList, useKnowledgeOptions } from "../hooks/use-knowledge"
import {
  audienceLabel,
  formatDay,
  newerVersionNote,
  reviewDue,
  statusLabels,
} from "../lib/wording"
import type { KnowledgeFilters, KnowledgeSummary } from "../types/knowledge"

const base = "/dashboard/knowledge-base"
const start: Omit<KnowledgeFilters, "search"> = {
  page: 1,
  status: "ALL",
  category: "ALL",
  sort_by: "updated_at",
  sort_order: "desc",
}

export function KnowledgeListPage() {
  const access = usePermissions()
  const [search, setSearch] = useState("")
  const debounced = useDebouncedSearch(search.trim())
  const [filters, setFilters] = useState(start)
  const query = useKnowledgeList({ ...filters, search: debounced })
  const categories = useKnowledgeOptions().data?.categories ?? []
  const change = (next: Partial<typeof start>) =>
    setFilters((current) => ({ ...current, page: 1, ...next }))
  const lastPage = Math.max(1, query.data?.meta.total_pages ?? 1)
  if (query.isSuccess && !query.isPlaceholderData && filters.page > lastPage)
    change({ page: lastPage })

  const filtered = Boolean(
    search.trim() || filters.status !== "ALL" || filters.category !== "ALL"
  )
  const empty = query.isSuccess && query.data.data.length === 0
  const add = access.can("knowledge.manage") && (
    <Button nativeButton={false} render={<Link href={`${base}/new`} />}>
      <Plus aria-hidden="true" /> Add document
    </Button>
  )
  const sortable = (
    label: string,
    sort_by: KnowledgeFilters["sort_by"],
    initial: "asc" | "desc" = "asc"
  ) => (
    <SortableTableHead
      label={label}
      direction={filters.sort_by === sort_by ? filters.sort_order : undefined}
      initialDirection={initial}
      onSort={() =>
        change({
          sort_by,
          sort_order:
            filters.sort_by === sort_by
              ? nextSortDirection(filters.sort_order)
              : initial,
        })
      }
    />
  )

  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <PageTitle icon={BookOpenText}>Knowledge Base</PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        Documents and articles Vimo uses to answer questions.
      </p>
      <ListToolbar
        className="mt-7 mb-4"
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching && !query.isPending}
        activeCount={
          Number(filters.status !== "ALL") + Number(filters.category !== "ALL")
        }
        primaryControl={
          <SearchField
            label="Search by title"
            value={search}
            onChange={(value) => {
              setSearch(value)
              change({})
            }}
          />
        }
        secondaryActions={
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href={`${base}/try`} />}
          >
            <MessageCircleQuestion aria-hidden="true" /> Try a question
          </Button>
        }
        actions={(!empty || filtered) && add}
      >
        <ToolbarFilter
          label="Status"
          value={filters.status}
          onChange={(value) =>
            change({ status: value as KnowledgeFilters["status"] })
          }
          options={[
            { value: "ALL", label: "All statuses" },
            ...Object.entries(statusLabels).map(([value, label]) => ({
              value,
              label,
            })),
          ]}
        />
        <ToolbarFilter
          label="Category"
          value={filters.category}
          onChange={(category) => change({ category })}
          options={[{ value: "ALL", label: "All categories" }, ...categories]}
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
      ) : empty ? (
        <ListEmptyState
          icon={BookOpenText}
          title="Vimo has no documents yet"
          description="Add a handbook, policy or article. After you check and publish it, Vimo can answer questions from it."
          filtered={filtered}
          onReset={() => {
            setSearch("")
            setFilters(start)
          }}
          createAction={add}
        />
      ) : (
        <TableFrame>
          <Table responsive className="min-w-[860px]">
            <TableHeader>
              <TableRow>
                {sortable("Title", "title")}
                <TableHead>Category</TableHead>
                <TableHead>Used to answer</TableHead>
                <TableHead>Status</TableHead>
                {sortable("Review by", "review_date")}
                {sortable("Updated", "updated_at", "desc")}
              </TableRow>
            </TableHeader>
            <TableBody>
              {query.isPending ? (
                <DataTableSkeletonRows columns={6} />
              ) : (
                query.data.data.map((row) => (
                  <Row
                    key={row.id}
                    row={row}
                    category={
                      categories.find((item) => item.value === row.category)
                        ?.label ?? ""
                    }
                  />
                ))
              )}
            </TableBody>
          </Table>
          {query.data && (
            <DataTablePagination
              page={filters.page}
              pageSize={query.data.meta.page_size}
              totalItems={query.data.meta.total_items}
              onPageChange={(page) => change({ page })}
            />
          )}
        </TableFrame>
      )}
    </main>
  )
}

function Row({ row, category }: { row: KnowledgeSummary; category: string }) {
  const note = newerVersionNote(row)
  return (
    <TableRow>
      <TableCell mobile="title" className="max-w-sm">
        <Link
          href={`${base}/${row.id}`}
          className="font-medium [overflow-wrap:anywhere] whitespace-normal hover:text-primary-text"
        >
          {row.title}
        </Link>
        <p className="mt-0.5 text-xs [overflow-wrap:anywhere] whitespace-normal text-muted-foreground">
          {row.kind === "ARTICLE" ? "Article" : row.latest_version.file_name}
        </p>
      </TableCell>
      <TableCell mobileLabel="Category">{category}</TableCell>
      <TableCell
        mobileLabel="Used to answer"
        className="max-w-56 whitespace-normal"
      >
        {audienceLabel(row)}
      </TableCell>
      <TableCell mobile="status">
        <StatusBadge>{statusLabels[row.status]}</StatusBadge>
        {note && (
          <p className="mt-1 text-xs whitespace-normal text-muted-foreground">
            {note}
          </p>
        )}
      </TableCell>
      <TableCell mobileLabel="Review by">
        {row.review_date ? formatDay(row.review_date) : "—"}
        {reviewDue(row) && (
          <p className="mt-0.5 text-xs text-muted-foreground">Review is due</p>
        )}
      </TableCell>
      <TableCell mobileLabel="Updated">{formatDay(row.updated_at)}</TableCell>
    </TableRow>
  )
}
