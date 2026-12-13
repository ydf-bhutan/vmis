"use client"

import {
  Children,
  createContext,
  Fragment,
  isValidElement,
  useId,
  useState,
  type ReactNode,
  type ComponentProps,
} from "react"
import { ChevronDown, RotateCcw, SlidersHorizontal } from "lucide-react"
import { ListToolbar } from "@/components/list-toolbar"
import { Button } from "@/components/ui/button"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible"
import {
  Table,
  TableFrame,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DataTableSkeletonFooter,
  DataTableSkeletonRows,
} from "@/components/data-table-skeleton"
import { Skeleton } from "@/components/ui/skeleton"
import { TableSortButton } from "@/components/ui/table-sort"
import { ariaSort, type SortDirection } from "@/lib/table-sort"

// Only primary toolbar controls use compact menus; forms and advanced filters
// keep their labeled selects.
export const FilterToolbarContext = createContext(false)

export function FilterBar({
  children,
  advanced,
  activeCount = 0,
  onClear,
  onRefresh,
  refreshing,
  action,
  filterLabel = "Filters",
}: {
  children: ReactNode
  advanced?: ReactNode
  activeCount?: number
  onClear: () => void
  onRefresh: () => void
  refreshing?: boolean
  action?: ReactNode
  filterLabel?: string
}) {
  const [open, setOpen] = useState(false)
  const filterCountId = useId()
  return (
    <Collapsible open={open} onOpenChange={setOpen} className="mb-4">
      <ListToolbar actions={action}>
        <FilterToolbarContext.Provider value={true}>
          {children}
        </FilterToolbarContext.Provider>
        {advanced && (
          <CollapsibleTrigger
            render={
              <Button
                variant="outline"
                className="min-w-32 justify-start gap-2 bg-card"
                aria-describedby={activeCount ? filterCountId : undefined}
              />
            }
          >
            <SlidersHorizontal className="size-4 text-muted-foreground" />
            {filterLabel}
            {activeCount > 0 && <span aria-hidden="true">({activeCount})</span>}
            <ChevronDown
              className={`ml-auto size-3.5 transition-transform ${open ? "rotate-180" : ""}`}
            />
          </CollapsibleTrigger>
        )}
        {activeCount > 0 && (
          <Button
            variant="ghost"

            className="text-muted-foreground"
            onClick={onClear}
          >
            <RotateCcw className="size-3.5" />
            Clear filters
          </Button>
        )}
        <Tooltip>
          <TooltipTrigger
            render={
              <Button
                variant="outline"
                size="icon"
                onClick={onRefresh}
                disabled={refreshing}
                aria-label="Refresh records"
                aria-busy={refreshing}
                className="bg-card text-muted-foreground"
              />
            }
          >
            <RotateCcw
              aria-hidden="true"
              className={`size-3.5 ${refreshing ? "motion-safe:animate-spin motion-safe:[animation-direction:reverse]" : ""}`}
            />
          </TooltipTrigger>
          <TooltipContent>Refresh records</TooltipContent>
        </Tooltip>
      </ListToolbar>
      {advanced && activeCount > 0 && (
        <span id={filterCountId} className="sr-only">
          {activeCount} {activeCount === 1 ? "filter" : "filters"} applied
        </span>
      )}
      {advanced && (
        <CollapsibleContent className="@container/advanced-filters mt-3 rounded-lg border border-border bg-card">
          <div className="grid items-start gap-5 p-4 sm:p-5 @min-2xl/advanced-filters:grid-cols-2">
            {advanced}
          </div>
        </CollapsibleContent>
      )}
    </Collapsible>
  )
}

export function ManagementPagination(
  props: ComponentProps<typeof DataTablePagination>
) {
  const { page, pageSize, totalItems } = props
  const pages = Math.max(1, Math.ceil(totalItems / pageSize)),
    current = Math.min(page, pages)
  const start = totalItems ? (current - 1) * pageSize + 1 : 0,
    end = Math.min(current * pageSize, totalItems)
  return (
    <div className="flex flex-col gap-3 border-t border-border bg-card px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
      <p className="text-xs text-muted-foreground">
        Showing{" "}
        <span className="font-medium text-foreground tabular-nums">
          {start}–{end}
        </span>{" "}
        of{" "}
        <span className="font-medium text-foreground tabular-nums">
          {totalItems}
        </span>
      </p>
      <div className="flex min-w-0 flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <span className="text-xs text-muted-foreground">
          Page {current} of {pages}
        </span>
        <div className="min-w-0 [&>div]:border-0 [&>div]:bg-transparent [&>div]:p-0 [&>div>p]:hidden">
          <DataTablePagination {...props} />
        </div>
      </div>
    </div>
  )
}

function recordCellContents(children: ReactNode): ReactNode[] {
  return Children.toArray(children).flatMap((cell) => {
    if (!isValidElement<{ children: ReactNode }>(cell)) return [cell]
    if (cell.type === Fragment) return recordCellContents(cell.props.children)
    return [cell.props.children]
  })
}

