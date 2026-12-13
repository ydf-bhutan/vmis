import { Skeleton } from "@/components/ui/skeleton"
import { TableCell, TableRow } from "@/components/ui/table"

export function DataTableSkeletonRows({
  columns,
  rows = 4,
  avatar = false,
}: {
  columns: number
  rows?: number
  avatar?: boolean
}) {
  return Array.from({ length: rows }, (_, row) => (
    <TableRow key={row} aria-hidden="true" className="hover:bg-transparent">
      {Array.from({ length: columns }, (_, column) => (
        <TableCell key={column}>
          <div className="flex min-h-8 items-center gap-2">
            {avatar && column === 0 && (
              <Skeleton className="size-9 shrink-0 rounded-full" />
            )}
            <Skeleton
              className={
                column === columns - 1
                  ? "ml-auto h-5 w-6"
                  : "h-4 w-3/4 max-w-36"
              }
            />
          </div>
        </TableCell>
      ))}
    </TableRow>
  ))
}

export function DataTableSkeletonFooter() {
  return (
    <div
      aria-hidden="true"
      className="flex flex-col gap-3 border-t px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
    >
      <Skeleton className="h-5 w-12" />
      <Skeleton className="h-7 w-28" />
    </div>
  )
}
