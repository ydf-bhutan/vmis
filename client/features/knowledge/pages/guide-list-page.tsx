"use client"

import { useState } from "react"
import Link from "next/link"
import { Compass } from "lucide-react"
import { DataTableSkeletonRows } from "@/components/data-table-skeleton"
import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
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
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { KnowledgeHeader } from "../components/knowledge-header"
import { useGuides } from "../hooks/use-guides"
import { guideGroups, guideStates, labelOptions } from "../lib/guide-wording"
import { formatDay } from "../lib/wording"
import type { GuideFilters } from "../types/guide"

const start: Omit<GuideFilters, "search"> = {
  page: 1,
  group: "ALL",
  state: "ALL",
}

export function GuideListPage() {
  const [search, setSearch] = useState("")
  const debounced = useDebouncedSearch(search.trim())
  const [filters, setFilters] = useState(start)
  const query = useGuides({ ...filters, search: debounced })
  const change = (next: Partial<typeof start>) =>
    setFilters((current) => ({ ...current, page: 1, ...next }))

  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <KnowledgeHeader current="guides" />
      <ListToolbar
        className="mt-4 mb-4"
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching && !query.isPending}
        activeCount={
          Number(filters.group !== "ALL") + Number(filters.state !== "ALL")
        }
        primaryControl={
          <SearchField
            label="Search guides"
            value={search}
            onChange={(value) => {
              setSearch(value)
              change({})
            }}
          />
        }
      >
        <ToolbarFilter
          label="Subject"
          value={filters.group}
          onChange={(value) =>
            change({ group: value as GuideFilters["group"] })
          }
          options={[
            { value: "ALL", label: "All subjects" },
            ...labelOptions(guideGroups),
          ]}
        />
        <ToolbarFilter
          label="Status"
          value={filters.state}
          onChange={(value) =>
            change({ state: value as GuideFilters["state"] })
          }
          options={[
            { value: "ALL", label: "All statuses" },
            ...labelOptions(guideStates),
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
      ) : query.isSuccess && query.data.data.length === 0 ? (
        <ListEmptyState
          icon={Compass}
          title="No guides found"
          description="Every part of VMIS that Vimo can explain has a guide here."
          filtered
          onReset={() => {
            setSearch("")
            setFilters(start)
          }}
        />
      ) : (
        <TableFrame>
          <Table responsive className="min-w-[760px]">
            <TableHeader>
              <TableRow>
                <TableHead>Guide</TableHead>
                <TableHead>Subject</TableHead>
                <TableHead>Used to answer</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Updated</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {query.isPending ? (
                <DataTableSkeletonRows columns={5} />
              ) : (
                query.data.data.map((guide) => (
                  <TableRow key={guide.id}>
                    <TableCell mobile="title" className="max-w-sm">
                      <Link
                        href={`/dashboard/knowledge-base/guides/${encodeURIComponent(guide.id)}`}
                        className="font-medium [overflow-wrap:anywhere] whitespace-normal hover:text-primary-text"
                      >
                        {guide.title}
                      </Link>
                    </TableCell>
                    <TableCell mobileLabel="Subject">
                      {guideGroups[guide.group]}
                    </TableCell>
                    <TableCell
                      mobileLabel="Used to answer"
                      className="whitespace-normal"
                    >
                      {guide.limited
                        ? "People who can open the page"
                        : "Everyone who can use Vimo"}
                    </TableCell>
                    <TableCell mobile="status">
                      <StatusBadge>{guideStates[guide.state]}</StatusBadge>
                    </TableCell>
                    <TableCell mobileLabel="Updated">
                      {guide.updated_at ? formatDay(guide.updated_at) : "—"}
                    </TableCell>
                  </TableRow>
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
