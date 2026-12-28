"use client"

import type { EventDetailsTabsContext } from "./event-details-tabs-context"
import { useState } from "react"
import { useReportReturn } from "@/features/events/hooks/use-report-return"
import {
  Accordion,
  AccordionItem,
  AccordionTrigger,
  AccordionContent,
} from "@/components/ui/accordion"
import { Person } from "@/features/management/components/workflow-ui"
import { Button } from "@/components/ui/button"
import { StepProgress } from "@/components/step-progress"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { StatusBadge } from "@/components/ui/status-badge"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { DescriptionEditor } from "@/components/description-editor"
import { TabsContent } from "@/components/ui/tabs"
import {
  ArrowLeft,
  ArrowRight,
  Download,
  FileImage,
  FileText,
  Pencil,
  Send,
  Upload,
} from "lucide-react"
import {
  cleanDescription,
  countWords,
  richTextToPlainText,
} from "@/lib/description"
import { EVENT_REPORT_WORD_LIMIT } from "@/features/events/lib/event-rich-text-limits"

// Scope 90% of the theme type scale to the report accordions only.
const reportTypeScale =
  "[--text-xs:0.675rem] [--text-sm:0.7875rem] [--text-base:0.9rem] [--text-lg:1.0125rem] [--text-xl:1.125rem] [--text-2xl:1.35rem]"

const activityLabels = {
  submit: "Submitted",
  resubmit: "Resubmitted",
  return: "Returned for corrections",
}

const activityFields = [
  {
    key: "activity_partners",
    label: "Partners / stakeholders",
    placeholder:
      "List Organizations / Institutions or stakeholders who supported the activity.",
  },
  {
    key: "activity_key_outcomes",
    label: "Activity key outcomes",
    description:
      "Focus on results from specific activities, such as participants reached, skills gained, or items completed.",
    placeholder: "Describe the results achieved through the activities.",
  },
] as const

const initiativeFields = [
  {
    key: "initiative_name",
    label: "Initiative name",
    description: "Name the new initiative introduced during the event.",
    placeholder: "Name of the initiative",
  },
  {
    key: "initiative_objective",
    label: "Objective",
    description: "Explain what the initiative was intended to achieve.",
    placeholder: "What was the initiative intended to achieve?",
  },
  {
    key: "initiative_outcome",
    label: "Outcome",
    description: "Describe the changes or results the initiative achieved.",
    placeholder: "Knowledge, skills, and learning outcomes",
  },
  {
    key: "initiative_value_addition",
    label: "Value added",
    description:
      "Explain how the initiative benefited participants or the programme.",
    placeholder: "How did it add value to the programme?",
  },
  {
    key: "initiative_ydf_alignment",
    label: "YDF alignment",
    description:
      "Describe how the initiative supports YDF's mission, vision, or focus areas.",
    placeholder: "How does it align with YDF's mission, vision, or core focus?",
  },
] as const

const otherReportFields = [
  {
    key: "challenges_risks",
    label: "Challenges & risks",
    description:
      "Note the main difficulties or risks and how they were handled.",
    placeholder: "Describe challenges, risks, and how they were addressed.",
  },
  {
    key: "opportunities",
    label: "Opportunities",
    description: "Record opportunities for follow-up or future work.",
    placeholder: "Describe opportunities identified during the event.",
  },
  {
    key: "upcoming_plans",
    label: "Upcoming plans",
    description: "List the next steps planned after the event.",
    placeholder: "Describe the next steps or plans following this event.",
  },
  {
    key: "testimonials",
    label: "Testimonials or case studies",
    description:
      "Add a short participant or partner account of the event's impact.",
    placeholder: "Add a short testimonial or case study, if available.",
  },
  {
    key: "media_links",
    label: "Media coverage / links",
    description: "Add links to articles, posts, or other event coverage.",
    placeholder: "Add media coverage links, if available.",
  },
] as const

const changeLabels = new Map<string, string>([
  ["event_summary", "Overview"],
  ["results_challenges", "Key achievements"],
  ["initiative_status", "Initiative status"],
  ["funds_raised", "Funds raised"],
  ["funds_received", "Funds received"],
  ["expenditure", "Expenditure"],
  ["attachments", "Supporting files"],
  ...[...activityFields, ...initiativeFields, ...otherReportFields].map(
    ({ key, label }) => [key, label] as const
  ),
])

