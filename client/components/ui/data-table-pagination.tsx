"use client"

import {
  ChevronsLeft,
  ChevronsRight,
  ChevronLeft,
  ChevronRight,
} from "lucide-react"

import { Button } from "@/components/ui/button"

type DataTablePaginationProps = {
  page: number
  pageSize: number
  totalItems: number
  onPageChange: (page: number) => void
}

export function DataTablePagination({
  page,
  pageSize,
  totalItems,
  onPageChange,
}: DataTablePaginationProps) {
  const pageCount = Math.max(1, Math.ceil(totalItems / pageSize))
  const currentPage = Math.min(page, pageCount)
  const buttons = [
    {
      label: "Go to first page",
      icon: <ChevronsLeft />,
      disabled: currentPage <= 1,
      target: 1,
    },
    {
      label: "Go to previous page",
      icon: <ChevronLeft />,
      disabled: currentPage <= 1,
      target: currentPage - 1,
    },
    {
      label: "Go to next page",
      icon: <ChevronRight />,
      disabled: currentPage >= pageCount,
      target: currentPage + 1,
    },
    {
      label: "Go to last page",
      icon: <ChevronsRight />,
      disabled: currentPage >= pageCount,
      target: pageCount,
    },
  ]

  return (
    <div className="flex flex-col gap-3 border-t border-border bg-card px-4 py-3 text-sm sm:flex-row sm:items-center sm:justify-between">
      <p className="text-muted-foreground">Page {currentPage}</p>
      <div className="flex min-w-0 items-center justify-between gap-3 sm:justify-end">
        <div className="flex flex-wrap items-center gap-1">
          {buttons.map((button) => (
            <Button
              key={button.label}
              type="button"
              variant="outline"
              size="icon-sm"
              aria-label={button.label}
              title={button.label}
              disabled={button.disabled}
              onClick={() => onPageChange(button.target)}
              className="bg-background text-muted-foreground max-sm:size-11"
            >
              {button.icon}
            </Button>
          ))}
        </div>
      </div>
    </div>
  )
}
