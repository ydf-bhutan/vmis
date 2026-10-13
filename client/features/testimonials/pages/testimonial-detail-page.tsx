"use client"

import type { ReactNode } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, MessageSquareQuote } from "lucide-react"
import { toast } from "sonner"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { nextActions, testimonialAction } from "../api/testimonials-api"
import { testimonialKeys, useTestimonial } from "../hooks/use-testimonials"
import type { TestimonialStatus } from "../types/testimonial"

function formatDateTime(value: string | null) {
  if (!value) return "-"
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value))
}

const statusStyles: Record<TestimonialStatus, string> = {
  PENDING:
    "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-300",
  PUBLISHED:
    "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300",
  REJECTED:
    "border-red-200 bg-red-50 text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300",
  UNPUBLISHED:
    "border-zinc-200 bg-zinc-100 text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300",
}

function statusLabel(status: TestimonialStatus) {
  return status.charAt(0) + status.slice(1).toLowerCase()
}

function Field({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-1 text-sm break-words whitespace-pre-wrap">
        {value || "-"}
      </dd>
    </div>
  )
}

function actionLabel(action: "publish" | "reject" | "unpublish") {
  return action.charAt(0).toUpperCase() + action.slice(1)
}

export function TestimonialDetailPage({
  id,
  view,
}: {
  id: string
  view?: "own"
}) {
  const access = usePermissions()
  const mode = view ?? (access.can("testimonials.read_all") ? "admin" : "own")
  const query = useTestimonial(mode, id)
  const queryClient = useQueryClient()
  const mutation = useMutation({
    mutationFn: (action: "publish" | "reject" | "unpublish") =>
      testimonialAction(id, action),
    onSuccess: async (record) => {
      toast.success(`Testimonial ${record.status.toLowerCase()}.`)
      await queryClient.invalidateQueries({ queryKey: testimonialKeys.all })
    },
    onError: (cause) => toast.error(cause.message),
  })

  if (query.isPending) {
    return (
      <main className="mx-auto w-full max-w-5xl space-y-5 p-5 sm:p-7 lg:p-8">
        <Skeleton className="h-8 w-28" />
        <Skeleton className="h-16 w-full max-w-md" />
        <Skeleton className="h-[420px] w-full" />
      </main>
    )
  }
  if (query.isError) {
    return (
      <main className="mx-auto w-full max-w-5xl p-5 sm:p-7 lg:p-8">
        <div role="alert" className="rounded-lg border bg-card p-5">
          <p>{query.error.message}</p>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() => void query.refetch()}
          >
            Retry
          </Button>
        </div>
      </main>
    )
  }

  const record = query.data
  const actions = mode === "admin" ? nextActions(record.status) : []
  const allowed = {
    publish: access.can("testimonials.publish"),
    reject: access.can("testimonials.reject"),
    unpublish: access.can("testimonials.unpublish"),
  }

  return (
    <main className="mx-auto w-full max-w-5xl p-5 sm:p-7 lg:p-8">
      <Button
        nativeButton={false}
        render={
          <Link
            href={
              mode === "own"
                ? "/dashboard/testimonials/mine"
                : "/dashboard/testimonials"
            }
          />
        }
        variant="outline"
        size="sm"
      >
        <ArrowLeft className="size-4" />
        Back
      </Button>

      <div className="mt-5 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight">
            <MessageSquareQuote className="size-5" />
            Testimonial Details
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Submitted {formatDateTime(record.created_at)}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {actions.map((action) =>
            allowed[action] ? (
              <Button
                key={action}
                variant={action === "reject" ? "destructive" : "default"}
                disabled={mutation.isPending}
                onClick={() => mutation.mutate(action)}
              >
                {mutation.isPending ? "Saving..." : actionLabel(action)}
              </Button>
            ) : null
          )}
        </div>
      </div>

      <Card className="mt-5 gap-0 py-0">
        <header className="border-b px-5 py-5 sm:px-6">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline" className={statusStyles[record.status]}>
              {statusLabel(record.status)}
            </Badge>
            <span className="text-xs text-muted-foreground">
              {record.user_type}
            </span>
          </div>
          <h2 className="mt-3 text-xl leading-tight font-semibold tracking-tight [overflow-wrap:anywhere] sm:text-2xl">
            {record.title}
          </h2>
        </header>
        <CardContent className="space-y-6 p-5 sm:p-6">
          <dl className="grid gap-x-6 gap-y-5 rounded-lg border bg-muted/10 p-4 sm:grid-cols-2">
            <Field label="Submitter" value={record.submitter_name} />
            <Field label="Email" value={record.submitter_email} />
            <Field label="Related Activity" value={record.related_activity} />
            <Field
              label="Last Status Change"
              value={formatDateTime(record.status_changed_at)}
            />
            <Field label="Changed By" value={record.status_changed_by_name} />
            <Field
              label="Published"
              value={formatDateTime(record.published_at)}
            />
          </dl>

          <section>
            <h3 className="text-sm font-semibold">Experience / Description</h3>
            <p className="mt-3 text-sm leading-6 whitespace-pre-wrap">
              {record.experience_description}
            </p>
          </section>

          <section>
            <h3 className="text-sm font-semibold">Lessons Learned</h3>
            <p className="mt-3 text-sm leading-6 whitespace-pre-wrap">
              {record.lessons_learned}
            </p>
          </section>

          {mode === "admin" && (
            <section>
              <h3 className="text-sm font-semibold">Status History</h3>
              {record.status_events.length ? (
                <ol className="mt-3 space-y-3 border-l pl-4">
                  {record.status_events.map((event) => (
                    <li key={event.id}>
                      <p className="text-sm font-medium">
                        {(event.from_status as TestimonialStatus | null) ||
                          "New"}{" "}
                        to {event.to_status}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {formatDateTime(event.created_at)}
                        {event.actor_name ? ` by ${event.actor_name}` : ""}
                      </p>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="mt-3 text-sm text-muted-foreground">
                  No status history was returned.
                </p>
              )}
            </section>
          )}
        </CardContent>
      </Card>
    </main>
  )
}