const reportSteps = [
  {
    title: "Overview & activities",
    description: "Describe the event and what took place.",
  },
  {
    title: "Achievements & initiatives",
    description: "Record key outcomes and any new initiatives.",
  },
  {
    title: "Challenges & budget",
    description: "Capture lessons learned, finances, and next steps.",
  },
  {
    title: "Evidence & review",
    description: "Add supporting materials and submit your report.",
  },
]
export function EventReportTab({
  context,
}: {
  context: EventDetailsTabsContext
}) {
  const [reportStep, setReportStep] = useState(0)
  const [revision, setRevision] = useState<
    import("@/features/events/api/events-api").ReportRevision | null
  >(null)
  const [cancelOpen, setCancelOpen] = useState(false)
  const [preview, setPreview] = useState(false)
  const [deleteDraftOpen, setDeleteDraftOpen] = useState(false)
  const {
    event,
    formatDate,
    access,
    reportAvailable,
    reportQuery,
    canSubmitReport,
    canManageReport,
    reviseReport,
    revisionPending,
    reportSummaryValue,
    reportResultsValue,
    reportAdditionalFields,
    setReportAdditionalFields,
    reportInitiativeStatus,
    setReportInitiativeStatus,
    reportBudget,
    setReportBudget,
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
    saveReportDraft,
    deleteReportDraft,
    reportDeletePending,
    reportPending,
    validateReportImage,
    downloadReportAttachment,
    downloadingReportFileId,
    downloadReportDocument,
    reportExportPending,
  } = context
  const report = reportQuery.data
  const { openReturn, returnDialog } = useReportReturn(reportQuery.refetch)
  const editing = canSubmitReport && !(preview && report)
  const history = report?.activity ?? []
  const richText = (value?: string | null) =>
    value ? (
      <div
        className="break-words whitespace-pre-wrap [&_a]:text-primary [&_a]:underline [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
        dangerouslySetInnerHTML={{ __html: cleanDescription(value).html }}
      />
    ) : (
      <span className="text-muted-foreground">Not reported</span>
    )
  const changeValue = (field: string, value: string) => {
    if (!value) return <span className="text-muted-foreground">Empty</span>
    if (field === "initiative_status") {
      return value.charAt(0).toUpperCase() + value.slice(1).toLowerCase()
    }
    if (field === "attachments")
      return <span className="whitespace-pre-wrap">{value}</span>
    return richText(value)
  }
  const revisionAction = canManageReport
    ? reportQuery.data?.revision_action
    : null
  const errorSignature = `${reportSummaryError ?? ""}|${reportResultsError ?? ""}|${reportError ?? ""}`
  const [previousErrors, setPreviousErrors] = useState(errorSignature)
  if (previousErrors !== errorSignature) {
    setPreviousErrors(errorSignature)
    if (reportSummaryError) setReportStep(0)
    else if (reportResultsError) setReportStep(1)
    else if (reportError) {
      const message = reportError.toLowerCase()
      setReportStep(
        message.includes("activity")
          ? 0
          : message.includes("initiative")
            ? 1
            : /challenge|opportunit|upcoming/.test(message)
              ? 2
              : 3
      )
    }
  }
  const getFieldValue = (key: string) =>
    richTextToPlainText(
      reportAdditionalFields[key] ??
        (reportQuery.data?.[
          key as keyof NonNullable<typeof reportQuery.data>
        ] as string | undefined) ??
        ""
    )
  const getRawFieldValue = (key: string) =>
    reportAdditionalFields[key] ??
    (reportQuery.data?.[key as keyof NonNullable<typeof reportQuery.data>] as
      string | undefined) ??
    ""
  const renderRichTextField = (field: {
    key: string
    label: string
    placeholder: string
    description?: string
  }) => (
    <div key={field.key} className="space-y-2">
      <Label id={`event-report-${field.key}-label`}>{field.label}</Label>
      {field.description && (
        <p className="text-sm text-muted-foreground">{field.description}</p>
      )}
      <DescriptionEditor
        id={`event-report-${field.key}`}
        labelId={`event-report-${field.key}-label`}
        errorId={`event-report-${field.key}-error`}
        initialHtml={getRawFieldValue(field.key)}
        placeholder={field.placeholder}
        invalid={false}
        required={false}
        onChange={(html) =>
          setReportAdditionalFields((current) => ({
            ...current,
            [field.key]: html,
          }))
        }
      />
      <p className="text-right text-xs text-muted-foreground">
        {countWords(getFieldValue(field.key)).toLocaleString()}/
        {EVENT_REPORT_WORD_LIMIT.toLocaleString()} words
      </p>
    </div>
  )
  const renderTextareaField = (field: {
    key: string
    label: string
    placeholder: string
    description?: string
  }) => (
    <div key={field.key} className="space-y-2">
      <Label id={`event-report-${field.key}-label`}>{field.label}</Label>
      {field.description && (
        <p className="text-sm text-muted-foreground">{field.description}</p>
      )}
      <DescriptionEditor
        id={`event-report-${field.key}`}
        labelId={`event-report-${field.key}-label`}
        errorId={`event-report-${field.key}-error`}
        initialHtml={getRawFieldValue(field.key)}
        placeholder={field.placeholder}
        invalid={false}
        required={false}
        onChange={(html) =>
          setReportAdditionalFields((current) => ({
            ...current,
            [field.key]: html,
          }))
        }
      />
      <p className="text-right text-xs text-muted-foreground">
        {countWords(getFieldValue(field.key)).toLocaleString()}/
        {EVENT_REPORT_WORD_LIMIT.toLocaleString()} words
      </p>
    </div>
  )
  const navigateToStep = (targetStep: number) => {
    if (targetStep > 0 && !richTextToPlainText(reportSummaryValue).trim()) {
      setReportSummaryError("Describe the event overview.")
      setReportStep(0)
      return
    }
    if (targetStep > 1 && !richTextToPlainText(reportResultsValue).trim()) {
      setReportResultsError(
        "Describe at least one key achievement from the event."
      )
      setReportStep(1)
      return
    }
    setReportStep(targetStep)
  }
  const genderBreakdown = [
    {
      label: "Female",
      value: event.present_female_count ?? 0,
      color: "var(--chart-1)",
    },
    {
      label: "Male",
      value: event.present_male_count ?? 0,
      color: "var(--chart-2)",
    },
    {
      label: "Other",
      value: event.present_other_count ?? 0,
      color: "var(--chart-3)",
    },
    {
      label: "Not specified",
      value: event.present_unspecified_gender_count ?? 0,
      color: "var(--chart-4)",
    },
  ]
  const genderTotal = genderBreakdown.reduce((sum, item) => sum + item.value, 0)
  let genderProgress = 0
  const genderSlices = genderBreakdown
    .filter((item) => item.value > 0)
    .map((item) => {
      const start = genderProgress
      genderProgress += (item.value / genderTotal) * 100
      return `${item.color} ${start}% ${genderProgress}%`
    })
  const genderChartBackground = genderTotal
    ? `conic-gradient(${genderSlices.join(", ")})`
    : "var(--muted)"
  return (
    <TabsContent value="report" className="space-y-5">
      <>
        <Card>
          <CardHeader>
            <CardTitle>Confirmed participants by gender</CardTitle>
            <CardDescription>
              Volunteers marked Present with attendance confirmed.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="grid gap-3 sm:grid-cols-3">
              {[
                {
                  label: "Registered volunteers",
                  value: event.registered_count,
                  description: "Active registrations",
                },
                {
                  label: "Confirmed present",
                  value: event.participated_count,
                  description: "Included in this report",
                },
                {
                  label: "Needs review",
                  value: event.attendance_review_count,
                  description: "Excluded until confirmed",
                },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="rounded-lg border bg-muted/20 p-3"
                >
                  <p className="text-sm text-muted-foreground">{stat.label}</p>
                  <p className="mt-1 text-2xl font-semibold tabular-nums">
                    {stat.value}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {stat.description}
                  </p>
                </div>
              ))}
            </div>
            <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
              <div
                role="img"
                aria-label={`Confirmed participant gender breakdown: ${genderBreakdown
                  .map((item) => `${item.label} ${item.value}`)
                  .join(", ")}`}
                className="relative size-32 shrink-0 self-center rounded-full sm:self-auto"
                style={{ background: genderChartBackground }}
              >
                <div className="absolute inset-5 flex flex-col items-center justify-center rounded-full bg-card text-center">
                  <span className="text-2xl font-semibold">{genderTotal}</span>
                  <span className="text-xs text-muted-foreground">present</span>
                </div>
              </div>
              <div className="grid flex-1 grid-cols-1 gap-x-8 gap-y-3 sm:grid-cols-2">
                {genderBreakdown.map((item) => (
                  <div key={item.label} className="flex items-center gap-2">
                    <span
                      aria-hidden="true"
                      className="size-3 shrink-0 rounded-sm"
                      style={{ backgroundColor: item.color }}
                    />
                    <span className="text-sm text-muted-foreground">
                      {item.label}
                    </span>
                    <span className="ml-auto font-semibold">{item.value}</span>
                  </div>
                ))}
                <p className="text-xs text-muted-foreground sm:col-span-2">
                  “Not specified” includes participants who prefer not to say or
                  have no gender recorded.
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
        {reportAvailable ? (
          <>
            <Card id="event-report" className="scroll-mt-6">
              <CardHeader>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <CardTitle className="flex items-center gap-2">
                      <FileText className="size-4" />
                      Event report
                      {report && (
                        <StatusBadge>
                          {
                            {
                              DRAFT: "Draft",
                              RETURNED: "Returned",
                              SUBMITTED: "Submitted",
                              APPROVED: "Submitted",
                            }[report.status]
                          }
                        </StatusBadge>
                      )}
                    </CardTitle>
                    <CardDescription>
                      {editing
                        ? "Complete the event sections from the Y-VIA reporting template."
                        : "Y-VIA activity and outcome report"}
                    </CardDescription>
                  </div>
                  {reportQuery.data && (
                    <div className="flex flex-wrap gap-2">
                      {canSubmitReport && preview && (
                        <Button
                          type="button"
                          size="sm"
                          onClick={() => setPreview(false)}
                        >
                          <Pencil aria-hidden="true" /> Edit report
                        </Button>
                      )}
                      {revisionAction === "WITHDRAW" && (
                        <Button
                          type="button"
                          size="sm"
                          disabled={revisionPending}
                          loading={revisionPending}
                          onClick={() => {
                            if (reportQuery.data)
                              setRevision({
                                action: revisionAction,
                                submitted_at: reportQuery.data.submitted_at,
                              })
                          }}
                        >
                          <Pencil aria-hidden="true" />
                          Edit report
                        </Button>
                      )}
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        className="gap-2"
                        loading={reportExportPending}
                        disabled={reportExportPending}
                        title="Word document in the Y-VIA report template"
                        onClick={() => void downloadReportDocument()}
                      >
                        <FileText />
                        Download report
                      </Button>
                    </div>
                  )}
                </div>
              </CardHeader>
              <CardContent>
                {reportQuery.isPending ? (
                  <Skeleton className="h-56 w-full" />
                ) : reportQuery.isError ? (
                  <div role="alert" className="space-y-3">
                    <p className="text-sm text-destructive">
                      Could not load the event report.{" "}
                      {reportQuery.error.message}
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
                    {report?.can_return && (
                      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
                        <p className="text-sm text-muted-foreground">
                          This report is complete. Return it only if corrections
                          are needed.
                        </p>
                        <Button
                          variant="outline"
                          onClick={() =>
                            openReturn(
                              report.id,
                              report.submitted_at,
                              event.title
                            )
                          }
                        >
                          Return for changes
                        </Button>
                      </div>
                    )}
                    {returnDialog}
                    {report?.status === "RETURNED" && report.review_comment && (
                      <p className="mb-5 text-sm">
                        <span className="font-medium">Return reason: </span>
                        {report.review_comment}
                      </p>
                    )}
                    {editing ? (
                      <form onSubmit={submitReport} className="space-y-5 pb-6">
                        <StepProgress
                          label="Event report steps"
                          steps={reportSteps.map((item) => ({
                            label: item.title,
                          }))}
                          current={reportStep}
                          checkCompleted
                          showCurrentStep={false}
                          onSelect={(index) => {
                            if (index <= reportStep) {
                              setReportStep(index)
                              return
                            }
                            navigateToStep(index)
                          }}
                        />
                        <div className="rounded-lg border bg-card px-3 py-2.5">
                          <p className="text-sm font-medium">
                            {reportSteps[reportStep].title}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {reportSteps[reportStep].description}
                          </p>
                        </div>
                        <div hidden={reportStep !== 0} className="space-y-5">
                          <div className="space-y-2">
                            <Label
                              id="event-report-summary-label"
                              htmlFor="event-report-summary"
                            >
                              Overview{" "}
                              <span className="text-destructive">*</span>
                            </Label>
                            <DescriptionEditor
                              id="event-report-summary"
                              labelId="event-report-summary-label"
                              errorId="event-report-summary-error"
                              initialHtml={reportSummaryValue}
                              invalid={Boolean(reportSummaryError)}
                              required
                              placeholder="Briefly describe the event and its purpose."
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
                              {countWords(
                                richTextToPlainText(reportSummaryValue)
                              ).toLocaleString()}
                              /{EVENT_REPORT_WORD_LIMIT.toLocaleString()} words
                            </p>
                          </div>
                        </div>
                        <div hidden={reportStep !== 1} className="space-y-5">
                          <div className="space-y-2">
                            <Label
                              id="event-report-results-label"
                              htmlFor="event-report-results"
                            >
                              Key achievements{" "}
                              <span className="text-destructive">*</span>
                            </Label>
                            <p className="text-sm text-muted-foreground">
                              Summarize the event’s overall accomplishments and
                              impact across all activities.
                            </p>
                            <DescriptionEditor
                              id="event-report-results"
                              labelId="event-report-results-label"
                              errorId="event-report-results-error"
                              initialHtml={reportResultsValue}
                              invalid={Boolean(reportResultsError)}
                              required
                              placeholder="Summarize what the event accomplished overall."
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
                              {countWords(
                                richTextToPlainText(reportResultsValue)
                              ).toLocaleString()}
                              /{EVENT_REPORT_WORD_LIMIT.toLocaleString()} words
                            </p>
                          </div>
                        </div>
                        <div hidden={reportStep !== 0} className="space-y-5">
                          <section className="space-y-5 rounded-lg border p-4 sm:p-5">
                            <div className="space-y-1">
                              <h3 className="font-medium">
                                2. Activities conducted
                              </h3>
                              <p className="text-sm text-muted-foreground">
                                Event details are filled from VMIS. Add the
                                partners involved and the outcomes achieved.
                              </p>
                            </div>
                            <dl className="grid gap-x-8 gap-y-4 border-t pt-4 text-sm sm:grid-cols-2">
                              <div className="min-w-0 space-y-1">
                                <dt className="text-xs font-bold tracking-wide text-muted-foreground">
                                  Event title
                                </dt>
                                <dd className="font-medium break-words">
                                  {event.title}
                                </dd>
                              </div>
                              <div className="min-w-0 space-y-1">
                                <dt className="text-xs font-bold tracking-wide text-muted-foreground">
                                  Date and time
                                </dt>
                                <dd className="space-y-1.5">
                                  <div>
                                    <span className="mr-2 text-muted-foreground">
                                      Start
                                    </span>
                                    <span className="font-medium tabular-nums">
                                      {formatDate(event.start_at)}
                                    </span>
                                  </div>
                                  <div>
                                    <span className="mr-2 text-muted-foreground">
                                      End
                                    </span>
                                    <span className="font-medium tabular-nums">
                                      {formatDate(event.end_at)}
                                    </span>
                                  </div>
                                </dd>
                              </div>
                              <div className="min-w-0 space-y-1">
                                <dt className="text-xs font-bold tracking-wide text-muted-foreground">
                                  Location
                                </dt>
                                {event.venue_name ? (
                                  <dd
                                    className="font-medium break-words [&_li+li]:mt-1 [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
                                    dangerouslySetInnerHTML={{
                                      __html: event.venue_name,
                                    }}
                                  />
                                ) : (
                                  <dd className="font-medium">Not recorded</dd>
                                )}
                              </div>
                              <div className="space-y-1">
                                <dt className="text-xs font-bold tracking-wide text-muted-foreground">
                                  Confirmed attendance
                                </dt>
                                <dd className="space-y-2">
                                  <p className="font-semibold tabular-nums">
                                    {genderTotal}{" "}
                                    <span className="font-normal text-muted-foreground">
                                      total present
                                    </span>
                                  </p>
                                  <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
                                    {genderBreakdown.map((item) => (
                                      <div
                                        key={item.label}
                                        className="flex justify-start gap-2"
                                      >
                                        <dt className="text-muted-foreground">
                                          {item.label}
                                        </dt>
                                        <dd className="font-medium tabular-nums">
                                          {item.value}
                                        </dd>
                                      </div>
                                    ))}
                                  </dl>
                                </dd>
                              </div>
                            </dl>
                            <div className="space-y-5">
                              {activityFields.map(renderRichTextField)}
                            </div>
                          </section>
                        </div>
                        <div hidden={reportStep !== 1} className="space-y-5">
                          <section className="space-y-4 rounded-lg border p-4">
                            <div>
                              <h3 className="font-medium">
                                3. New initiatives introduced
                              </h3>
                              <p className="text-sm text-muted-foreground">
                                Optional; complete this section if the event
                                introduced an initiative.
                              </p>
                            </div>
                            <div className="grid gap-5 md:grid-cols-2">
                              {initiativeFields.map(renderTextareaField)}
                              <div className="space-y-2">
                                <Label htmlFor="event-report-initiative-status">
                                  Initiative status
                                </Label>
                                <p className="text-sm text-muted-foreground">
                                  Select the current stage of the initiative.
                                </p>
                                <Select
                                  value={
                                    reportInitiativeStatus || "UNSPECIFIED"
                                  }
                                  onValueChange={(value) =>
                                    setReportInitiativeStatus(
                                      value === "UNSPECIFIED"
                                        ? ""
                                        : (value as
                                            "PLANNED" | "ONGOING" | "COMPLETED")
                                    )
                                  }
                                  items={[
                                    {
                                      value: "UNSPECIFIED",
                                      label: "Not specified",
                                    },
                                    { value: "PLANNED", label: "Planned" },
                                    { value: "ONGOING", label: "Ongoing" },
                                    { value: "COMPLETED", label: "Completed" },
                                  ]}
                                >
                                  <SelectTrigger
                                    id="event-report-initiative-status"
                                    className="w-full bg-card"
                                  >
                                    <SelectValue />
                                  </SelectTrigger>
                                  <SelectContent>
                                    <SelectItem value="UNSPECIFIED">
                                      Not specified
                                    </SelectItem>
                                    <SelectItem value="PLANNED">
                                      Planned
                                    </SelectItem>
                                    <SelectItem value="ONGOING">
                                      Ongoing
                                    </SelectItem>
                                    <SelectItem value="COMPLETED">
                                      Completed
                                    </SelectItem>
                                  </SelectContent>
                                </Select>
                              </div>
                            </div>
                          </section>
                          <section className="space-y-4 rounded-lg border p-4">
                            <div>
                              <h3 className="font-medium">
                                4. Volunteer &amp; coordinator registration
                              </h3>
                              <p className="text-sm text-muted-foreground">
                                Volunteer counts come from this event’s
                                registration records.
                              </p>
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <div className="rounded-md bg-muted/40 p-3">
                                <p className="text-sm text-muted-foreground">
                                  Registered volunteers
                                </p>
                                <p className="text-xl font-semibold">
                                  {event.registered_count}
                                </p>
                              </div>
                              <div className="rounded-md bg-muted/40 p-3">
                                <p className="text-sm text-muted-foreground">
                                  Coordinator registrations
                                </p>
                                <p className="text-sm font-medium">
                                  Not tracked separately for events
                                </p>
                              </div>
                            </div>
                          </section>
                        </div>
                        <div hidden={reportStep !== 2} className="space-y-5">
                          <section className="space-y-4 rounded-lg border p-4">
                            <h3 className="font-medium">
                              6–7. Challenges, risks &amp; opportunities
                            </h3>
                            <div className="grid gap-5 md:grid-cols-2">
                              {otherReportFields
                                .slice(0, 2)
                                .map(renderTextareaField)}
                            </div>
                          </section>
                        </div>
                        <div hidden={reportStep !== 2} className="space-y-5">
                          <section className="space-y-4 rounded-lg border p-4">
                            <h3 className="font-medium">
                              8. Budget &amp; financial update
                            </h3>
                            <div className="grid gap-4 md:grid-cols-3">
                              {(
                                [
                                  [
                                    "funds_raised",
                                    "Funds raised (external donors)",
                                  ],
                                  [
                                    "funds_received",
                                    "Funds received from P&SD",
                                  ],
                                  ["expenditure", "Expenditure for this event"],
                                ] as const
                              ).map(([key, label]) => (
                                <div key={key} className="space-y-2">
                                  <Label htmlFor={`event-report-${key}`}>
                                    {label} (Nu.)
                                  </Label>
                                  <Input
                                    id={`event-report-${key}`}
                                    type="number"
                                    min="0"
                                    step="0.01"
                                    value={reportBudget[key]}
                                    onChange={(change) =>
                                      setReportBudget((current) => ({
                                        ...current,
                                        [key]: change.target.value,
                                      }))
                                    }
                                  />
                                </div>
                              ))}
                            </div>
                            <p className="text-sm text-muted-foreground">
                              Balance is calculated as funds raised + funds
                              received − expenditure.
                            </p>
                          </section>
                          <section className="space-y-4 rounded-lg border p-4">
                            <h3 className="font-medium">9. Upcoming plans</h3>
                            {renderTextareaField(otherReportFields[2])}
                          </section>
                        </div>
                        <div hidden={reportStep !== 3} className="space-y-5">
                          <div className="space-y-2">
                            <Label htmlFor="event-report-evidence">
                              10. Annexes — photos of activities
                            </Label>
                            <div className="rounded-xl border bg-muted/10 p-5 text-center sm:p-7">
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
                                    setReportError(
                                      "Attach no more than 10 images."
                                    )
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
                                File upload permission is required to attach
                                evidence.
                              </p>
                            )}
                            {evidenceFiles.length > 0 && (
                              <ul className="space-y-2">
                                {evidenceFiles.map((file, index) => (
                                  <li
                                    key={`${file.name}-${file.lastModified}-${index}`}
                                    className="flex items-center justify-between gap-3 rounded-md border px-3 py-2 text-sm"
                                  >
                                    <span className="truncate">
                                      {file.name}
                                    </span>
                                    <Button
                                      type="button"
                                      variant="ghost"
                                      size="sm"
                                      disabled={reportPending}
                                      onClick={() =>
                                        setEvidenceFiles((current) =>
                                          current.filter(
                                            (_, item) => item !== index
                                          )
                                        )
                                      }
                                    >
                                      Remove
                                    </Button>
                                  </li>
                                ))}
                              </ul>
                            )}
                            <div className="mt-5 grid gap-5 md:grid-cols-2">
                              {otherReportFields
                                .slice(3)
                                .map(renderTextareaField)}
                            </div>
                          </div>
                        </div>
                        {reportError && (
                          <p role="alert" className="text-sm text-destructive">
                            {reportError}
                          </p>
                        )}
                        <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
                          <div className="flex flex-wrap gap-2">
                            <Button
                              type="button"
                              variant="outline"
                              disabled={reportStep === 0 || reportPending}
                              onClick={() =>
                                setReportStep((current) =>
                                  Math.max(0, current - 1)
                                )
                              }
                            >
                              <ArrowLeft className="size-4" /> Previous
                            </Button>
                            {report && (
                              <Button
                                type="button"
                                variant="outline"
                                disabled={reportPending || reportDeletePending}
                                onClick={() => setCancelOpen(true)}
                              >
                                Cancel
                              </Button>
                            )}
                          </div>
                          {reportStep < reportSteps.length - 1 ? (
                            <Button
                              type="button"
                              disabled={reportPending}
                              onClick={() => navigateToStep(reportStep + 1)}
                              className="gap-2"
                            >
                              Continue <ArrowRight className="size-4" />
                            </Button>
                          ) : (
                            <div className="flex flex-wrap gap-2">
                              {reportQuery.data?.status === "DRAFT" &&
                                !reportQuery.data.is_revision && (
                                  <Button
                                    type="button"
                                    variant="outline"
                                    disabled={
                                      reportPending || reportDeletePending
                                    }
                                    onClick={() => setDeleteDraftOpen(true)}
                                  >
                                    Delete draft
                                  </Button>
                                )}
                              <Button
                                type="button"
                                variant="outline"
                                disabled={reportPending}
                                onClick={saveReportDraft}
                              >
                                Save draft
                              </Button>
                              <Button
                                type="submit"
                                disabled={reportPending}
                                className="gap-2"
                              >
                                {!reportPending && (
                                  <Send aria-hidden="true" className="size-4" />
                                )}
                                {reportPending
                                  ? "Saving…"
                                  : reportQuery.data?.is_revision ||
                                      reportQuery.data?.status === "RETURNED"
                                    ? "Resubmit report"
                                    : "Submit report"}
                              </Button>
                            </div>
                          )}
                        </div>
                      </form>
                    ) : !report ? (
                      <p className="text-sm text-muted-foreground">
                        The event organizer can submit the report after
                        completing the event.
                      </p>
                    ) : null}
                    {report && (
                      <Accordion
                        multiple
                        className={`text-sm ${reportTypeScale} gap-4 [&_[data-slot=accordion-content]]:mx-4 [&_[data-slot=accordion-content]]:border-t sm:[&_[data-slot=accordion-content]]:mx-5 [&_[data-slot=accordion-content]>div]:pb-5 [&_[data-slot=accordion-item]]:rounded-lg [&_[data-slot=accordion-item]]:border [&_[data-slot=accordion-trigger]]:gap-3 [&_[data-slot=accordion-trigger]]:p-4 sm:[&_[data-slot=accordion-trigger]]:px-5`}
                      >
                        {!editing && (
                          <>
                            <AccordionItem value="details">
                              <AccordionTrigger>
                                <span className="grid gap-1">
                                  <span className="text-base font-semibold">
                                    Report details
                                  </span>
                                  <span className="font-normal text-muted-foreground">
                                    Overview, activities, initiatives and
                                    registrations
                                  </span>
                                </span>
                              </AccordionTrigger>
                              <AccordionContent>
                                <div className="divide-y leading-relaxed [&_h4]:font-semibold [&>section]:space-y-3 [&>section]:py-5 [&>section:last-child]:pb-0">
                                  <section>
                                    <h4>1. Overview</h4>
                                    {richText(report.event_summary)}
                                  </section>
                                  <section>
                                    <h4>2. Activities conducted</h4>
                                    <dl className="space-y-3">
                                      {(
                                        [
                                          ["Event title", event.title],
                                          [
                                            "Confirmed present",
                                            event.participated_count,
                                          ],
                                          ["Start", formatDate(event.start_at)],
                                          ["End", formatDate(event.end_at)],
                                          ["Location", event.venue_name],
                                          [
                                            "Partners / stakeholders",
                                            report.activity_partners,
                                          ],
                                          [
                                            "Key outcomes",
                                            report.activity_key_outcomes,
                                          ],
                                        ] as const
                                      ).map(([title, value]) => (
                                        <div
                                          key={title}
                                          className="grid gap-1 sm:grid-cols-[13rem_1fr] sm:gap-4"
                                        >
                                          <dt className="text-muted-foreground">
                                            {title}
                                          </dt>
                                          <dd className="min-w-0">
                                            {title === "Event title" ||
                                            title === "Confirmed present"
                                              ? value
                                              : richText(value)}
                                          </dd>
                                        </div>
                                      ))}
                                    </dl>
                                  </section>
                                  <section>
                                    <h4>3. New initiatives introduced</h4>
                                    <dl className="space-y-3">
                                      {(
                                        [
                                          [
                                            "Initiative",
                                            report.initiative_name,
                                          ],
                                          [
                                            "Objective",
                                            report.initiative_objective,
                                          ],
                                          [
                                            "Outcome",
                                            report.initiative_outcome,
                                          ],
                                          [
                                            "Value added",
                                            report.initiative_value_addition,
                                          ],
                                          [
                                            "Status",
                                            {
                                              "": "",
                                              PLANNED: "Planned",
                                              ONGOING: "Ongoing",
                                              COMPLETED: "Completed",
                                            }[report.initiative_status],
                                          ],
                                          [
                                            "YDF alignment",
                                            report.initiative_ydf_alignment,
                                          ],
                                        ] as const
                                      ).map(([title, value]) => (
                                        <div
                                          key={title}
                                          className="grid gap-1 sm:grid-cols-[13rem_1fr] sm:gap-4"
                                        >
                                          <dt className="text-muted-foreground">
                                            {title}
                                          </dt>
                                          <dd className="min-w-0">
                                            {richText(value)}
                                          </dd>
                                        </div>
                                      ))}
                                    </dl>
                                  </section>
                                  <section>
                                    <h4>
                                      4. Volunteer &amp; coordinator
                                      registration
                                    </h4>
                                    <dl className="space-y-3">
                                      <div className="grid gap-1 sm:grid-cols-[13rem_1fr] sm:gap-4">
                                        <dt className="text-muted-foreground">
                                          Registered volunteers
                                        </dt>
                                        <dd>{event.registered_count}</dd>
                                      </div>
                                      <div className="grid gap-1 sm:grid-cols-[13rem_1fr] sm:gap-4">
                                        <dt className="text-muted-foreground">
                                          Coordinator registrations
                                        </dt>
                                        <dd>
                                          Not tracked separately for events
                                        </dd>
                                      </div>
                                    </dl>
                                  </section>
                                </div>
                              </AccordionContent>
                            </AccordionItem>
                            <AccordionItem value="outcomes">
                              <AccordionTrigger>
                                <span className="grid gap-1">
                                  <span className="text-base font-semibold">
                                    Results and challenges
                                  </span>
                                  <span className="font-normal text-muted-foreground">
                                    Key achievements, risks and opportunities
                                  </span>
                                </span>
                              </AccordionTrigger>
                              <AccordionContent>
                                <div className="divide-y leading-relaxed [&_h4]:font-semibold [&>section]:space-y-3 [&>section]:py-5 [&>section:last-child]:pb-0">
                                  {(
                                    [
                                      [
                                        "5. Key achievements",
                                        report.results_challenges,
                                      ],
                                      [
                                        "6. Challenges & risks",
                                        report.challenges_risks,
                                      ],
                                      [
                                        "7. Opportunities",
                                        report.opportunities,
                                      ],
                                    ] as const
                                  ).map(([title, value]) => (
                                    <section key={title}>
                                      <h4>{title}</h4>
                                      {richText(value)}
                                    </section>
                                  ))}
                                </div>
                              </AccordionContent>
                            </AccordionItem>
                            <AccordionItem value="plans">
                              <AccordionTrigger>
                                <span className="grid gap-1">
                                  <span className="text-base font-semibold">
                                    Budget and next steps
                                  </span>
                                  <span className="font-normal text-muted-foreground">
                                    Financial update, upcoming plans and
                                    supporting information
                                  </span>
                                </span>
                              </AccordionTrigger>
                              <AccordionContent>
                                <div className="divide-y leading-relaxed [&_h4]:font-semibold [&>section]:space-y-3 [&>section]:py-5 [&>section:last-child]:pb-0">
                                  <section>
                                    <h4>8. Budget &amp; financial update</h4>
                                    <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                                      {(
                                        [
                                          ["Funds raised", report.funds_raised],
                                          [
                                            "Funds received",
                                            report.funds_received,
                                          ],
                                          ["Expenditure", report.expenditure],
                                          ["Balance", report.balance],
                                        ] as const
                                      ).map(([title, value]) => (
                                        <div key={title}>
                                          <dt className="text-muted-foreground">
                                            {title}
                                          </dt>
                                          <dd className="tabular-nums">
                                            Nu. {value}
                                          </dd>
                                        </div>
                                      ))}
                                    </dl>
                                  </section>
                                  <section>
                                    <h4>9. Upcoming plans</h4>
                                    {richText(report.upcoming_plans)}
                                  </section>
                                  {report.testimonials && (
                                    <section>
                                      <h4>Testimonials or case studies</h4>
                                      {richText(report.testimonials)}
                                    </section>
                                  )}
                                  {report.media_links && (
                                    <section>
                                      <h4>Media coverage / links</h4>
                                      {richText(report.media_links)}
                                    </section>
                                  )}
                                </div>
                              </AccordionContent>
                            </AccordionItem>
                          </>
                        )}
                        {report.attachments.length > 0 && (
                          <AccordionItem value="attachments">
                            <AccordionTrigger>
                              <span className="grid gap-1">
                                <span className="text-base font-semibold">
                                  Attachments
                                </span>
                                <span className="font-normal text-muted-foreground">
                                  {report.attachments.length}{" "}
                                  {report.attachments.length === 1
                                    ? "file"
                                    : "files"}{" "}
                                  available
                                </span>
                              </span>
                            </AccordionTrigger>
                            <AccordionContent>
                              <ul className="mt-3 space-y-2">
                                {report.attachments.map((file) => (
                                  <li
                                    key={file.id}
                                    className="flex flex-wrap items-center justify-between gap-3 rounded-md border bg-background p-3 text-sm"
                                  >
                                    <span className="flex min-w-0 items-center gap-2 break-all">
                                      <FileImage className="size-4 text-muted-foreground" />
                                      {file.original_filename}
                                    </span>
                                    <Button
                                      type="button"
                                      size="sm"
                                      variant="outline"
                                      disabled={
                                        downloadingReportFileId === file.id
                                      }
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
                            </AccordionContent>
                          </AccordionItem>
                        )}
                        <AccordionItem value="timeline">
                          <AccordionTrigger>
                            <span className="grid gap-1">
                              <span className="text-base font-semibold">
                                Timeline
                              </span>
                              <span className="font-normal text-muted-foreground">
                                Submissions, resubmissions and returns for
                                corrections
                              </span>
                            </span>
                          </AccordionTrigger>
                          <AccordionContent>
                            <div className="pt-5 sm:px-4 sm:pt-7">
                              {history.length > 0 ? (
                                <ol
                                  aria-label="Report history"
                                  className="ml-1 space-y-6 border-l border-border pl-5"
                                >
                                  {history.map((entry, index) => (
                                    <li
                                      key={index}
                                      className="relative min-w-0 space-y-1.5"
                                    >
                                      <span
                                        aria-hidden="true"
                                        className="absolute top-1 left-[-1.55rem] size-2.5 rounded-full border-2 border-primary bg-background"
                                      />
                                      <p className="text-sm leading-5 font-semibold [overflow-wrap:anywhere]">
                                        {activityLabels[entry.action]}
                                      </p>
                                      <time
                                        dateTime={entry.occurred_at}
                                        className="block text-xs leading-5 text-muted-foreground"
                                      >
                                        {formatDate(entry.occurred_at)}
                                      </time>
                                      <Person
                                        name={
                                          entry.actor_name || "Name unavailable"
                                        }
                                        email={entry.actor_email || undefined}
                                      />
                                      {entry.action === "return" &&
                                        entry.reason && (
                                          <div className="rounded-lg border bg-muted/30 p-3 text-sm">
                                            <p className="font-medium">
                                              Reason for return
                                            </p>
                                            <p className="mt-1 [overflow-wrap:anywhere] whitespace-pre-wrap">
                                              {entry.reason}
                                            </p>
                                          </div>
                                        )}
                                      {entry.action === "resubmit" &&
                                        entry.changes &&
                                        (entry.changes.length ? (
                                          <div className="divide-y rounded-lg border text-sm">
                                            {entry.changes.map((change) => (
                                              <div
                                                key={change.field}
                                                className="space-y-2 p-3"
                                              >
                                                <p className="font-medium">
                                                  {changeLabels.get(
                                                    change.field
                                                  ) ?? "Report field"}
                                                </p>
                                                <dl className="grid gap-3 sm:grid-cols-2">
                                                  {(
                                                    [
                                                      "previous",
                                                      "updated",
                                                    ] as const
                                                  ).map((key) => (
                                                    <div
                                                      key={key}
                                                      className="min-w-0 space-y-1"
                                                    >
                                                      <dt className="text-xs text-muted-foreground">
                                                        {key === "previous"
                                                          ? "Previous value"
                                                          : "Updated value"}
                                                      </dt>
                                                      <dd className="[overflow-wrap:anywhere]">
                                                        {changeValue(
                                                          change.field,
                                                          change[key]
                                                        )}
                                                      </dd>
                                                    </div>
                                                  ))}
                                                </dl>
                                              </div>
                                            ))}
                                          </div>
                                        ) : (
                                          <p className="text-sm text-muted-foreground">
                                            No report fields changed.
                                          </p>
                                        ))}
                                    </li>
                                  ))}
                                </ol>
                              ) : (
                                <p className="text-sm text-muted-foreground">
                                  No history recorded.
                                </p>
                              )}
                            </div>
                          </AccordionContent>
                        </AccordionItem>
                      </Accordion>
                    )}
                  </>
                )}
              </CardContent>
            </Card>
            <AlertDialog
              open={revision !== null}
              onOpenChange={(open) => {
                if (!open) setRevision(null)
              }}
            >
              <AlertDialogPortal>
                <AlertDialogBackdrop />
                <AlertDialogPopup>
                  <AlertDialogTitle>Edit submitted report?</AlertDialogTitle>
                  <AlertDialogDescription>
                    This report will return to draft. You will need to resubmit
                    it once your changes are complete.
                  </AlertDialogDescription>
                  <div className="flex flex-wrap justify-end gap-2">
                    <AlertDialogCancel render={<Button variant="outline" />}>
                      Cancel
                    </AlertDialogCancel>
                    <Button
                      disabled={!revision || revisionPending}
                      onClick={() => {
                        if (!revision) return
                        setPreview(false)
                        reviseReport(revision)
                        setReportStep(0)
                        setRevision(null)
                      }}
                    >
                      Continue editing
                    </Button>
                  </div>
                </AlertDialogPopup>
              </AlertDialogPortal>
            </AlertDialog>
            <AlertDialog open={cancelOpen} onOpenChange={setCancelOpen}>
              <AlertDialogPortal>
                <AlertDialogBackdrop />
                <AlertDialogPopup>
                  <AlertDialogTitle>Cancel editing?</AlertDialogTitle>
                  <AlertDialogDescription>
                    Unsaved changes and newly selected files will be discarded.{" "}
                    {report?.is_revision && report.status === "DRAFT"
                      ? "The saved report will stay in draft until you resubmit it."
                      : "Your saved report will stay unchanged."}
                  </AlertDialogDescription>
                  <div className="flex flex-wrap justify-end gap-2">
                    <AlertDialogCancel render={<Button variant="outline" />}>
                      Keep editing
                    </AlertDialogCancel>
                    <Button
                      variant="destructive"
                      disabled={reportPending || reportDeletePending}
                      onClick={() => {
                        context.resetReportEditor()
                        setReportStep(0)
                        setPreview(true)
                        setCancelOpen(false)
                      }}
                    >
                      Discard changes
                    </Button>
                  </div>
                </AlertDialogPopup>
              </AlertDialogPortal>
            </AlertDialog>
            <AlertDialog
              open={deleteDraftOpen}
              onOpenChange={setDeleteDraftOpen}
            >
              <AlertDialogPortal>
                <AlertDialogBackdrop />
                <AlertDialogPopup>
                  <AlertDialogTitle>Delete this report draft?</AlertDialogTitle>
                  <AlertDialogDescription>
                    This permanently removes the draft and its attachment links.
                  </AlertDialogDescription>
                  <div className="flex justify-end gap-2">
                    <AlertDialogCancel render={<Button variant="outline" />}>
                      Cancel
                    </AlertDialogCancel>
                    <Button
                      disabled={reportDeletePending}
                      onClick={() => {
                        deleteReportDraft()
                        setDeleteDraftOpen(false)
                      }}
                    >
                      Delete draft
                    </Button>
                  </div>
                </AlertDialogPopup>
              </AlertDialogPortal>
            </AlertDialog>
          </>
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
      </>
    </TabsContent>
  )
}
