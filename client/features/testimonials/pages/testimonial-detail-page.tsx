"use client"
import { testimonialStatusLabel } from "../lib/status"

import { StatusBadge } from "@/components/ui/status-badge"
import { useState, type ReactNode } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft,
  ChevronDown,
  ClipboardList,
  History,
  MessageSquareQuote,
} from "lucide-react"
import { toast } from "sonner"

import { PageTitle } from "@/components/page-title"
import { ProfileSection } from "@/components/profile-section"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Skeleton } from "@/components/ui/skeleton"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { ReviewConfirmation } from "@/features/management/components/workflow-ui"
import { ApiError } from "@/lib/api/http"
import {
  nextActions,
  testimonialAction,
  withdrawTestimonial,
  deleteTestimonial,
} from "../api/testimonials-api"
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

function publicationMessage(status: TestimonialStatus, mode: "admin" | "own") {
  if (status === "WITHDRAWN") {
    return mode === "admin"
      ? "The author withdrew this testimonial. It is not public and cannot be published again."
      : "You withdrew this testimonial. It is not public and cannot be published again. You can submit a new testimonial."
  }
  if (status === "PUBLISHED") {
    return mode === "admin"
      ? "Selected for the landing page. To remove it, choose Other actions, then Unpublish."
      : "Your testimonial is published and selected for the landing page."
  }
  if (status === "REJECTED")
    return "This testimonial was rejected and is not shown on the landing page."
  if (status === "UNPUBLISHED") {
    return mode === "admin"
      ? "Removed from the landing page. Publish it again to show it."
      : "Your testimonial has been removed from the landing page."
  }
  return mode === "admin"
    ? "Awaiting review. Publish this testimonial to show the author's name, role and experience on the landing page. Email and lessons learned stay private."
    : "Awaiting administrator review. Your testimonial is not public yet."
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
  const router = useRouter()
  const [confirmWithdrawal, setConfirmWithdrawal] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const mutation = useMutation({
    mutationFn: (action: "publish" | "reject" | "unpublish") =>
      testimonialAction(id, action),
    onSuccess: async (record) => {
      toast.success(`Testimonial ${record.status.toLowerCase()}.`)
      await queryClient.invalidateQueries({ queryKey: testimonialKeys.all })
    },
    onError: async (cause) => {
      toast.error(cause.message)
      if (cause instanceof ApiError && cause.status === 409) {
        await queryClient.invalidateQueries({ queryKey: testimonialKeys.all })
      }
    },
  })
  const withdrawal = useMutation({
    mutationFn: () => withdrawTestimonial(id),
    onSuccess: async () => {
      toast.success("Testimonial withdrawn.")
      setConfirmWithdrawal(false)
      await queryClient.invalidateQueries({ queryKey: testimonialKeys.all })
    },
    onError: async (cause) => {
      if (cause instanceof ApiError && cause.status === 409) {
        await queryClient.invalidateQueries({ queryKey: testimonialKeys.all })
      }
    },
  })
  const deletion = useMutation({
    mutationFn: () => deleteTestimonial(id),
    onSuccess: async () => {
      setConfirmDelete(false)
      await queryClient.cancelQueries({ queryKey: testimonialKeys.all })
      queryClient.removeQueries({
        predicate: ({ queryKey }) =>
          queryKey[0] === "testimonials" &&
          queryKey[2] === "own" &&
          queryKey[3] === "detail" &&
          queryKey[4] === id,
      })
      router.replace("/dashboard/testimonials/mine")
      await queryClient.invalidateQueries({ queryKey: testimonialKeys.all })
      toast.success("Testimonial deleted.")
    },
  })

  if (query.isPending) {
    return (
      <main className="mx-auto w-full max-w-[900px] space-y-5 p-5 sm:p-7 lg:p-8">
        <Skeleton className="h-8 w-28" />
        <Skeleton className="h-16 w-full max-w-md" />
        <Skeleton className="h-[420px] w-full" />
      </main>
    )
  }
  if (query.isError) {
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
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
  const added = record.source === "ADDED"
  const canWithdraw =
    mode === "own" &&
    access.can("testimonials.withdraw_own") &&
    record.status !== "WITHDRAWN"
  const canDelete = mode === "own" && access.can("testimonials.delete_own")
  const actions =
    mode === "admin" && !record.deleted_at ? nextActions(record.status) : []
  const allowed = {
    publish: access.can("testimonials.publish"),
    reject: access.can("testimonials.reject"),
    unpublish: access.can("testimonials.unpublish"),
  }

  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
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
      >
        <ArrowLeft className="size-4" />
        Back
      </Button>

      <div className="mt-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <PageTitle icon={MessageSquareQuote}>Testimonial details</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {added ? "Added" : "Submitted"} {formatDateTime(record.created_at)}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {canWithdraw && (
            <Button
              variant="outline"
              disabled={withdrawal.isPending || deletion.isPending}
              onClick={() => {
                withdrawal.reset()
                setConfirmWithdrawal(true)
              }}
            >
              Withdraw testimonial
            </Button>
          )}
          {canDelete && (
            <DropdownMenu>
              <DropdownMenuTrigger
                render={
                  <Button
                    variant="outline"
                    disabled={withdrawal.isPending || deletion.isPending}
                  />
                }
              >
                Other actions
                <ChevronDown aria-hidden="true" />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuItem
                  variant="destructive"
                  onClick={() => setConfirmDelete(true)}
                >
                  Delete testimonial
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
          {record.status === "PUBLISHED" && !record.deleted_at && (
            <Button
              variant="outline"
              role="link"
              nativeButton={false}
              render={<Link href="/#testimonials" />}
            >
              View landing page
            </Button>
          )}
          {actions.some((action) => action === "publish") &&
            allowed.publish && (
              <Button
                disabled={mutation.isPending}
                onClick={() => mutation.mutate("publish")}
              >
                {mutation.isPending ? "Saving..." : "Publish"}
              </Button>
            )}
          {actions.some(
            (action) => action !== "publish" && allowed[action]
          ) && (
            <DropdownMenu>
              <DropdownMenuTrigger
                render={
                  <Button variant="outline" disabled={mutation.isPending} />
                }
              >
                Other actions
                <ChevronDown aria-hidden="true" />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                {actions
                  .filter((action) => action !== "publish" && allowed[action])
                  .map((action) => (
                    <DropdownMenuItem
                      key={action}
                      variant="destructive"
                      onClick={() => mutation.mutate(action)}
                    >
                      {actionLabel(action)}
                    </DropdownMenuItem>
                  ))}
              </DropdownMenuContent>
            </DropdownMenu>
          )}
          {mode === "admin" &&
            record.status !== "WITHDRAWN" &&
            !record.deleted_at &&
            !actions.some((action) => allowed[action]) && (
              <p className="text-sm text-muted-foreground">
                You have view-only access to this testimonial.
              </p>
            )}
        </div>
      </div>

      {mutation.isError && (
        <p role="alert" className="mt-4 text-sm text-destructive">
          {mutation.error.message}
        </p>
      )}

      <section
        aria-label="Testimonial"
        className={`mt-8 grid items-start gap-6 ${mode === "admin" ? "lg:grid-cols-[minmax(0,1fr)_280px]" : ""}`}
      >
        <div className="min-w-0 space-y-6">
          <ProfileSection title="Testimonial" icon={MessageSquareQuote}>
            <header>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge>
                  {record.deleted_at
                    ? "Deleted"
                    : testimonialStatusLabel(record.status)}
                </StatusBadge>
                <span className="text-xs text-muted-foreground">
                  {record.user_type}
                </span>
                {added && <Badge variant="outline">Added by staff</Badge>}
              </div>
              <h2 className="mt-3 text-xl leading-tight font-semibold tracking-tight [overflow-wrap:anywhere] sm:text-2xl">
                {record.title}
              </h2>
              <p className="mt-3 text-sm leading-6 text-muted-foreground">
                {record.deleted_at
                  ? "The author deleted this testimonial. It is retained here for review history and cannot be published again."
                  : publicationMessage(record.status, mode)}
              </p>
            </header>
            <div className="mt-6 space-y-6 border-t pt-6">
              <section>
                <h3 className="text-sm font-semibold">
                  {added ? "Testimonial" : "Experience"}
                </h3>
                <p className="mt-3 text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
                  {record.experience_description}
                </p>
              </section>

              {record.lessons_learned && (
                <section>
                  <h3 className="text-sm font-semibold">Lessons learned</h3>
                  <p className="mt-3 text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
                    {record.lessons_learned}
                  </p>
                </section>
              )}
            </div>
          </ProfileSection>
          <ProfileSection title="Submission details" icon={ClipboardList}>
            <dl className="grid gap-x-6 gap-y-5 sm:grid-cols-2">
              <Field
                label={added ? "Author" : "Submitter"}
                value={record.submitter_name}
              />
              {added ? (
                <>
                  <Field label="Role or affiliation" value={record.user_type} />
                  <Field label="Added by" value={record.added_by_name} />
                  <Field
                    label="Consent confirmed"
                    value={formatDateTime(record.consent_confirmed_at)}
                  />
                </>
              ) : (
                <Field label="Email" value={record.submitter_email} />
              )}
              {record.deleted_at && (
                <>
                  <Field
                    label="Deleted by author"
                    value={formatDateTime(record.deleted_at)}
                  />
                  <Field
                    label="Status before deletion"
                    value={testimonialStatusLabel(record.status)}
                  />
                </>
              )}
              <Field
                label="Last status change"
                value={formatDateTime(record.status_changed_at)}
              />
              <Field label="Changed by" value={record.status_changed_by_name} />
              <Field
                label="Published"
                value={formatDateTime(record.published_at)}
              />
            </dl>
          </ProfileSection>
        </div>
        {mode === "admin" && (
          <ProfileSection title="Status history" icon={History}>
            {record.status_events.length ? (
              <ol className="mt-4 space-y-5">
                {record.status_events.map((event) => (
                  <li key={event.id} className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2 text-sm">
                      {event.from_status && (
                        <>
                          <StatusBadge>
                            {testimonialStatusLabel(event.from_status)}
                          </StatusBadge>
                          <span>to</span>
                        </>
                      )}
                      <StatusBadge>
                        {testimonialStatusLabel(event.to_status)}
                      </StatusBadge>
                    </div>
                    <time
                      dateTime={event.created_at}
                      className="block text-xs leading-5 text-muted-foreground"
                    >
                      {formatDateTime(event.created_at)}
                    </time>
                    {event.actor_name ? (
                      <p className="text-xs leading-5 text-muted-foreground">
                        {event.actor_name}
                      </p>
                    ) : null}
                  </li>
                ))}
              </ol>
            ) : (
              <p className="mt-3 text-sm text-muted-foreground">
                No status history was returned.
              </p>
            )}
          </ProfileSection>
        )}
      </section>
      {confirmWithdrawal && canWithdraw && (
        <ReviewConfirmation
          title="Withdraw this testimonial?"
          description="Your testimonial will be removed from review and the public homepage, if published. Your submission and review history will be retained. This cannot be undone; you can submit a new testimonial."
          confirmLabel="Withdraw testimonial"
          withComment={false}
          destructive
          pending={withdrawal.isPending}
          onCancel={() => setConfirmWithdrawal(false)}
          onConfirm={() => withdrawal.mutateAsync()}
        />
      )}
      {confirmDelete && canDelete && (
        <ReviewConfirmation
          title="Delete this testimonial?"
          description="This removes the testimonial from My Testimonials and the public homepage, if published. Administrators will retain the submission and review history. This cannot be undone."
          confirmLabel="Delete testimonial"
          withComment={false}
          destructive
          pending={deletion.isPending}
          onCancel={() => setConfirmDelete(false)}
          onConfirm={() => deletion.mutateAsync()}
        />
      )}
    </main>
  )
}
