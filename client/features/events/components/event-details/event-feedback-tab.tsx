"use client"

import type { EventDetailsTabsContext } from "./event-details-tabs-context"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { TabsContent } from "@/components/ui/tabs"
export function EventFeedbackTab({
  context,
}: {
  context: EventDetailsTabsContext
}) {
  const {
    formatDate,
    feedbackAvailable,
    feedbackQuery,
    feedbackPage,
    setFeedbackPage,
  } = context
  return (
    <TabsContent value="feedback" className="space-y-5">
      {feedbackAvailable ? (
        <Card id="event-feedback" className="scroll-mt-6">
          <CardHeader>
            <CardTitle>Volunteer feedback</CardTitle>
            <CardDescription>
              Feedback submitted by volunteers marked present at this event.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {feedbackQuery.isPending ? (
              <Skeleton className="h-24 w-full" />
            ) : feedbackQuery.isError ? (
              <div role="alert" className="space-y-3">
                <p className="text-sm text-destructive">
                  Could not load event feedback. {feedbackQuery.error.message}
                </p>
                <Button
                  variant="outline"
                  onClick={() => void feedbackQuery.refetch()}
                >
                  Retry
                </Button>
              </div>
            ) : feedbackQuery.data.data.length ? (
              <>
                {feedbackQuery.data.data.map((feedback) => (
                  <article
                    key={feedback.id}
                    className="rounded-xl border bg-card p-4"
                  >
                    <div className="flex flex-wrap items-baseline justify-between gap-2">
                      <h3 className="font-medium">{feedback.volunteer_name}</h3>
                      <time
                        className="text-xs text-muted-foreground"
                        dateTime={feedback.submitted_at}
                      >
                        {formatDate(feedback.submitted_at)}
                      </time>
                    </div>
                    <p className="mt-3 text-sm whitespace-pre-wrap">
                      {feedback.content}
                    </p>
                  </article>
                ))}
                {feedbackQuery.data.meta.total_items > 20 && (
                  <div className="flex justify-end gap-2 pt-2">
                    <Button
                      variant="outline"
                      disabled={feedbackPage <= 1}
                      onClick={() => setFeedbackPage((page) => page - 1)}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="outline"
                      disabled={!feedbackQuery.data.meta.has_next}
                      onClick={() => setFeedbackPage((page) => page + 1)}
                    >
                      Next
                    </Button>
                  </div>
                )}
              </>
            ) : (
              <p className="rounded-xl border p-5 text-sm text-muted-foreground">
                No volunteer feedback has been submitted for this event yet.
              </p>
            )}
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Volunteer feedback</CardTitle>
            <CardDescription>
              Feedback will appear after the event is completed and volunteers
              have submitted their responses.
            </CardDescription>
          </CardHeader>
        </Card>
      )}
    </TabsContent>
  )
}
