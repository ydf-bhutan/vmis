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
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import { DescriptionEditor } from "@/components/description-editor"
import { TabsContent } from "@/components/ui/tabs"
import { Download, FileImage, FileText, Upload } from "lucide-react"
import { richTextToPlainText } from "@/lib/description"
export function EventReportTab({
  context,
}: {
  context: EventDetailsTabsContext
}) {
  const {
    formatDate,
    access,
    reportAvailable,
    reportQuery,
    canSubmitReport,
    reportSummaryValue,
    reportResultsValue,
    reportSummaryError,
    reportResultsError,
    reportError,
    setReportSummary,
    setReportResults,
    setReportSummaryError,
    setReportResultsError,
    setReportError,
    evidenceFiles,
    setEvidenceFiles,
    submitReport,
    reportPending,
    validateReportImage,
    downloadReportAttachment,
    downloadingReportFileId,
  } = context
  return (
    <TabsContent value="report" className="space-y-5">
      {reportAvailable ? (
        <Card id="event-report" className="scroll-mt-6">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FileText className="size-4" />
              Event report
            </CardTitle>
            <CardDescription>
              Record what happened, the results achieved, and any challenges.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {reportQuery.isPending ? (
              <Skeleton className="h-56 w-full" />
            ) : reportQuery.isError ? (
              <div role="alert" className="space-y-3">
                <p className="text-sm text-destructive">
                  Could not load the event report. {reportQuery.error.message}
                </p>
                <Button
                  variant="outline"
                  onClick={() => void reportQuery.refetch()}
                >
                  Retry
                </Button>
              </div>
            ) : (
              <>
                {reportQuery.data && (
                  <div className="mb-5 rounded-lg border bg-muted/30 p-4">
                    <p className="text-sm text-muted-foreground">
                      Last submitted {formatDate(reportQuery.data.submitted_at)}
                    </p>
                    {reportQuery.data.attachments.length > 0 && (
                      <ul className="mt-3 space-y-2">
                        {reportQuery.data.attachments.map((file) => (
                          <li
                            key={file.id}
                            className="flex flex-wrap items-center justify-between gap-3 rounded-md border bg-background p-3 text-sm"
                          >
                            <span className="flex items-center gap-2">
                              <FileImage className="size-4 text-muted-foreground" />
                              {file.original_filename}
                            </span>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              disabled={downloadingReportFileId === file.id}
                              onClick={() =>
                                void downloadReportAttachment(file.id)
                              }
                              className="gap-2"
                            >
                              <Download className="size-4" />
                              {downloadingReportFileId === file.id
                                ? "Preparing…"
                                : "Download"}
                            </Button>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
                {canSubmitReport ? (
                  <form onSubmit={submitReport} className="space-y-5">
                    <div className="space-y-2">
                      <Label
                        id="event-report-summary-label"
                        htmlFor="event-report-summary"
                      >
                        Event Summary{" "}
                        <span className="text-destructive">*</span>
                      </Label>
                      <DescriptionEditor
                        id="event-report-summary"
                        labelId="event-report-summary-label"
                        errorId="event-report-summary-error"
                        initialHtml={reportSummaryValue}
                        invalid={Boolean(reportSummaryError)}
                        required
                        placeholder="Briefly describe what happened during the event."
                        onChange={(html) => {
                          setReportSummary(html)
                          setReportSummaryError("")
                        }}
                      />
                      {reportSummaryError && (
                        <p
                          id="event-report-summary-error"
                          role="alert"
                          className="text-sm text-destructive"
                        >
                          {reportSummaryError}
                        </p>
                      )}
                      <p className="text-right text-xs text-muted-foreground">
                        {richTextToPlainText(
                          reportSummaryValue
                        ).length.toLocaleString()}
                        /10,000 characters
                      </p>
                    </div>
                    <div className="space-y-2">
                      <Label
                        id="event-report-results-label"
                        htmlFor="event-report-results"
                      >
                        Results &amp; Challenges{" "}
                        <span className="text-destructive">*</span>
                      </Label>
                      <DescriptionEditor
                        id="event-report-results"
                        labelId="event-report-results-label"
                        errorId="event-report-results-error"
                        initialHtml={reportResultsValue}
                        invalid={Boolean(reportResultsError)}
                        required
                        placeholder="Describe the results achieved, challenges encountered, and lessons learned."
                        onChange={(html) => {
                          setReportResults(html)
                          setReportResultsError("")
                        }}
                      />
                      {reportResultsError && (
                        <p
                          id="event-report-results-error"
                          role="alert"
                          className="text-sm text-destructive"
                        >
                          {reportResultsError}
                        </p>
                      )}
                      <p className="text-right text-xs text-muted-foreground">
                        {richTextToPlainText(
                          reportResultsValue
                        ).length.toLocaleString()}
                        /10,000 characters
                      </p>
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="event-report-evidence">
                        Evidence / Supporting Documents
                      </Label>
                      <div className="rounded-xl border border-dashed bg-muted/10 p-5 text-center sm:p-7">
                        <Upload className="mx-auto mb-3 size-6 text-muted-foreground" />
                        <p className="text-sm">
                          <span className="font-medium text-primary">
                            Upload image files
                          </span>{" "}
                          or choose files below
                        </p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          PNG or JPEG, up to 5 MB each, 10 images maximum
                        </p>
                        <Input
                          id="event-report-evidence"
                          type="file"
                          accept="image/png,image/jpeg,.png,.jpg,.jpeg"
                          multiple
                          disabled={
                            reportPending || !access.can("files.upload")
                          }
                          className="mx-auto mt-4 max-w-sm bg-card"
                          onChange={(change) => {
                            const selected = Array.from(
                              change.target.files ?? []
                            )
                            const errors = selected
                              .map(validateReportImage)
                              .filter(Boolean)
                            if (errors.length) {
                              setReportError(
                                errors[0] ?? "Choose a PNG or JPEG image."
                              )
                              change.target.value = ""
                              return
                            }
                            setReportError("")
                            const currentCount =
                              reportQuery.data?.attachments.length ?? 0
                            if (
                              currentCount +
                                evidenceFiles.length +
                                selected.length >
                              10
                            ) {
                              setReportError("Attach no more than 10 images.")
                              change.target.value = ""
                              return
                            }
                            setEvidenceFiles((current) => [
                              ...current,
                              ...selected,
                            ])
                            change.target.value = ""
                          }}
                        />
                      </div>
                      {!access.can("files.upload") && (
                        <p className="text-xs text-muted-foreground">
                          File upload permission is required to attach evidence.
                        </p>
                      )}
                      {evidenceFiles.length > 0 && (
                        <ul className="space-y-2">
                          {evidenceFiles.map((file, index) => (
                            <li
                              key={`${file.name}-${file.lastModified}-${index}`}
                              className="flex items-center justify-between gap-3 rounded-md border px-3 py-2 text-sm"
                            >
                              <span className="truncate">{file.name}</span>
                              <Button
                                type="button"
                                variant="ghost"
                                size="sm"
                                disabled={reportPending}
                                onClick={() =>
                                  setEvidenceFiles((current) =>
                                    current.filter((_, item) => item !== index)
                                  )
                                }
                              >
                                Remove
                              </Button>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                    {reportError && (
                      <p role="alert" className="text-sm text-destructive">
                        {reportError}
                      </p>
                    )}
                    <div className="flex justify-end border-t pt-4">
                      <Button
                        type="submit"
                        disabled={reportPending}
                        className="gap-2"
                      >
                        {reportPending
                          ? "Submitting…"
                          : reportQuery.data
                            ? "Update report"
                            : "Submit report"}
                      </Button>
                    </div>
                  </form>
                ) : reportQuery.data ? (
                  <div className="space-y-5">
                    <div className="space-y-2">
                      <h3 className="font-medium">Event Summary</h3>
                      <div
                        className="text-sm break-words whitespace-pre-wrap [&_a]:text-primary [&_a]:underline [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
                        dangerouslySetInnerHTML={{
                          __html: reportQuery.data.event_summary,
                        }}
                      />
                    </div>
                    <div className="space-y-2">
                      <h3 className="font-medium">Results &amp; Challenges</h3>
                      <div
                        className="text-sm break-words whitespace-pre-wrap [&_a]:text-primary [&_a]:underline [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
                        dangerouslySetInnerHTML={{
                          __html: reportQuery.data.results_challenges,
                        }}
                      />
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    The event organizer can submit the report after completing
                    the event.
                  </p>
                )}
              </>
            )}
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Event report</CardTitle>
            <CardDescription>
              Reports become available after the event is completed.
            </CardDescription>
          </CardHeader>
        </Card>
      )}
    </TabsContent>
  )
}
