"use client"

import { useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Eye, MessageSquareQuote, Search, Send } from "lucide-react"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { Choice } from "@/features/locations/components/management-controls"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { createTestimonial } from "../api/testimonials-api"
import { testimonialKeys, useTestimonials } from "../hooks/use-testimonials"
import type {
  TestimonialFilters,
  TestimonialInput,
  TestimonialStatus,
} from "../types/testimonial"

function formatDate(value: string | null) {
  if (!value) return "-"
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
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

const emptyForm: TestimonialInput = {
  title: "",
  related_activity: "",
  experience_description: "",
  lessons_learned: "",
}

function SubmitForm() {
  const queryClient = useQueryClient()
  const [values, setValues] = useState(emptyForm)
  const [error, setError] = useState("")
  const mutation = useMutation({
    mutationFn: createTestimonial,
    onSuccess: async () => {
      setValues(emptyForm)
      setError("")
      toast.success("Testimonial submitted for review.")
      await queryClient.invalidateQueries({ queryKey: testimonialKeys.all })
    },
    onError: (cause) => toast.error(cause.message),
  })
  function update<K extends keyof TestimonialInput>(
    key: K,
    value: TestimonialInput[K]
  ) {
    setValues((current) => ({ ...current, [key]: value }))
    setError("")
  }
  function submit() {
    const payload = {
      title: values.title.trim(),
      related_activity: values.related_activity?.trim() || null,
      experience_description: values.experience_description.trim(),
      lessons_learned: values.lessons_learned.trim(),
    }
    if (
      !payload.title ||
      !payload.experience_description ||
      !payload.lessons_learned
    ) {
      setError("Title, experience, and lessons learned are required.")
      return
    }
    mutation.mutate(payload)
  }
  return (
    <form
      className="border-b pb-6"
      onSubmit={(event) => {
        event.preventDefault()
        submit()
      }}
    >
      <h2 className="text-base font-semibold">Submit a Testimonial</h2>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="testimonial-title">Testimonial Title</Label>
          <Input
            id="testimonial-title"
            value={values.title}
            maxLength={200}
            required
            disabled={mutation.isPending}
            onChange={(event) => update("title", event.target.value)}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="testimonial-activity">
            Related Activity (optional)
          </Label>
          <Input
            id="testimonial-activity"
            value={values.related_activity ?? ""}
            maxLength={200}
            disabled={mutation.isPending}
            onChange={(event) => update("related_activity", event.target.value)}
          />
        </div>
        <div className="space-y-2 md:col-span-2">
          <Label htmlFor="testimonial-experience">
            Experience / Description
          </Label>
          <Textarea
            id="testimonial-experience"
            value={values.experience_description}
            maxLength={10000}
            rows={5}
            required
            disabled={mutation.isPending}
            onChange={(event) =>
              update("experience_description", event.target.value)
            }
          />
        </div>
        <div className="space-y-2 md:col-span-2">
          <Label htmlFor="testimonial-lessons">Lessons Learned</Label>
          <Textarea
            id="testimonial-lessons"
            value={values.lessons_learned}
            maxLength={10000}
            rows={4}
            required
            disabled={mutation.isPending}
            onChange={(event) => update("lessons_learned", event.target.value)}
          />
        </div>
      </div>
      {(error || mutation.isError) && (
        <p role="alert" className="mt-3 text-sm text-destructive">
          {error || mutation.error?.message}
        </p>
      )}
      <div className="mt-4 flex justify-end">
        <Button type="submit" disabled={mutation.isPending}>
          <Send className="size-4" />
          {mutation.isPending ? "Submitting..." : "Submit"}
        </Button>
      </div>
    </form>
  )
}

export function TestimonialsPage({ view }: { view?: "own" } = {}) {
  const access = usePermissions()
  const mode = view ?? (access.can("testimonials.read_all") ? "admin" : "own")
  const canSubmit = access.can("testimonials.create_own") && mode === "own"
  const detailPath =
    mode === "own" ? "/dashboard/testimonials/mine" : "/dashboard/testimonials"
  const [search, setSearch] = useState("")
  const debounced = useDebouncedSearch(search.trim())
  const [filters, setFilters] = useState<Omit<TestimonialFilters, "search">>({
    page: 1,
    status: "ALL",
    user_type: "ALL",
    sort_order: "desc",
  })
  const query = useTestimonials(mode, { ...filters, search: debounced })
  const setFilter = <K extends keyof typeof filters>(
    key: K,
    value: (typeof filters)[K]
  ) =>
    setFilters((current) => ({
      ...current,
      [key]: value,
      page: key === "page" ? (value as number) : 1,
    }))
  return (
    <main
      className={`mx-auto w-full min-w-0 p-5 sm:p-7 lg:p-8 ${mode === "own" ? "max-w-5xl" : "max-w-[1500px]"}`}
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <PageTitle icon={MessageSquareQuote}>
            {mode === "own" ? "My Testimonials" : "Testimonials"}
          </PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {mode === "admin"
              ? "Review and manage testimonials submitted by volunteers and coordinators."
              : "Share your Y-VIA experience and track your submitted testimonials."}
          </p>
        </div>
      </div>

      {canSubmit && (
        <div className="mt-6">
          <SubmitForm />
        </div>
      )}

      {mode === "own" && (
        <h2 className="mt-7 text-base font-semibold">My Submissions</h2>
      )}

      <div className="mt-7 mb-4 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end [&_label]:sr-only">
        <div className="relative w-full sm:max-w-xs">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setFilter("page", 1)
            }}
            placeholder="Search testimonials..."
            aria-label="Search testimonials"
            className="bg-card pl-9"
          />
        </div>
        <Choice
          label="Status"
          value={filters.status}
          onChange={(value) =>
            setFilter("status", value as TestimonialFilters["status"])
          }
          options={[
            { value: "ALL", label: "All statuses" },
            { value: "PENDING", label: "Pending" },
            { value: "PUBLISHED", label: "Published" },
            { value: "REJECTED", label: "Rejected" },
            { value: "UNPUBLISHED", label: "Unpublished" },
          ]}
        />
        {mode === "admin" && (
          <Choice
            label="User Type"
            value={filters.user_type}
            onChange={(value) =>
              setFilter("user_type", value as TestimonialFilters["user_type"])
            }
            options={[
              { value: "ALL", label: "All users" },
              { value: "VOLUNTEER", label: "Volunteer" },
              { value: "CLUSTER_COORDINATOR", label: "Cluster Coordinator" },
              {
                value: "DZONGKHAG_COORDINATOR",
                label: "Dzongkhag Coordinator",
              },
            ]}
          />
        )}
        {mode === "admin" && (
          <Choice
            label="Sort by date"
            value={filters.sort_order}
            onChange={(value) =>
              setFilter("sort_order", value as "asc" | "desc")
            }
            options={[
              { value: "desc", label: "Newest first" },
              { value: "asc", label: "Oldest first" },
            ]}
          />
        )}
      </div>

      {query.isError ? (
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
      ) : query.isPending ? (
        <div role="status" className="space-y-4 rounded-lg border bg-card p-5">
          {Array.from({ length: 5 }, (_, index) => (
            <Skeleton key={index} className="h-7 w-full" />
          ))}
        </div>
      ) : query.data.data.length === 0 ? (
        <ListEmptyState
          icon={MessageSquareQuote}
          title={mode === "own" ? "No submissions yet" : "No testimonials yet"}
          description={
            canSubmit
              ? "Share your Y-VIA experience using the submission form above."
              : "Submitted testimonials will appear here once they are available."
          }
          filtered={Boolean(
            search.trim() ||
            filters.status !== "ALL" ||
            filters.user_type !== "ALL" ||
            filters.page > 1
          )}
          onReset={() => {
            setSearch("")
            setFilters({ ...filters, page: 1, status: "ALL", user_type: "ALL" })
          }}
        />
      ) : (
        <div className="overflow-hidden rounded-lg border bg-card">
          <div className="overflow-x-auto">
            <Table
              className={mode === "admin" ? "min-w-[880px]" : "min-w-[600px]"}
            >
              <TableHeader>
                <TableRow>
                  {mode === "admin" && <TableHead>Submitter</TableHead>}
                  <TableHead>Testimonial</TableHead>
                  {mode === "admin" && <TableHead>Related Activity</TableHead>}
                  <TableHead>Status</TableHead>
                  {mode === "own" && <TableHead>Related Activity</TableHead>}
                  <TableHead>Submitted</TableHead>
                  <TableHead className="w-16">
                    <span className="sr-only">View</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.data.map((record) => (
                  <TableRow key={record.id}>
                    {mode === "admin" && (
                      <TableCell>
                        <p className="font-medium">{record.submitter_name}</p>
                        <p className="text-xs text-muted-foreground">
                          {record.user_type}
                        </p>
                      </TableCell>
                    )}
                    <TableCell className="font-medium">
                      <Link
                        href={`${detailPath}/${record.id}`}
                        className="block max-w-xs break-words whitespace-normal hover:underline"
                      >
                        {record.title}
                      </Link>
                    </TableCell>
                    {mode === "admin" && (
                      <TableCell className="max-w-xs truncate">
                        {record.related_activity || "-"}
                      </TableCell>
                    )}
                    <TableCell>
                      <Badge
                        variant="outline"
                        className={statusStyles[record.status]}
                      >
                        {statusLabel(record.status)}
                      </Badge>
                    </TableCell>
                    {mode === "own" && (
                      <TableCell className="max-w-xs truncate">
                        {record.related_activity || "-"}
                      </TableCell>
                    )}
                    <TableCell>{formatDate(record.created_at)}</TableCell>
                    <TableCell>
                      <Button
                        nativeButton={false}
                        render={<Link href={`${detailPath}/${record.id}`} />}
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`View ${record.title}`}
                        title="View testimonial"
                      >
                        <Eye className="size-4" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <DataTablePagination
            page={filters.page}
            pageSize={query.data.meta.page_size}
            totalItems={query.data.meta.total_items}
            onPageChange={(page) => setFilter("page", page)}
          />
        </div>
      )}
    </main>
  )
}
