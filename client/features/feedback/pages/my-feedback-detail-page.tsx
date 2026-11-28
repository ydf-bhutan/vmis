"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, MessageSquareText, Star, Trash2 } from "lucide-react"
import { toast } from "sonner"

import { PageTitle } from "@/components/page-title"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { QueryState } from "@/features/management/components/workflow-ui"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { deleteMyFeedbackSubmission } from "../api"
import { feedbackKeys, useMyFeedbackSubmission } from "../hooks"

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value))
}

export function MyFeedbackDetailPage({ id }: { id: string }) {
  const router = useRouter()
  const cache = useQueryClient()
  const permissions = usePermissions()
  const canDelete = permissions.can("feedback.delete_own")
  const [confirming, setConfirming] = useState(false)
  const query = useMyFeedbackSubmission(id)
  const remove = useMutation({
    mutationFn: () => deleteMyFeedbackSubmission(id),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: feedbackKeys })
      toast.success("Your feedback was deleted.")
      router.replace("/dashboard/feedback")
    },
    onError: (error) => toast.error(error.message),
  })

  if (query.isPending)
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <Skeleton className="h-8 w-24" />
        <Skeleton className="mt-6 h-16 w-2/3" />
        <Skeleton className="mt-6 h-96 w-full" />
      </main>
    )

  if (query.isError)
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <Button
          nativeButton={false}
          render={<Link href="/dashboard/feedback" />}
          variant="outline"
          size="sm"
        >
          <ArrowLeft /> Back to feedback
        </Button>
        <div className="mt-6">
          <QueryState error={query.error} retry={() => void query.refetch()} />
        </div>
      </main>
    )

  const feedback = query.data
  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/feedback" />}
        variant="outline"
        size="sm"
      >
        <ArrowLeft /> Back to feedback
      </Button>

      <div className="mt-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <PageTitle icon={MessageSquareText}>Your feedback</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            Shared {formatDate(feedback.submitted_at)}
          </p>
        </div>
        {canDelete && (
          <Button
            variant="destructive"
            size="sm"
            onClick={() => setConfirming(true)}
          >
            <Trash2 /> Delete feedback
          </Button>
        )}
      </div>

      <section className="mt-7 space-y-4" aria-label="Feedback answers">
        {feedback.answers.map((answer, index) => (
          <Card key={answer.question_id}>
            <CardContent className="px-5 sm:px-6">
              <article>
                <p className="text-xs text-muted-foreground">
                  Question {index + 1}
                </p>
                <h2 className="mt-2 text-sm leading-6 font-semibold [overflow-wrap:anywhere]">
                  {answer.question_prompt}
                </h2>
                {answer.rating_value !== null &&
                answer.question_type === "LINEAR_SCALE" ? (
                  <p className="mt-3 text-sm">
                    {answer.rating_value} / {answer.scale_max}
                  </p>
                ) : answer.rating_value !== null ? (
                  <div className="mt-3 flex items-center gap-2">
                    <div
                      className="flex gap-0.5"
                      aria-label={`${answer.rating_value} out of 5`}
                    >
                      {[1, 2, 3, 4, 5].map((value) => (
                        <Star
                          key={value}
                          className={`size-5 ${
                            value <= answer.rating_value!
                              ? "fill-primary-button text-primary-button"
                              : "text-muted-foreground/30"
                          }`}
                          aria-hidden="true"
                        />
                      ))}
                    </div>
                    <span className="text-sm font-medium">
                      {answer.rating_value} out of 5
                    </span>
                  </div>
                ) : answer.selected_options?.length ? (
                  <ul className="mt-3 space-y-1 text-sm leading-6">
                    {answer.selected_options.map((option) => (
                      <li key={option} className="[overflow-wrap:anywhere]">
                        {option}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-3 text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap text-foreground">
                    {answer.text_value || "Not answered"}
                  </p>
                )}
              </article>
            </CardContent>
          </Card>
        ))}
      </section>

      <AlertDialog open={canDelete && confirming} onOpenChange={setConfirming}>
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Delete your feedback?</AlertDialogTitle>
            <AlertDialogDescription>
              This permanently removes this feedback and all of its answers.
              This action cannot be undone.
            </AlertDialogDescription>
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={remove.isPending}
                onClick={() => setConfirming(false)}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={remove.isPending}
                onClick={() => remove.mutate()}
              >
                {remove.isPending ? "Deleting..." : "Delete feedback"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
