"use client"
import {
  BulkSelectionCell,
  BulkSelectionHead,
  CatalogBulkActions,
  CatalogBulkProvider,
} from "@/features/catalog-management/components/catalog-bulk-actions"

import { ListToolbar } from "@/components/list-toolbar"
import { SearchField } from "@/components/search-field"
import { useEffect, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { Plus } from "lucide-react"
import { ListEmptyState } from "@/components/empty-state"
import { Button } from "@/components/ui/button"
import { UnsavedChangesGuard } from "@/components/unsaved-changes-guard"
import { confirmLeave } from "@/lib/leave-guard"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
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
import type {
  ReportFilters,
  SystemReportInput,
  SystemReportListItem,
} from "../types"
import {
  deleteSystemReport,
  exportSystemReportDocx,
  exportSystemReportXlsx,
  recordPdfExport,
  getSystemReport,
  getSystemReports,
  saveSystemReport,
} from "../api"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

export function SystemReportsSection({ filters }: { filters: ReportFilters }) {
  const client = useQueryClient()
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState("")
  const [title, setTitle] = useState("")
  const [conclusions, setConclusions] = useState("")
  const [period, setPeriod] = useState<ReportFilters["period"]>(filters.period)
  const [dateFrom, setDateFrom] = useState(filters.date_from)
  const [dateTo, setDateTo] = useState(filters.date_to)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [loadedId, setLoadedId] = useState<string | null>(null)
  const [deleting, setDeleting] = useState<SystemReportListItem | null>(null)
  const reports = useQuery({
    queryKey: [
      "reports",
      "system",
      page,
      search,
      filters.date_from,
      filters.date_to,
    ],
    queryFn: ({ signal }) =>
      getSystemReports(page, 10, search, filters, signal),
  })
  const selected = useQuery({
    queryKey: ["reports", "system-detail", editingId],
    queryFn: ({ signal }) => getSystemReport(editingId!, signal),
    enabled: Boolean(editingId),
  })
  const lastPage = Math.max(1, reports.data?.meta.total_pages ?? 1)
  if (reports.isSuccess && !reports.isPlaceholderData && page > lastPage)
    setPage(lastPage)
  useEffect(() => {
    if (selected.data && selected.data.id !== loadedId) {
      // Hydrate the asynchronous detail query into the active editor draft.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setTitle(selected.data.title)
      setConclusions(selected.data.conclusions)
      setPeriod(selected.data.period as ReportFilters["period"])
      setDateFrom(selected.data.date_from)
      setDateTo(selected.data.date_to)
      setLoadedId(selected.data.id)
    }
  }, [loadedId, selected.data])
  const save = useMutation({
    mutationFn: (input: SystemReportInput) =>
      saveSystemReport(input, editingId ?? undefined),
    onSuccess: async () => {
      toast.success(
        editingId
          ? "System report updated."
          : "System report generated and saved."
      )
      setEditingId(null)
      setLoadedId(null)
      setTitle("")
      setConclusions("")
      setPeriod(filters.period)
      setDateFrom(filters.date_from)
      setDateTo(filters.date_to)
      await client.invalidateQueries({ queryKey: ["reports", "system"] })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not save the system report."
      ),
  })
  const remove = useMutation({
    mutationFn: (id: string) => deleteSystemReport(id),
    onSuccess: async () => {
      setDeleting(null)
      if (editingId === deleting?.id) {
        setEditingId(null)
        setLoadedId(null)
        setTitle("")
        setConclusions("")
        setPeriod(filters.period)
        setDateFrom(filters.date_from)
        setDateTo(filters.date_to)
      }
      toast.success("System report deleted.")
      await client.invalidateQueries({ queryKey: ["reports", "system"] })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not delete the system report."
      ),
  })

  async function downloadExcel(report: SystemReportListItem) {
    try {
      const blob = await exportSystemReportXlsx(report.id)
      download(blob, `vmis-system-report-${report.id}.xlsx`)
    } catch {
      toast.error("The Excel report could not be downloaded.")
    }
  }

  async function downloadDocx(report: SystemReportListItem) {
    try {
      const blob = await exportSystemReportDocx(report.id)
      download(blob, `vmis-system-report-${report.id}.docx`)
    } catch {
      toast.error("The Word report could not be downloaded.")
    }
  }

  async function downloadPdf(item: SystemReportListItem) {
    try {
      const report = await getSystemReport(item.id)
      await recordPdfExport({ kind: "system", report_id: item.id })
      const { jsPDF } = await import("jspdf")
      const document = new jsPDF({ orientation: "landscape" })
      let y = 16
      const write = (value: string, size = 9) => {
        document.setFontSize(size)
        const lines = document.splitTextToSize(value, 265)
        if (y + lines.length * 4 > 195) {
          document.addPage("a4", "landscape")
          y = 14
        }
        document.text(lines, 14, y)
        y += lines.length * 4 + 3
      }
      write(report.title, 16)
      write(`${report.date_from} to ${report.date_to} (${report.period})`)
      write(`Generated ${new Date(report.generated_at).toLocaleString()}`)
      write("Conclusions and analysis", 11)
      write(report.conclusions)
      write("System summary", 11)
      report.snapshot.metrics.forEach((metric) =>
        write(`${metric.label}: ${metric.value}`)
      )
      write("Dzongkhag comparisons", 11)
      report.snapshot.top_dzongkhags.forEach((row) =>
        write(`${row.label}: ${row.value}`)
      )
      write("Verified skills and achievements", 11)
      report.snapshot.verified_achievements.forEach((row) =>
        write(`${row.label}: ${row.value}`)
      )
      report.snapshot.verified_achievement_trends.forEach((row) =>
        write(
          `${row.period}: ${row.skills} skills; ${row.achievements} achievements`
        )
      )
      write("Activity trends", 11)
      report.snapshot.trends.forEach((row) =>
        write(
          `${row.period}: ${row.events} events; ${row.registrations} registrations`
        )
      )
      document.save(`vmis-system-report-${item.id}.pdf`)
    } catch {
      toast.error("The PDF report could not be created.")
    }
  }

  const unsaved = editingId
    ? loadedId === editingId &&
      selected.data?.id === editingId &&
      (title !== selected.data.title ||
        conclusions !== selected.data.conclusions ||
        period !== selected.data.period ||
        dateFrom !== selected.data.date_from ||
        dateTo !== selected.data.date_to)
    : Boolean(title || conclusions)

  function edit(report: SystemReportListItem) {
    const open = () => {
      setTitle("")
      setConclusions("")
      setLoadedId(null)
      setEditingId(report.id)
    }
    if (unsaved) confirmLeave(open)
    else open()
  }

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    save.mutate({
      title,
      period: editingId ? period : filters.period,
      date_from: editingId ? dateFrom : filters.date_from,
      date_to: editingId ? dateTo : filters.date_to,
      conclusions,
    })
  }

  const content = (
    <div className="space-y-5">
      <UnsavedChangesGuard when={unsaved && !save.isPending} />
      <Card>
        <CardHeader>
          <CardTitle>
            {editingId ? "Edit system report" : "Generate a system report"}
          </CardTitle>
          <p className="text-sm text-muted-foreground">
            Generate an Administrator report from the selected period’s VMIS
            records, add analysis, and save it for later review or export.
          </p>
        </CardHeader>
        <CardContent>
          {editingId && selected.isPending ? (
            <Skeleton className="h-56" />
          ) : (
            <form className="space-y-4" onSubmit={submit}>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="grid gap-2">
                  <Label htmlFor="system-report-title">Report title</Label>
                  <Input
                    id="system-report-title"
                    value={title}
                    maxLength={200}
                    required
                    onChange={(event) => setTitle(event.target.value)}
                    placeholder="e.g. Y-VIA annual activity report"
                  />
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="system-report-period">Period type</Label>
                  <Select
                    value={editingId ? period : filters.period}
                    disabled={!editingId}
                    onValueChange={(value) =>
                      value && setPeriod(value as ReportFilters["period"])
                    }
                  >
                    <SelectTrigger id="system-report-period">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {(["daily", "weekly", "monthly", "yearly"] as const).map(
                        (value) => (
                          <SelectItem key={value} value={value}>
                            {value[0].toUpperCase() + value.slice(1)}
                          </SelectItem>
                        )
                      )}
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="grid gap-2">
                  <Label htmlFor="system-report-from">From</Label>
                  <Input
                    id="system-report-from"
                    type="date"
                    value={editingId ? dateFrom : filters.date_from}
                    disabled={!editingId}
                    required
                    onChange={(event) => setDateFrom(event.target.value)}
                  />
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="system-report-to">To</Label>
                  <Input
                    id="system-report-to"
                    type="date"
                    value={editingId ? dateTo : filters.date_to}
                    disabled={!editingId}
                    required
                    onChange={(event) => setDateTo(event.target.value)}
                  />
                </div>
              </div>
              <div className="grid gap-2">
                <Label htmlFor="system-report-conclusions">
                  Conclusions and analysis
                </Label>
                <Textarea
                  id="system-report-conclusions"
                  value={conclusions}
                  maxLength={20000}
                  rows={5}
                  required
                  onChange={(event) => setConclusions(event.target.value)}
                  placeholder="Interpret the recorded trends, notable results, challenges, and recommended actions."
                />
              </div>
              <div className="flex flex-wrap justify-end gap-2">
                {editingId && (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      setEditingId(null)
                      setLoadedId(null)
                      setTitle("")
                      setConclusions("")
                      setPeriod(filters.period)
                      setDateFrom(filters.date_from)
                      setDateTo(filters.date_to)
                    }}
                  >
                    Cancel edit
                  </Button>
                )}
                <Button
                  type="submit"
                  disabled={
                    save.isPending || (editingId !== null && selected.isPending)
                  }
                >
                  <Plus aria-hidden="true" className="size-4" />
                  {save.isPending
                    ? "Saving…"
                    : editingId
                      ? "Save changes"
                      : "Generate and save"}
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Saved system reports</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <ListToolbar
            onRefresh={() => void reports.refetch()}
            refreshing={reports.isFetching}
            secondaryActions={<CatalogBulkActions />}
            primaryControl={
              <SearchField
                label="Search saved system reports"
                placeholder="Search reports"
                value={search}
                onChange={(next) => {
                  setPage(1)
                  setSearch(next)
                }}
              />
            }
          />
          {reports.isPending ? (
            <Skeleton className="h-56" />
          ) : reports.isError ? (
            <ListEmptyState
              title="Could not load system reports"
              description="Try again to load saved reports."
              filtered={false}
              onReset={() => void reports.refetch()}
              createAction={
                <Button
                  variant="outline"
                  onClick={() => void reports.refetch()}
                >
                  Try again
                </Button>
              }
            />
          ) : reports.data.data.length ? (
            <div className="space-y-3">
              <TableFrame className="bg-transparent">
                <Table responsive>
                  <TableHeader>
                    <TableRow>
                      <BulkSelectionHead />
                      <TableHead>Report</TableHead>
                      <TableHead>Period</TableHead>
                      <TableHead>Updated</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {reports.data.data.map((report) => (
                      <TableRow key={report.id}>
                        <BulkSelectionCell id={report.id} name={report.title} />
                        <TableCell mobile="title">
                          <p className="font-medium">{report.title}</p>
                          <p className="mt-1 line-clamp-2 max-w-xl text-xs text-muted-foreground">
                            {report.conclusions}
                          </p>
                        </TableCell>
                        <TableCell mobileLabel="Period">
                          {report.date_from} – {report.date_to}
                        </TableCell>
                        <TableCell mobileLabel="Updated">
                          {new Date(report.updated_at).toLocaleDateString()}
                        </TableCell>
                        <TableCell mobile="wide">
                          <div className="flex justify-end">
                            <DropdownMenu>
                              <DropdownMenuTrigger
                                render={
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    aria-label={`Actions for ${report.title}`}
                                  />
                                }
                              >
                                Actions
                              </DropdownMenuTrigger>
                              <DropdownMenuContent align="end">
                                <DropdownMenuItem onClick={() => edit(report)}>
                                  Edit
                                </DropdownMenuItem>
                                <DropdownMenuItem
                                  onClick={() => void downloadPdf(report)}
                                >
                                  Download PDF
                                </DropdownMenuItem>
                                <DropdownMenuItem
                                  onClick={() => void downloadExcel(report)}
                                >
                                  Download Excel
                                </DropdownMenuItem>
                                <DropdownMenuItem
                                  onClick={() => void downloadDocx(report)}
                                >
                                  Download Word
                                </DropdownMenuItem>
                                <DropdownMenuItem
                                  onClick={() => setDeleting(report)}
                                >
                                  Delete
                                </DropdownMenuItem>
                              </DropdownMenuContent>
                            </DropdownMenu>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableFrame>
              <DataTablePagination
                page={reports.data.meta.page}
                pageSize={reports.data.meta.page_size}
                totalItems={reports.data.meta.total_items}
                onPageChange={setPage}
              />
            </div>
          ) : (
            <ListEmptyState
              title="No saved system reports"
              description={
                search
                  ? "No reports match your search."
                  : "Generate a report from the selected period to save its data and analysis."
              }
              filtered={Boolean(search)}
              onReset={() => setSearch("")}
            />
          )}
        </CardContent>
      </Card>

      <AlertDialog
        open={Boolean(deleting)}
        onOpenChange={(open) => !open && setDeleting(null)}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Delete this system report?</AlertDialogTitle>
            <AlertDialogDescription>
              This permanently removes the saved report and its generated
              snapshot.
            </AlertDialogDescription>
            <div className="flex justify-end gap-2">
              <AlertDialogCancel render={<Button variant="outline" />}>
                Cancel
              </AlertDialogCancel>
              <Button
                disabled={remove.isPending}
                onClick={() => deleting && remove.mutate(deleting.id)}
              >
                Delete report
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </div>
  )
  return (
    <CatalogBulkProvider
      records={(reports.data?.data ?? [])
        .filter((row) => row.id !== editingId)
        .map(({ id, title }) => ({ id, name: title }))}
      scope={JSON.stringify([page, search, filters])}
      onDelete={deleteSystemReport}
      disabled={save.isPending || remove.isPending || Boolean(deleting)}
      onComplete={() =>
        client.invalidateQueries({ queryKey: ["reports", "system"] })
      }
    >
      {content}
    </CatalogBulkProvider>
  )
}

function download(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement("a")
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}
