"use client"

import { useState } from "react"
import { UsersRound } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  FilterBar,
  ManagementPage,
  ManagementPagination,
  QueryState,
  RecordsTable,
  SearchField,
  TableCell,
  TableRow,
} from "@/features/management/components/workflow-ui"
import { formatDate } from "@/features/management/lib/workflow"
import { useScopedClusterCoordinators } from "../hooks/use-coordinators"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"

const pageSize = 20

export function ScopedClusterCoordinatorsPage() {
  const canHours = usePermissions().can("hours.read")
  const [search, setSearch] = useState("")
  const [page, setPage] = useState(1)
  const term = useDebouncedValue(search.trim())
  const query = useScopedClusterCoordinators({
    search: term,
    page,
    page_size: pageSize,
  })
  const rows = query.data?.data ?? []
  const hasFilters = Boolean(search.trim())

  function changeSearch(value: string) {
    setSearch(value)
    setPage(1)
  }

  return (
    <ManagementPage
      title="Cluster Coordinators"
      description="Current Cluster Coordinator appointments in your assigned Dzongkhags."
    >
      <FilterBar
        activeCount={hasFilters ? 1 : 0}
        onClear={() => changeSearch("")}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
        primaryControl={
          <SearchField
            label="Search by coordinator or Organization / Institution"
            value={search}
            onChange={changeSearch}
          />
        }
      />
      <QueryState
        loading={query.isPending || search.trim() !== term}
        error={query.error}
        retry={() => void query.refetch()}
        empty={!rows.length}
        emptyIcon={UsersRound}
        emptyTitle={
          hasFilters
            ? "No matching coordinators"
            : "No Cluster Coordinators yet"
        }
        emptyMessage={
          hasFilters
            ? "Try a different name."
            : "Current appointments in your assigned Dzongkhags will appear here."
        }
        emptyAction={
          hasFilters && (
            <Button variant="outline" onClick={() => changeSearch("")}>
              Clear filters
            </Button>
          )
        }
      >
        <RecordsTable
          headers={[
            "Coordinator",
            "Organization / Institution",
            ...(canHours
              ? ["Verified volunteer hours", "Verified coordinator hours"]
              : []),
            "Appointed",
          ]}
          footer={
            <ManagementPagination
              page={page}
              pageSize={pageSize}
              totalItems={query.data?.meta.total_items ?? 0}
              onPageChange={setPage}
            />
          }
        >
          {rows.map((row) => (
            <TableRow key={row.id}>
              <TableCell className="font-medium">{row.full_name}</TableCell>
              <TableCell>{row.organization_name}</TableCell>
              {canHours && (
                <>
                  <TableCell>
                    {row.verified_volunteer_hours == null
                      ? "Unavailable"
                      : `${Number(row.verified_volunteer_hours).toLocaleString()} h`}
                  </TableCell>
                  <TableCell>
                    {row.verified_coordinator_hours == null
                      ? "Unavailable"
                      : `${Number(row.verified_coordinator_hours).toLocaleString()} h`}
                  </TableCell>
                </>
              )}
              <TableCell>{formatDate(row.started_at)}</TableCell>
            </TableRow>
          ))}
        </RecordsTable>
      </QueryState>
    </ManagementPage>
  )
}
