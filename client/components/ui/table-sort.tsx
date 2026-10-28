"use client"

import type { ComponentProps, ReactNode } from "react"
import { ChevronDown, ChevronUp, ChevronsUpDown } from "lucide-react"
import { Button } from "@/components/ui/button"
import { TableHead } from "@/components/ui/table"
import { ariaSort, type SortDirection } from "@/lib/table-sort"

type SortProps = {
  label: string
  direction?: SortDirection
  onSort: () => void
}

export function TableSortButton({ label, direction, onSort }: SortProps) {
  const Icon =
    direction === "asc"
      ? ChevronUp
      : direction === "desc"
        ? ChevronDown
        : ChevronsUpDown
  return (
    <Button
      type="button"
      variant="ghost"
      onClick={onSort}
      aria-label={`Sort by ${label} ${direction === "asc" ? "descending" : "ascending"}`}
      className="-ml-2 gap-1.5 px-2 text-inherit"
    >
      {label}
      <Icon aria-hidden="true" className="size-3.5" />
    </Button>
  )
}

export function SortableTableHead({
  label,
  direction,
  onSort,
  selection,
  ...props
}: SortProps &
  Omit<ComponentProps<typeof TableHead>, "children"> & {
    selection?: ReactNode
  }) {
  return (
    <TableHead {...props} aria-sort={ariaSort(direction)}>
      <div className="flex items-center gap-3">
        {selection}
        <TableSortButton label={label} direction={direction} onSort={onSort} />
      </div>
    </TableHead>
  )
}