export function RecordsTable({
  headers,
  children,
  footer,
  selection,
  sort,
  loading = false,
}: {
  headers: string[]
  children: ReactNode
  footer?: ReactNode
  selection?: ReactNode
  sort?: { column: number; direction: SortDirection; onToggle: () => void }
  loading?: boolean
}) {
  const rows = Children.toArray(children)
  const statusIndex = headers.findIndex((header) =>
    header.toLowerCase().includes("status")
  )
  const actionIndex = headers.findIndex((header) => /^actions?$/i.test(header))
  return (
    <TableFrame className="@container/records" aria-busy={loading}>
      <div className="hidden @min-2xl/records:block">
        <Table className="[&_td]:px-3 [&_td]:py-2.5 [&_td]:align-middle [&_td_[data-slot=button][data-variant=link]]:font-medium [&_td_[data-slot=button][data-variant=link]]:text-foreground [&_td:first-child]:max-w-sm [&_td:last-child]:w-16 [&_td:last-child]:text-right">
          <TableHeader>
            <TableRow className="bg-muted/60 hover:bg-muted/60">
              {headers.map((header, index) => (
                <TableHead
                  key={header}
                  aria-sort={
                    sort?.column === index
                      ? ariaSort(sort.direction)
                      : undefined
                  }
                  className="h-10 px-3 py-2 text-xs font-medium whitespace-nowrap text-muted-foreground last:text-right"
                >
                  <span className="inline-flex items-center gap-3">
                    {index === 0 && selection}
                    {sort?.column === index ? (
                      <TableSortButton
                        label={header}
                        direction={sort.direction}
                        onSort={sort.onToggle}
                      />
                    ) : (
                      header
                    )}
                  </span>
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {loading ? (
              <DataTableSkeletonRows columns={headers.length} rows={3} avatar />
            ) : (
              children
            )}
          </TableBody>
        </Table>
      </div>
      {sort && (
        <div className="flex justify-end border-b border-border px-4 py-2 @min-2xl/records:hidden">
          <TableSortButton
            label={headers[sort.column]}
            direction={sort.direction}
            onSort={sort.onToggle}
          />
        </div>
      )}
      {selection && (
        <div className="border-b p-4 @min-2xl/records:hidden">
          {selection}
          <span className="ml-3 text-sm text-muted-foreground">
            Select this page
          </span>
        </div>
      )}
      <div className="divide-y divide-border @min-2xl/records:hidden">
        {loading
          ? [0, 1, 2].map((row) => (
              <div key={row} aria-hidden="true" className="space-y-4 p-4">
                <div className="flex items-center gap-3">
                  <Skeleton className="size-9 shrink-0 rounded-full" />
                  <div className="min-w-0 flex-1 space-y-1">
                    <Skeleton className="h-4 w-36 max-w-full" />
                    <Skeleton className="h-4 w-28 max-w-full" />
                  </div>
                  {actionIndex >= 0 && <Skeleton className="size-7 shrink-0" />}
                </div>
                {statusIndex >= 0 && <Skeleton className="h-5 w-20" />}
                <div className="grid grid-cols-2 gap-x-4 gap-y-3">
                  {headers.map((header, index) =>
                    index === 0 ||
                    index === statusIndex ||
                    index === actionIndex ? null : (
                      <div key={header} className="min-w-0 space-y-1">
                        <span className="block text-xs text-muted-foreground">
                          {header}
                        </span>
                        <Skeleton className="h-5 w-3/4" />
                      </div>
                    )
                  )}
                </div>
              </div>
            ))
          : rows.map((row, rowIndex) => {
              if (!isValidElement<{ children: ReactNode }>(row)) return null
              const cells = recordCellContents(row.props.children)
              return (
                <article
                  key={row.key ?? rowIndex}
                  className="space-y-4 p-4"
                  aria-label={`Record ${rowIndex + 1}`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0 flex-1 wrap-anywhere [&_[data-slot=button]]:h-auto [&_[data-slot=button]]:max-w-full [&_[data-slot=button]]:p-0 [&_[data-slot=button]]:text-left [&_[data-slot=button]]:whitespace-normal">
                      {cells[0]}
                    </div>
                    {actionIndex >= 0 && cells[actionIndex]}
                  </div>
                  {statusIndex >= 0 && <div>{cells[statusIndex]}</div>}
                  <dl className="grid grid-cols-2 gap-x-4 gap-y-3">
                    {headers.map((header, index) =>
                      index === 0 ||
                      index === statusIndex ||
                      index === actionIndex ? null : (
                        <div key={header} className="min-w-0">
                          <dt className="mb-1 text-xs text-muted-foreground">
                            {header}
                          </dt>
                          <dd className="text-sm [overflow-wrap:anywhere]">
                            {cells[index]}
                          </dd>
                        </div>
                      )
                    )}
                  </dl>
                </article>
              )
            })}
      </div>
      {loading ? <DataTableSkeletonFooter /> : footer}
    </TableFrame>
  )
}

export { RecordPage } from "@/features/management/components/record-page"

export { TableRow, TableCell }
