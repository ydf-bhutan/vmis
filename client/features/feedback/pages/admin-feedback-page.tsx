"use client"

import { useMemo, useState } from "react"
import {
  Eye,
  FileDown,
  MessageSquareText,
  RotateCcw,
  Search,
} from "lucide-react"
import { toast } from "sonner"
import { EmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { Choice } from "@/features/locations/components/management-controls"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { exportFeedback } from "../api"
import {
  useFeedbackAnalytics,
  useFeedbackSubmission,
  useFeedbackSubmissions,
} from "../hooks"
import type { FeedbackFilters } from "../types"

const initialFilters: FeedbackFilters = {
  page: 1,
  search: "",
  role_code: "",
  submitted_from: "",
  submitted_to: "",
  sort_by: "submitted_at",
  sort_order: "desc",
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value))
}

function AnalyticsPanel() {
  const query = useFeedbackAnalytics()

  if (query.isPending)
    return (
      <div className="space-y-5 rounded-lg border bg-card p-5 sm:p-6">
        <Skeleton className="h-6 w-36" />
        {[1, 2, 3].map((item) => (
          <div key={item} className="space-y-2 border-t pt-4">
            <Skeleton className="h-4 w-2/3" />
            <Skeleton className="h-2 w-full" />
          </div>
        ))}
      </div>
    )

  if (query.isError)
    return (
      <div role="alert" className="rounded-lg border bg-card p-5">
        <p className="text-sm text-destructive">{query.error.message}</p>
        <Button
          variant="outline"
          className="mt-3"
          onClick={() => void query.refetch()}
        >
          Retry
        </Button>
      </div>
    )

  const analytics = query.data

  return (
    <section className="rounded-lg border bg-card p-5 sm:p-6">
      <div>
        <h2 className="font-semibold">Rating summary</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {analytics.total_submissions}{" "}
          {analytics.total_submissions === 1 ? "submission" : "submissions"}
        </p>
      </div>

      {analytics.ratings.length ? (
        <div className="mt-5 divide-y border-t">
          {analytics.ratings.map((rating) => (
            <div key={rating.question_key} className="space-y-2 py-4">
              <div className="flex items-start justify-between gap-4 text-sm">
                <div className="min-w-0">
                  <p className="font-medium">{rating.prompt}</p>
                  <p className="text-xs text-muted-foreground">
                    {rating.responses}{" "}
                    {rating.responses === 1 ? "response" : "responses"}
                  </p>
                </div>
                <span className="shrink-0 font-semibold">
                  {rating.average?.toFixed(2) ?? "—"} / 5
                </span>
              </div>
              <div
                className="h-2 overflow-hidden rounded-full bg-muted"
                aria-label={`${rating.prompt}: ${rating.average?.toFixed(2) ?? "no score"} out of 5`}
              >
                <div
                  className="h-full rounded-full bg-primary-button"
                  style={{ width: `${((rating.average ?? 0) / 5) * 100}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      ) : (
        <p className="mt-5 border-t pt-5 text-sm text-muted-foreground">
          Rating results will appear after feedback is submitted.
        </p>
      )}
    </section>
  )
}

function SubmissionDetails({
  id,
  onClose,
}: {
  id: string | null
  onClose: () => void
}) {
  const query = useFeedbackSubmission(id)

  return (
    <Dialog open={Boolean(id)} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Feedback response</DialogTitle>
          <DialogDescription>
            Complete answers from the selected submission.
          </DialogDescription>
        </DialogHeader>
        {query.isPending ? (
          <div className="space-y-4">
            {[1, 2, 3].map((item) => (
              <Skeleton key={item} className="h-20" />
            ))}
          </div>
        ) : query.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {query.error.message}
          </p>
        ) : query.data ? (
          <div className="space-y-5">
            <div className="grid gap-2 text-sm sm:grid-cols-2">
              <p>
                <span className="text-muted-foreground">Submitted by:</span>{" "}
                {query.data.user_name}
              </p>
              <p>
                <span className="text-muted-foreground">Role:</span>{" "}
                {query.data.role_label}
              </p>
              <p>
                <span className="text-muted-foreground">Email:</span>{" "}
                {query.data.user_email}
              </p>
              <p>
                <span className="text-muted-foreground">Submitted:</span>{" "}
                {formatDate(query.data.submitted_at)}
              </p>
            </div>
            <div className="space-y-4 border-t pt-5">
              {query.data.answers.map((answer) => (
                <div key={answer.question_id} className="space-y-1">
                  <h3 className="text-sm font-semibold">
                    {answer.question_prompt}
                  </h3>
                  <p className="text-sm whitespace-pre-wrap text-muted-foreground">
                    {answer.rating_value
                      ? `${answer.rating_value} / 5`
                      : answer.text_value}
                  </p>
                </div>
              ))}
            </div>
          </div>
        ) : null}
      </DialogContent>
    </Dialog>
  )
}

export function AdminFeedbackPage() {
  const access = usePermissions()
  const [search, setSearch] = useState("")
  const debouncedSearch = useDebouncedSearch(search.trim())
  const [filters, setFilters] = useState(initialFilters)
  const effectiveFilters = useMemo(
    () => ({ ...filters, search: debouncedSearch }),
    [filters, debouncedSearch]
  )
  const submissions = useFeedbackSubmissions(effectiveFilters)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [exporting, setExporting] = useState<"csv" | "xlsx" | null>(null)
  const hasFilters = Boolean(
    search.trim() ||
    filters.role_code ||
    filters.sort_by !== "submitted_at" ||
    filters.sort_order !== "desc"
  )

  const update = <K extends keyof FeedbackFilters>(
    key: K,
    value: FeedbackFilters[K]
  ) =>
    setFilters((current) => ({
      ...current,
      [key]: value,
      page: key === "page" ? Number(value) : 1,
    }))

  async function download(format: "csv" | "xlsx") {
    setExporting(format)
    try {
      const blob = await exportFeedback(format, effectiveFilters)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement("a")
      anchor.href = url
      anchor.download = `vmis-feedback.${format}`
      anchor.click()
      URL.revokeObjectURL(url)
      toast.success(`Feedback exported as ${format.toUpperCase()}.`)
    } catch (error) {
      toast.error(
        error instanceof Error ? error.message : "Feedback export failed."
      )
    } finally {
      setExporting(null)
    }
  }

  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <PageTitle icon={MessageSquareText}>Feedback</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            Review rating results and complete feedback submissions.
          </p>
        </div>
        {access.can("feedback.export") && (
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              disabled={Boolean(exporting)}
              onClick={() => void download("csv")}
            >
              <FileDown className="size-4" />
              {exporting === "csv" ? "Exporting..." : "Export CSV"}
            </Button>
            <Button
              variant="outline"
              disabled={Boolean(exporting)}
              onClick={() => void download("xlsx")}
            >
              <FileDown className="size-4" />
              {exporting === "xlsx" ? "Exporting..." : "Export XLSX"}
            </Button>
          </div>
        )}
      </div>

      <Tabs defaultValue="summary" className="mt-7">
        <TabsList>
          <TabsTrigger value="summary">Summary</TabsTrigger>
          <TabsTrigger value="submissions">All submissions</TabsTrigger>
        </TabsList>

        <TabsContent value="summary" className="mt-6">
          <AnalyticsPanel />
        </TabsContent>

        <TabsContent value="submissions" className="mt-6 space-y-5">
          <div>
            <h2 className="font-semibold">All submissions</h2>
            <p className="text-sm text-muted-foreground">
              Open a submission to review all ratings and written answers.
            </p>
          </div>

          <div className="grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-[minmax(18rem,1fr)_14rem_14rem_auto]">
            <div className="grid min-w-0 gap-2">
              <Label htmlFor="feedback-search">Search</Label>
              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  id="feedback-search"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Search users"
                  className="bg-card pl-9"
                />
              </div>
            </div>
            <Choice
              label="Role"
              value={filters.role_code || "all"}
              onChange={(value) =>
                update("role_code", value === "all" ? "" : value)
              }
              options={[
                { value: "all", label: "All roles" },
                { value: "AUTHENTICATED_USER", label: "User" },
                { value: "VOLUNTEER", label: "Volunteer" },
                { value: "CLUSTER_COORDINATOR", label: "Cluster Coordinator" },
                {
                  value: "DZONGKHAG_COORDINATOR",
                  label: "Dzongkhag Coordinator",
                },
              ]}
            />
            <Choice
              label="Sort"
              value={`${filters.sort_by}:${filters.sort_order}`}
              onChange={(value) => {
                const [sort_by, sort_order] = value.split(":") as [
                  FeedbackFilters["sort_by"],
                  FeedbackFilters["sort_order"],
                ]
                setFilters((current) => ({
                  ...current,
                  sort_by,
                  sort_order,
                  page: 1,
                }))
              }}
              options={[
                { value: "submitted_at:desc", label: "Newest first" },
                { value: "submitted_at:asc", label: "Oldest first" },
                { value: "user_name:asc", label: "User name A–Z" },
                {
                  value: "overall_rating:desc",
                  label: "Highest rating",
                },
              ]}
            />
            {hasFilters && (
              <Button
                variant="outline"
                onClick={() => {
                  setSearch("")
                  setFilters(initialFilters)
                }}
              >
                <RotateCcw className="size-4" /> Clear filters
              </Button>
            )}
          </div>

          {submissions.isPending ? (
            <div className="overflow-hidden rounded-lg border bg-card">
              <Skeleton className="h-72 w-full" />
            </div>
          ) : submissions.isError ? (
            <div role="alert" className="rounded-lg border bg-card p-5">
              <p className="text-sm text-destructive">
                {submissions.error.message}
              </p>
              <Button
                variant="outline"
                className="mt-3"
                onClick={() => void submissions.refetch()}
              >
                Retry
              </Button>
            </div>
          ) : submissions.data.data.length ? (
            <div className="min-w-0 overflow-hidden rounded-lg border bg-card">
              <div className="overflow-x-auto">
                <Table className="min-w-[720px]">
                  <TableHeader>
                    <TableRow>
                      <TableHead>User</TableHead>
                      <TableHead>Role</TableHead>
                      <TableHead>Overall rating</TableHead>
                      <TableHead>Submitted</TableHead>
                      <TableHead className="text-right">Action</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {submissions.data.data.map((row) => (
                      <TableRow key={row.id}>
                        <TableCell className="font-medium">
                          {row.user_name}
                        </TableCell>
                        <TableCell>{row.role_label}</TableCell>
                        <TableCell>
                          {row.overall_rating
                            ? `${row.overall_rating} / 5`
                            : "—"}
                        </TableCell>
                        <TableCell>{formatDate(row.submitted_at)}</TableCell>
                        <TableCell className="text-right">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setSelectedId(row.id)}
                          >
                            <Eye className="size-4" /> View response
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
              <DataTablePagination
                page={submissions.data.meta.page}
                pageSize={submissions.data.meta.page_size}
                totalItems={submissions.data.meta.total_items}
                onPageChange={(page) => update("page", page)}
              />
            </div>
          ) : (
            <EmptyState
              icon={MessageSquareText}
              title={
                hasFilters
                  ? "No matching submissions"
                  : "No feedback submissions yet"
              }
              description={
                hasFilters
                  ? "Try a different search or clear your filters."
                  : "Completed feedback forms will appear here."
              }
              action={
                hasFilters ? (
                  <Button
                    variant="outline"
                    onClick={() => {
                      setSearch("")
                      setFilters(initialFilters)
                    }}
                  >
                    Clear filters
                  </Button>
                ) : undefined
              }
            />
          )}
        </TabsContent>
      </Tabs>

      <SubmissionDetails id={selectedId} onClose={() => setSelectedId(null)} />
    </main>
  )
}
