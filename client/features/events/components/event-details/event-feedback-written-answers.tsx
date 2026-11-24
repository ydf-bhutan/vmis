"use client"

import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Skeleton } from "@/components/ui/skeleton"
import { EmptyState } from "@/components/empty-state"
import {
  eventKeys,
  getEventFeedbackAnswers,
  type EventFeedbackAnswerFilters,
} from "@/features/events/api/events-api"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"

export function EventFeedbackWrittenAnswers({
  eventId,
  filters,
  formatDate,
}: {
  eventId: string
  filters: EventFeedbackAnswerFilters
  formatDate: (value: string | null) => string
}) {
  const [page, setPage] = useState(1)
  const userId = useCurrentUser().data?.id
  const query = useQuery({
    queryKey: eventKeys.feedbackAnswers(
      eventId,
      userId ?? "signed-out",
      page,
      filters
    ),
    queryFn: ({ signal }) =>
      getEventFeedbackAnswers(eventId, page, filters, signal),
    enabled: Boolean(userId),
  })

  if (query.isPending) return <Skeleton className="h-40" />

  if (query.isError)
    return (
      <EmptyState
        title="Written responses could not be loaded"
        description={query.error.message}
        action={
          <Button variant="outline" onClick={() => void query.refetch()}>
            Retry
          </Button>
        }
      />
    )

  const { data, meta } = query.data
  if (!data.length && page > 1 && meta.total_items > 0) {
    return (
      <EmptyState
        title="This page is no longer available"
        action={
          <Button variant="outline" onClick={() => setPage(meta.total_pages)}>
            View last page
          </Button>
        }
      />
    )
  }
  if (!data.length)
    return (
      <EmptyState
        title={
          filters.search.trim()
            ? "No matching written answers"
            : "No written answers yet"
        }
      />
    )

  return (
    <div className="space-y-3">
      {data.map((item) => (
        <Card key={item.id}>
          <CardContent className="space-y-2">
            <time
              dateTime={item.submitted_at}
              className="text-xs text-muted-foreground"
            >
              {formatDate(item.submitted_at)}
            </time>
            <p className="[overflow-wrap:anywhere] whitespace-pre-wrap">
              {item.answer}
            </p>
          </CardContent>
        </Card>
      ))}
      {meta.total_pages > 1 && (
        <DataTablePagination
          page={page}
          pageSize={meta.page_size}
          totalItems={meta.total_items}
          onPageChange={setPage}
        />
      )}
    </div>
  )
}
