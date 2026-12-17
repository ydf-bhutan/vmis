"use client"

import { useState } from "react"
import { Eye } from "lucide-react"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Skeleton } from "@/components/ui/skeleton"
import { useAnnouncementReaders } from "../hooks/use-announcements"
import { formatAnnouncementDate } from "../lib/format"

/** Who has opened a published announcement, newest first. */
export function AnnouncementReaders({
  announcementId,
  readCount,
}: {
  announcementId: string
  readCount: number
}) {
  const [open, setOpen] = useState(false)
  const [page, setPage] = useState(1)
  const query = useAnnouncementReaders(announcementId, page, open)
  const label = `${readCount.toLocaleString()} ${readCount === 1 ? "person" : "people"}`

  return (
    <>
      <span className="inline-flex flex-wrap items-center gap-x-2">
        {label}
        {readCount > 0 && (
          <Button
            variant="link"
            size="sm"
            className="h-auto p-0 font-normal"
            onClick={() => {
              setPage(1)
              setOpen(true)
            }}
          >
            View readers
          </Button>
        )}
      </span>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Read by</DialogTitle>
            <DialogDescription>
              People in the audience who have opened this announcement.
            </DialogDescription>
          </DialogHeader>
          {query.isError ? (
            <div role="alert" className="space-y-3 text-sm">
              <p>{query.error.message}</p>
              <Button variant="outline" onClick={() => void query.refetch()}>
                Try again
              </Button>
            </div>
          ) : query.isPending ? (
            <div
              role="status"
              aria-label="Loading readers"
              className="space-y-2"
            >
              {Array.from({ length: 4 }, (_, index) => (
                <Skeleton key={index} className="h-10 w-full" />
              ))}
            </div>
          ) : (
            <div className="overflow-hidden rounded-lg border">
              <ul aria-label="Readers" className="divide-y">
                {query.data.data.map((reader) => (
                  <li
                    key={reader.user_id}
                    className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm"
                  >
                    <span className="flex min-w-0 items-center gap-2">
                      <Eye
                        className="size-4 shrink-0 text-muted-foreground"
                        aria-hidden="true"
                      />
                      <span className="truncate font-medium">
                        {reader.name}
                      </span>
                    </span>
                    <time
                      dateTime={reader.read_at}
                      className="shrink-0 text-xs text-muted-foreground"
                    >
                      {formatAnnouncementDate(reader.read_at, true)}
                    </time>
                  </li>
                ))}
              </ul>
              {query.data.meta.total_items > query.data.meta.page_size && (
                <DataTablePagination
                  page={page}
                  pageSize={query.data.meta.page_size}
                  totalItems={query.data.meta.total_items}
                  onPageChange={setPage}
                />
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  )
}
