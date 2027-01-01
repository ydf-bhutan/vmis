"use client"
import {
  StatusCards,
  useStatusCounts,
} from "@/features/management/components/status-cards"
import {
  BulkSelectionCell,
  BulkSelectionHead,
  CatalogBulkActions,
  CatalogBulkProvider,
  type BulkAction,
} from "@/features/catalog-management/components/catalog-bulk-actions"

import { SearchField } from "@/components/search-field"
import { StatusBadge } from "@/components/ui/status-badge"
import { useState } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Eye, MessageSquareQuote, Plus, Send } from "lucide-react"
import { toast } from "sonner"

import { ListEmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { ToolbarFilter } from "@/components/toolbar-filter"
import { Badge } from "@/components/ui/badge"
import { Calendar } from "@/components/ui/calendar"
import { FieldError } from "@/components/ui/field"
import { SortableTableHead } from "@/components/ui/table-sort"
import { nextSortDirection } from "@/lib/table-sort"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableFrame,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { CatalogCharacterCount } from "@/features/catalog-management/components/catalog-character-count"
import { Choice } from "@/features/locations/components/management-controls"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  createTestimonial,
  testimonialAction,
  withdrawTestimonial,
} from "../api/testimonials-api"
import { testimonialStatusLabel, testimonialStatusOptions } from "../lib/status"
import { testimonialKeys, useTestimonials } from "../hooks/use-testimonials"
import type { TestimonialFilters, TestimonialInput } from "../types/testimonial"

function formatDate(value: string | null) {
  if (!value) return "-"
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(new Date(value))
}

type SubmittedRange = "any" | "7" | "30" | "90" | "365" | "custom"

/** "YYYY-MM-DD" in Bhutan, `days` before today; filters use Bhutan dates. */
function bhutanDay(days: number) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Thimphu" }).format(
    new Date(Date.now() - days * 86_400_000)
  )
}

const emptyForm: TestimonialInput = {
  title: "",
  experience_description: "",
  lessons_learned: "",
}

const defaultFilters: Omit<TestimonialFilters, "search"> = {
  page: 1,
  status: "ALL",
  user_type: "ALL",
  sort_order: "desc",
  submitted_from: "",
  submitted_to: "",
}

function SubmitForm({
  onClose,
  onSubmitted,
}: {
  onClose: () => void
  onSubmitted: () => void
}) {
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
      onSubmitted()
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
    if (mutation.isPending) return
    const payload = {
      title: values.title.trim(),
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
    <CatalogEditorSection
      icon={MessageSquareQuote}
      title="Submit a testimonial"
      description="An administrator will review your submission. If published, your experience, name and role will appear on the landing page."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault()
          submit()
        }}
      >
        <div className="grid gap-5 md:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor="testimonial-title">
              Title{" "}
              <span className="text-destructive" aria-hidden="true">
                *
              </span>
            </Label>
            <Input
              id="testimonial-title"
              value={values.title}
              maxLength={200}
              required
              aria-describedby="testimonial-title-help"
              className="bg-card"
              disabled={mutation.isPending}
              onChange={(event) => update("title", event.target.value)}
            />
            <p
              id="testimonial-title-help"
              className="text-sm text-muted-foreground"
            >
              A short heading to help administrators review your story.
            </p>
            <CatalogCharacterCount value={values.title} maxLength={200} />
          </div>
          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="testimonial-experience">
              Your experience{" "}
              <span className="text-destructive" aria-hidden="true">
                *
              </span>
            </Label>
            <Textarea
              id="testimonial-experience"
              value={values.experience_description}
              maxLength={10000}
              rows={5}
              required
              aria-describedby="testimonial-experience-help"
              className="resize-y bg-card"
              disabled={mutation.isPending}
              onChange={(event) =>
                update("experience_description", event.target.value)
              }
            />
            <p
              id="testimonial-experience-help"
              className="text-sm text-muted-foreground"
            >
              This is the story visitors will read after an administrator
              publishes it.
            </p>
            <CatalogCharacterCount
              value={values.experience_description}
              maxLength={10000}
            />
          </div>
          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="testimonial-lessons">
              Lessons learned{" "}
              <span className="text-destructive" aria-hidden="true">
                *
              </span>
            </Label>
            <Textarea
              id="testimonial-lessons"
              value={values.lessons_learned}
              maxLength={10000}
              rows={4}
              required
              aria-describedby="testimonial-lessons-help"
              className="resize-y bg-card"
              disabled={mutation.isPending}
              onChange={(event) =>
                update("lessons_learned", event.target.value)
              }
            />
            <p
              id="testimonial-lessons-help"
              className="text-sm text-muted-foreground"
            >
              Private reflection for review; this field does not appear on the
              landing page.
            </p>
            <CatalogCharacterCount
              value={values.lessons_learned}
              maxLength={10000}
            />
          </div>
        </div>
        {(error || mutation.isError) && (
          <p role="alert" className="mt-3 text-sm text-destructive">
            {error || mutation.error?.message}
          </p>
        )}
        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <Button
            type="button"
            variant="outline"
            disabled={mutation.isPending}
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button type="submit" disabled={mutation.isPending}>
            <Send className="size-4" />
            {mutation.isPending ? "Submitting..." : "Submit"}
          </Button>
        </div>
      </form>
    </CatalogEditorSection>
  )
}

