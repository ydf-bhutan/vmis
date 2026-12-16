"use client"
import { useState, type ReactNode } from "react"
import { ChevronDown, ChevronRight } from "lucide-react"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useAdminChildren } from "@/features/locations/hooks/use-admin-locations"
import {
  LifecycleControl,
  QueryState,
  RowActions,
} from "@/features/locations/components/management-controls"
import type { LocationSummary, LocationType } from "@/features/locations/types"

import {
  BulkSelectAll,
  BulkSelectRow,
} from "@/features/catalog-management/components/catalog-bulk-actions"

type TreeProps = {
  countryId: string
  types: LocationType[]
  includeInactive: boolean
  onEdit: (row: LocationSummary) => void
  onMove: (row: LocationSummary) => void
  onPath: (row: LocationSummary) => void
  onDelete: (row: LocationSummary) => void
}
function TreeNode({
  row,
  depth,
  ...props
}: TreeProps & { row: LocationSummary; depth: number }) {
  const [expanded, setExpanded] = useState(false),
    [page, setPage] = useState(1)
  const access = usePermissions()
  const type = props.types.find((type) => type.id === row.location_type_id)
  const mayHaveChildren = props.types.some(
    (child) => child.level_order > (type?.level_order ?? 0)
  )
  const children = useAdminChildren(
    props.countryId,
    row.id,
    { page, page_size: 20, include_inactive: props.includeInactive },
    expanded && mayHaveChildren && depth < 63
  )
  return (
    <li className="min-w-0">
      <div className="flex min-w-0 flex-wrap items-center gap-2 border-b border-border/60 px-3 py-3">
        {depth === 0 && <BulkSelectRow id={row.id} name={row.name} />}
        {mayHaveChildren && depth < 63 ? (
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`${expanded ? "Collapse" : "Expand"} ${row.name}`}
            aria-expanded={expanded}
            onClick={() => setExpanded(!expanded)}
          >
            {expanded ? <ChevronDown /> : <ChevronRight />}
          </Button>
        ) : (
          <span aria-hidden="true" className="size-8 shrink-0" />
        )}
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium break-words">{row.name}</p>
          <p className="text-xs text-muted-foreground">
            {type?.name ?? "Location"}
          </p>
        </div>
        <LifecycleControl
          resource="areas"
          row={row}
          countryId={props.countryId}
        />
        <RowActions
          name={row.name}
          remove={
            access.can("locations.areas.delete")
              ? () => props.onDelete(row)
              : undefined
          }
          edit={
            access.can("locations.areas.update")
              ? () => props.onEdit(row)
              : undefined
          }
          move={
            access.can("locations.areas.move")
              ? () => props.onMove(row)
              : undefined
          }
          extra={
            row.is_active
              ? { label: "View path", action: () => props.onPath(row) }
              : undefined
          }
        />
      </div>
      {expanded && mayHaveChildren && (
        <div
          className={`min-w-0 border-l border-border/60 py-2 pr-3 ${depth < 8 ? "pl-2 sm:pl-4" : ""}`}
        >
          {children.isSuccess && !children.data.data.length && page === 1 ? (
            <p className="px-3 py-3 text-sm text-muted-foreground">
              No locations added yet.
            </p>
          ) : (
            <QueryState
              loading={children.isPending}
              error={children.error}
              retry={() => void children.refetch()}
              empty={!children.data?.data.length}
              emptyMessage="No child locations have been added."
              emptyAction={
                page > 1 ? (
                  <Button variant="outline" onClick={() => setPage(1)}>
                    Return to first page
                  </Button>
                ) : undefined
              }
            >
              <ul aria-label={`Children of ${row.name}`}>
                {children.data?.data.map((child) => (
                  <TreeNode
                    key={child.id}
                    {...props}
                    row={child}
                    depth={depth + 1}
                  />
                ))}
              </ul>
              {(children.data?.meta.total_pages ?? 0) > 1 && (
                <DataTablePagination
                  page={page}
                  pageSize={20}
                  totalItems={children.data?.meta.total_items ?? 0}
                  onPageChange={setPage}
                />
              )}
            </QueryState>
          )}
        </div>
      )}
    </li>
  )
}
export function LocationTree({
  rows,
  footer,
  ...props
}: TreeProps & { rows: LocationSummary[]; footer?: ReactNode }) {
  const access = usePermissions()
  return (
    <div className="min-w-0 overflow-hidden rounded-lg border border-border bg-card">
      {(access.can("locations.areas.delete") ||
        access.can("locations.areas.deactivate") ||
        access.can("locations.areas.activate")) && (
        <div className="border-b p-3 text-sm empty:hidden">
          <BulkSelectAll>Select root locations on this page</BulkSelectAll>
        </div>
      )}
      <ul
        aria-label="Location hierarchy"
        className="min-w-0 [&>li:last-child>div:first-child]:border-b-0"
      >
        {rows.map((row) => (
          <TreeNode key={row.id} row={row} depth={0} {...props} />
        ))}
      </ul>
      {footer}
    </div>
  )
}
