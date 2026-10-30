"use client"

import {
  Children,
  createContext,
  isValidElement,
  useState,
  type ReactNode,
  type ComponentProps,
} from "react"
import { ChevronDown, RotateCcw, SlidersHorizontal } from "lucide-react"
import { ListToolbar } from "@/components/list-toolbar"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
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
  total,
  noun = "records",
  showCount = true,
  action,
  filterLabel = "Filters",
}: {
  children: ReactNode
  advanced?: ReactNode
  activeCount?: number
  onClear: () => void
  onRefresh: () => void
  refreshing?: boolean
  total?: number
  noun?: string
  showCount?: boolean
  action?: ReactNode
  filterLabel?: string
}) {
  const [open, setOpen] = useState(false)
  return (
    <Collapsible open={open} onOpenChange={setOpen} className="mb-4 space-y-3">
      <ListToolbar
        actions={
          <>
            <Button
              variant="outline"
              size="icon"
              onClick={onRefresh}
              disabled={refreshing}
              className="shrink-0 bg-card text-muted-foreground"
              aria-label="Refresh records"
              title="Refresh records"
            >
              <RotateCcw
                className={`size-3.5 ${refreshing ? "animate-spin" : ""}`}
              />
            </Button>
            {action}
          </>
        }
      >
        <FilterToolbarContext.Provider value={true}>
          {children}
        </FilterToolbarContext.Provider>
        {advanced && (
          <CollapsibleTrigger
            render={<Button variant="outline" className="gap-2 bg-card" />}
          >
            <SlidersHorizontal className="size-4 text-muted-foreground" />
            {filterLabel}
            <ChevronDown
              className={`size-3.5 transition-transform ${open ? "rotate-180" : ""}`}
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
        {activeCount > 0 && (
          <Badge variant="secondary" className="font-normal">
            {activeCount} {activeCount === 1 ? "filter" : "filters"} applied
          </Badge>
        )}
      </ListToolbar>
      {advanced && (
        <CollapsibleContent className="rounded-lg border border-border bg-card">
          <div className="grid items-start gap-5 p-4 sm:p-5 lg:grid-cols-2">
            {advanced}
          </div>
        </CollapsibleContent>
      )}
      {showCount && (
        <p aria-live="polite" className="text-xs text-muted-foreground">
          {total === undefined ? (
            "Loading records…"
          ) : (
            <>
              <span className="tabular-nums">{total.toLocaleString()}</span>{" "}
              {total === 1
                ? noun.endsWith("ies")
                  ? `${noun.slice(0, -3)}y`
                  : noun.replace(/s$/, "")
                : noun}
            </>
          )}
        </p>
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
      <div className="flex items-center justify-between gap-4">
        <span className="text-xs whitespace-nowrap text-muted-foreground">
          Page {current} of {pages}
        </span>
        <div className="[&>div]:border-0 [&>div]:bg-transparent [&>div]:p-0 [&>div>p]:hidden">
          <DataTablePagination {...props} />
        </div>
      </div>
    </div>
  )
}

export function RecordsTable({
  headers,
  children,
  footer,
  selection,
  sort,
}: {
  headers: string[]
  children: ReactNode
  footer?: ReactNode
  selection?: ReactNode
  sort?: { column: number; direction: SortDirection; onToggle: () => void }
}) {
  const rows = Children.toArray(children)
  const statusIndex = headers.findIndex((header) =>
    header.toLowerCase().includes("status")
  )
  const actionIndex = headers.findIndex((header) => header === "Actions")
  return (
    <div className="min-w-0 overflow-hidden rounded-lg border border-border bg-card">
      <div className="hidden md:block">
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
          <TableBody>{children}</TableBody>
        </Table>
      </div>
      {sort && (
        <div className="flex justify-end border-b border-border px-4 py-2 md:hidden">
          <TableSortButton
            label={headers[sort.column]}
            direction={sort.direction}
            onSort={sort.onToggle}
          />
        </div>
      )}
      {selection && (
        <div className="border-b p-4 md:hidden">
          {selection}
          <span className="ml-3 text-sm text-muted-foreground">
            Select this page
          </span>
        </div>
      )}
      <div className="divide-y divide-border md:hidden">
        {rows.map((row, rowIndex) => {
          if (!isValidElement<{ children: ReactNode }>(row)) return null
          const cells = Children.toArray(row.props.children).map((cell) =>
            isValidElement<{ children: ReactNode }>(cell)
              ? cell.props.children
              : cell
          )
          return (
            <article
              key={row.key ?? rowIndex}
              className="space-y-4 p-4"
              aria-label={`Record ${rowIndex + 1}`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1 [&_[data-slot=button]]:h-auto [&_[data-slot=button]]:p-0 [&_[data-slot=button]]:text-left [&_[data-slot=button]]:whitespace-normal">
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
      {footer}
    </div>
  )
}

export { RecordPage } from "@/features/management/components/record-page"

export { TableRow, TableCell }