export function TestimonialsPage({ view }: { view?: "own" } = {}) {
  const access = usePermissions()
  const client = useQueryClient()
  const mode = view ?? (access.can("testimonials.read_all") ? "admin" : "own")
  const canSubmit = access.can("testimonials.create_own") && mode === "own"
  const detailPath =
    mode === "own" ? "/dashboard/testimonials/mine" : "/dashboard/testimonials"
  const [search, setSearch] = useState("")
  const debounced = useDebouncedSearch(search.trim())
  const [filters, setFilters] = useState(defaultFilters)
  const [submitting, setSubmitting] = useState(false)
  const [range, setRange] = useState<SubmittedRange>("any")
  const canAdd = mode === "admin" && access.can("testimonials.create")
  const hasFilters = Boolean(
    search.trim() ||
    filters.status !== "ALL" ||
    filters.user_type !== "ALL" ||
    filters.sort_order !== "desc" ||
    filters.submitted_from ||
    filters.submitted_to ||
    range !== "any"
  )
  const activeFilters = [
    filters.status !== "ALL",
    filters.user_type !== "ALL",
    range !== "any",
  ].filter(Boolean).length
  const rangeError = Boolean(
    filters.submitted_from &&
    filters.submitted_to &&
    filters.submitted_from > filters.submitted_to
  )
  function clearFilters() {
    setSearch("")
    setRange("any")
    setFilters(defaultFilters)
  }
  function chooseRange(next: SubmittedRange) {
    setRange(next)
    setFilters((current) => ({
      ...current,
      page: 1,
      // A custom range starts from whatever was showing, preset or not.
      submitted_from:
        next === "custom"
          ? current.submitted_from
          : next === "any"
            ? ""
            : bhutanDay(Number(next) - 1),
      submitted_to: next === "custom" ? current.submitted_to : "",
    }))
  }
  const query = useTestimonials(mode, {
    ...filters,
    // An inverted custom range would be refused; wait until it is corrected.
    submitted_to: rangeError ? "" : filters.submitted_to,
    search: search.trim() ? debounced : "",
  })
  const counts = useStatusCounts(
    testimonialKeys.all,
    "/api/v1/admin/testimonials/summary",
    { enabled: mode === "admin", refetchInterval: 30_000 }
  )
  const setFilter = <K extends keyof typeof filters>(
    key: K,
    value: (typeof filters)[K]
  ) =>
    setFilters((current) => ({
      ...current,
      [key]: value,
      page: key === "page" ? (value as number) : 1,
    }))
  const showEmptyCreate =
    query.isSuccess &&
    query.data.data.length === 0 &&
    !hasFilters &&
    filters.page === 1
  const primaryAction = canSubmit ? (
    <Button onClick={() => setSubmitting(true)}>
      <Plus aria-hidden="true" />
      Submit testimonial
    </Button>
  ) : canAdd ? (
    <Button
      nativeButton={false}
      render={<Link href="/dashboard/testimonials/new" />}
    >
      <Plus aria-hidden="true" />
      Add testimonial
    </Button>
  ) : undefined
  if (submitting && canSubmit) {
    return (
      <main className="mx-auto w-full min-w-0 p-5 sm:p-7 lg:p-8">
        <SubmitForm
          onClose={() => setSubmitting(false)}
          onSubmitted={() => {
            clearFilters()
            setSubmitting(false)
          }}
        />
      </main>
    )
  }
  const bulkRecords = (query.data?.data ?? []).filter((row) => !row.deleted_at)
  const published = new Set(
    bulkRecords.filter((row) => row.status === "PUBLISHED").map((row) => row.id)
  )
  const withdrawable = new Set(
    bulkRecords.filter((row) => row.status !== "WITHDRAWN").map((row) => row.id)
  )
  const operations: BulkAction[] = []
  if (mode === "admin" && access.can("testimonials.unpublish"))
    operations.push({
      id: "unpublish",
      label: "Unpublish",
      completed: "unpublished",
      description:
        "Published testimonials will be removed from the public homepage.",
      eligible: (id) => published.has(id),
      run: (id) => testimonialAction(id, "unpublish"),
    })
  if (mode === "own" && access.can("testimonials.withdraw_own"))
    operations.push({
      id: "withdraw",
      label: "Withdraw",
      completed: "withdrawn",
      destructive: true,
      description:
        "Withdrawn testimonials leave review and are removed from the public homepage. Review history is retained.",
      eligible: (id) => withdrawable.has(id),
      run: withdrawTestimonial,
    })
  const content = (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <PageTitle icon={MessageSquareQuote}>
            {mode === "own" ? "My testimonials" : "Testimonials"}
          </PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {mode === "admin"
              ? "Review stories from volunteers and coordinators, add ones you collected, and choose what appears on the landing page."
              : "Share your Y-VIA experience and track your submitted testimonials."}
          </p>
        </div>
      </div>

      {mode === "admin" && (
        <StatusCards
          label="Testimonials by status"
          className="mt-7"
          counts={counts}
          statuses={["PENDING", "PUBLISHED", "UNPUBLISHED", "REJECTED"]}
          options={testimonialStatusOptions}
          value={filters.status}
          cleared="ALL"
          onChange={(value) =>
            setFilter("status", value as TestimonialFilters["status"])
          }
        />
      )}
      <ListToolbar
        onRefresh={() => {
          void query.refetch()
          if (mode === "admin") void counts.refetch()
        }}
        refreshing={query.isFetching || counts.isFetching}
        secondaryActions={operations.length > 0 && <CatalogBulkActions />}
        className="mt-7 mb-4"
        actions={!showEmptyCreate ? primaryAction : undefined}
        activeCount={activeFilters}
        primaryControl={
          <SearchField
            label="Search testimonials"
            value={search}
            maxLength={200}
            onChange={(next) => {
              setSearch(next)
              setFilter("page", 1)
            }}
          />
        }
        details={
          mode === "admin" && range === "custom" ? (
            <div className="flex flex-wrap items-start gap-3 rounded-lg border bg-card p-3">
              {(
                [
                  ["submitted_from", "Submitted from"],
                  ["submitted_to", "Submitted to"],
                ] as const
              ).map(([key, label]) => (
                <div key={key} className="grid w-full gap-1.5 sm:w-52">
                  <Label htmlFor={`testimonial-${key}`}>{label}</Label>
                  <Calendar
                    id={`testimonial-${key}`}
                    value={filters[key] ?? ""}
                    triggerLabel={`Choose ${label.toLowerCase()} date`}
                    aria-invalid={key === "submitted_to" && rangeError}
                    onValueChange={(value) => setFilter(key, value)}
                  />
                </div>
              ))}
              {rangeError && (
                <FieldError className="w-full">
                  The start date must be on or before the end date.
                </FieldError>
              )}
            </div>
          ) : undefined
        }
      >
        <Choice
          toolbar
          label="Status"
          value={filters.status}
          onChange={(value) =>
            setFilter("status", value as TestimonialFilters["status"])
          }
          options={testimonialStatusOptions}
        />
        {mode === "admin" && (
          <Choice
            toolbar
            label="Author"
            value={filters.user_type}
            onChange={(value) =>
              setFilter("user_type", value as TestimonialFilters["user_type"])
            }
            options={[
              { value: "ALL", label: "All authors" },
              { value: "VOLUNTEER", label: "Volunteers" },
              { value: "CLUSTER_COORDINATOR", label: "Cluster coordinators" },
              {
                value: "DZONGKHAG_COORDINATOR",
                label: "Dzongkhag coordinators",
              },
              { value: "ADDED", label: "Added by staff" },
            ]}
          />
        )}
        {mode === "admin" && (
          <ToolbarFilter
            label="Submitted"
            value={range}
            onChange={(value) => chooseRange(value as SubmittedRange)}
            options={[
              { value: "any", label: "Any time" },
              { value: "7", label: "Last 7 days" },
              { value: "30", label: "Last 30 days" },
              { value: "90", label: "Last 90 days" },
              { value: "365", label: "Last 12 months" },
              { value: "custom", label: "Custom range" },
            ]}
          />
        )}
        {hasFilters && !(query.isSuccess && query.data.data.length === 0) && (
          <Button type="button" variant="ghost" onClick={clearFilters}>
            Clear filters
          </Button>
        )}
      </ListToolbar>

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
              ? "Share your Y-VIA experience and submit it for administrator review."
              : canAdd
                ? "Stories volunteers and coordinators submit appear here for review. You can also add one you collected."
                : "Stories volunteers and coordinators submit appear here for review."
          }
          filtered={hasFilters || filters.page > 1}
          onReset={clearFilters}
          createAction={primaryAction}
        />
      ) : (
        <TableFrame>
          <Table
            responsive
            className={mode === "admin" ? "min-w-[880px]" : "min-w-[600px]"}
          >
            <TableHeader>
              <TableRow>
                <BulkSelectionHead />
                {mode === "admin" && <TableHead>Author</TableHead>}
                <TableHead>Testimonial</TableHead>
                <TableHead>Status</TableHead>
                <SortableTableHead
                  label="Submitted"
                  direction={filters.sort_order}
                  onSort={() =>
                    setFilter(
                      "sort_order",
                      nextSortDirection(filters.sort_order)
                    )
                  }
                />
                <TableHead className="w-16">
                  <span className="sr-only">View</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {query.data.data.map((record) => (
                <TableRow key={record.id}>
                  <BulkSelectionCell
                    id={record.id}
                    name={record.title || "Testimonial"}
                  />
                  {mode === "admin" && (
                    <TableCell mobileLabel="Author">
                      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                        <p className="font-medium">{record.submitter_name}</p>
                        {record.source === "ADDED" && (
                          <Badge variant="outline">Added by staff</Badge>
                        )}
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {record.user_type}
                      </p>
                    </TableCell>
                  )}
                  <TableCell mobile="title" className="font-medium">
                    <Link
                      href={`${detailPath}/${record.id}`}
                      className="block max-w-xs break-words whitespace-normal hover:text-primary-text"
                    >
                      {record.title}
                    </Link>
                  </TableCell>
                  <TableCell mobile="status">
                    <StatusBadge>
                      {record.deleted_at
                        ? "Deleted"
                        : testimonialStatusLabel(record.status)}
                    </StatusBadge>
                  </TableCell>
                  <TableCell mobileLabel="Submitted">
                    {formatDate(record.created_at)}
                  </TableCell>
                  <TableCell mobile="action">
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

          <DataTablePagination
            page={filters.page}
            pageSize={query.data.meta.page_size}
            totalItems={query.data.meta.total_items}
            onPageChange={(page) => setFilter("page", page)}
          />
        </TableFrame>
      )}
    </main>
  )
  return (
    <CatalogBulkProvider
      records={bulkRecords.map(({ id, title }) => ({
        id,
        name: title || "Testimonial",
      }))}
      scope={JSON.stringify([mode, filters, search])}
      operations={operations}
      disabled={query.isFetching || search.trim() !== debounced}
      onComplete={() =>
        client.invalidateQueries({ queryKey: testimonialKeys.all })
      }
    >
      {content}
    </CatalogBulkProvider>
  )
}
