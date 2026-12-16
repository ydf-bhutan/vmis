"use client"

import type { ComponentProps, ReactNode } from "react"
import { ChevronDown, ChevronUp, ChevronsUpDown } from "lucide-react"
import { Button } from "@/components/ui/button"
import { TableHead } from "@/components/ui/table"
import {
  ariaSort,
  nextSortDirection,
  type SortDirection,
} from "@/lib/table-sort"

type SortProps = {
  label: string
  direction?: SortDirection
  initialDirection?: SortDirection
  actionLabel?: string
  onSort: () => void
}

export function TableSortButton({
  label,
  direction,
  initialDirection = "asc",
  actionLabel,
  onSort,
}: SortProps) {
  const nextDirection = direction
    ? nextSortDirection(direction)
    : initialDirection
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
      aria-label={actionLabel ?? `Sort by ${label} ${ariaSort(nextDirection)}`}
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
  initialDirection,
  actionLabel,
  onSort,
  selection,
  ...props
}: SortProps &
  Omit<ComponentProps<typeof TableHead>, "children"> & {
    selection?: ReactNode
  }) {
  return (
    <TableHead mobileControl aria-sort={ariaSort(direction)} {...props}>
      <div className="flex items-center gap-3">
        {selection}
        <TableSortButton
          label={label}
          direction={direction}
          initialDirection={initialDirection}
          actionLabel={actionLabel}
          onSort={onSort}
        />
      </div>
    </TableHead>
  )
}
