"use client"

import { useEffect, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import {
  Copy,
  EllipsisVertical,
  Eye,
  Info,
  LoaderCircle,
  MessageSquareText,
  Plus,
  Trash2,
  X,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { OrganizationLogo } from "@/features/organizations/components/organization-logo"
import { EmptyState } from "@/components/empty-state"
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
} from "@/components/ui/combobox"
import { FieldError } from "@/components/ui/field"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { Skeleton } from "@/components/ui/skeleton"
import {
  eventKeys,
  getActiveCertificatePreview,
  searchAudienceUsers,
  type EventFeedbackQuestion,
} from "@/features/events/api/events-api"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  EVENT_FEEDBACK_WORD_LIMITS,
  feedbackWordCount,
} from "@/features/events/lib/event-feedback"
import type { EventFormStepContext } from "./event-form-step-context"

const feedbackResponseTypeLabels: Record<
  EventFeedbackQuestion["response_type"],
  string
> = {
  RATING: "Rating",
  YES_NO: "Yes or no",
  SINGLE_CHOICE: "Multiple choice",
  MULTIPLE_CHOICE: "Checkboxes",
  SHORT_TEXT: "Short answer",
  LONG_TEXT: "Paragraph",
}

export function EventFormAudienceStep({
  context,
}: {
  context: EventFormStepContext
}) {
  const [activeQuestionId, setActiveQuestionId] = useState<string | null>(null)
  const [certificatePreviewOpen, setCertificatePreviewOpen] = useState(false)
  const [certificatePreviewUrl, setCertificatePreviewUrl] = useState<
    string | null
  >(null)
  const currentUser = useCurrentUser()
  const [userSearch, setUserSearch] = useState("")
  const userTerm = useDebouncedValue(userSearch.trim())
  const users = useQuery({
    queryKey: ["event-audience-users", currentUser.data?.id, userTerm],
    queryFn: ({ signal }) => searchAudienceUsers(userTerm, signal),
    enabled: Boolean(
      currentUser.data?.id &&
      !context.restrictedAudience &&
      context.canSelectAudienceUsers &&
      !context.values.visibleToAll &&
      userTerm.length >= 2
    ),
  })
  const certificatePreview = useQuery({
    queryKey: eventKeys.activeCertificatePreview(
      currentUser.data?.id ?? "signed-out"
    ),
    queryFn: ({ signal }) => getActiveCertificatePreview(signal),
    enabled: certificatePreviewOpen && Boolean(currentUser.data?.id),
  })
  useEffect(() => {
    if (!certificatePreviewOpen || !certificatePreview.data) return
    const url = URL.createObjectURL(certificatePreview.data)
    // The browser's PDF viewer needs an object URL for the authenticated blob.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setCertificatePreviewUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [certificatePreviewOpen, certificatePreview.data])
  const {
    values,
    feedbackQuestionsLocked,
    fieldErrors,
    update,
    audienceSearch,
    setAudienceSearch,
    setOrganizationPage,
    selectedOrganizations,
    selectedDzongkhags,
    toggleAudienceTarget,
    organizationsQuery,
    dzongkhagsQuery,
    countriesQuery,
    bhutanId,
  } = context
  const organizationRows = organizationsQuery.data?.data ?? []
  const assignedAudiences = [
    ...(context.submissionPolicy?.organizations ?? []).map((row) => ({
      ...row,
      field: "organizationIds" as const,
    })),
    ...(context.submissionPolicy?.dzongkhags ?? []).map((row) => ({
      ...row,
      field: "dzongkhagIds" as const,
    })),
  ]
  const dzongkhagRows = (dzongkhagsQuery.data?.data ?? []).map((row) => ({
    id: row.id,
    name: row.name,
  }))

  function updateQuestion(id: string, changes: Partial<EventFeedbackQuestion>) {
    update(
      "feedbackQuestions",
      values.feedbackQuestions.map((question) =>
        question.id === id ? { ...question, ...changes } : question
      )
    )
  }

  function addQuestion() {
    if (values.feedbackQuestions.length >= 9) return
    const question: EventFeedbackQuestion = {
      id: crypto.randomUUID(),
      prompt: "",
      response_type: "SINGLE_CHOICE",
      required: true,
      options: ["Option 1"],
      rating_max: 5,
    }
    update("feedbackQuestions", [...values.feedbackQuestions, question])
    setActiveQuestionId(question.id)
  }

  function removeQuestion(id: string) {
    const index = values.feedbackQuestions.findIndex((item) => item.id === id)
    const next = values.feedbackQuestions.filter((item) => item.id !== id)
    update("feedbackQuestions", next)
    if (activeQuestionId === id) {
      setActiveQuestionId(next[Math.min(index, next.length - 1)]?.id ?? null)
    }
  }

  function duplicateQuestion(id: string) {
    const index = values.feedbackQuestions.findIndex((item) => item.id === id)
    const source = values.feedbackQuestions[index]
    if (!source || values.feedbackQuestions.length >= 9) return
    const copy = {
      ...source,
      id: crypto.randomUUID(),
      options: [...source.options],
    }
    const next = [...values.feedbackQuestions]
    next.splice(index + 1, 0, copy)
    update("feedbackQuestions", next)
    setActiveQuestionId(copy.id)
  }

  function moveQuestion(id: string, offset: -1 | 1) {
    const index = values.feedbackQuestions.findIndex((item) => item.id === id)
    const target = index + offset
    if (index < 0 || target < 0 || target >= values.feedbackQuestions.length)
      return
    const next = [...values.feedbackQuestions]
    ;[next[index], next[target]] = [next[target], next[index]]
    update("feedbackQuestions", next)
  }

  function updateAudienceSelection(
    key: "organizationIds" | "dzongkhagIds",
    previous: typeof selectedOrganizations,
    next: typeof selectedOrganizations
  ) {
    const added = next.find(
      (row) => !previous.some((item) => item.id === row.id)
    )
    const removed = previous.find(
      (row) => !next.some((item) => item.id === row.id)
    )
    if (added) toggleAudienceTarget(key, added, true)
    else if (removed) toggleAudienceTarget(key, removed, false)
  }

  function renderSearch(placeholder: string, showLogo = false) {
    return (
      <>
        <ComboboxInput
          placeholder={placeholder}
          aria-label={placeholder}
          className="w-full bg-card"
        />
        <ComboboxContent className="max-w-[calc(100vw-2rem)]">
          <ComboboxEmpty>No matching records.</ComboboxEmpty>
          <ComboboxList>
            {(row) => (
              <ComboboxItem key={row.id} value={row}>
                {showLogo && (
                  <OrganizationLogo
                    fileId={row.logo_file_id}
                    path={`/api/v1/organizations/${encodeURIComponent(row.id)}/logo-url`}
                    className="size-8 shrink-0"
                    decorative
                  />
                )}
                <span className="min-w-0 truncate">{row.name}</span>
              </ComboboxItem>
            )}
          </ComboboxList>
        </ComboboxContent>
      </>
    )
  }

  function renderSelected(
    rows: typeof selectedOrganizations,
    key: "organizationIds" | "dzongkhagIds"
  ) {
    if (!rows.length) return null
    return (
      <div className="mt-2 space-y-2">
        <p className="text-xs font-medium text-muted-foreground">
          {rows.length} selected
        </p>
        <div className="flex max-h-28 [scrollbar-width:thin] flex-wrap gap-2 overflow-y-auto overscroll-contain">
          {rows.map((row) => (
            <Button
              key={row.id}
              type="button"
              variant="secondary"
              size="sm"
              aria-label={`Remove ${row.name}`}
              onClick={() => toggleAudienceTarget(key, row, false)}
              className="h-auto min-h-8 max-w-full gap-2 px-2 py-1 hover:bg-accent hover:text-accent-foreground"
            >
              {key === "organizationIds" && (
                <OrganizationLogo
                  fileId={row.logo_file_id}
                  path={`/api/v1/organizations/${encodeURIComponent(row.id)}/logo-url`}
                  className="size-6 shrink-0"
                  decorative
                />
              )}
              <span className="truncate">{row.name}</span>
              <X aria-hidden="true" className="size-3.5 shrink-0" />
            </Button>
          ))}
        </div>
      </div>
    )
  }
  return (
    <div className="space-y-3">
      {context.restrictedAudience ? (
        assignedAudiences.length > 1 ? (
          <fieldset className="space-y-3">
            <legend className="mb-2 text-sm font-medium">Event audience</legend>
            {assignedAudiences.map(({ id, name, field }) => (
              <Label key={id} className="flex items-center gap-2">
                <Checkbox
                  checked={values[field].includes(id)}
                  onCheckedChange={(checked) =>
                    update(
                      field,
                      checked
                        ? [...values[field], id]
                        : values[field].filter((value) => value !== id)
                    )
                  }
                />
                {name}
              </Label>
            ))}
          </fieldset>
        ) : (
          <p className="text-sm text-muted-foreground">
            {assignedAudiences[0]
              ? `This event is visible to volunteers in ${assignedAudiences[0].name}.`
              : "Event visibility follows your active coordinator assignments."}
          </p>
        )
      ) : (
        <div className="flex items-center justify-between rounded-lg border px-4 py-4">
          <div>
            <Label htmlFor="visible-volunteers">All volunteers</Label>
            <p className="text-sm text-muted-foreground">
              Show this event to everyone with access to Discover Events.
            </p>
          </div>
          <Switch
            id="visible-volunteers"
            checked={values.visibleToAll}
            onCheckedChange={(checked) => update("visibleToAll", checked)}
          />
        </div>
      )}
      {!context.restrictedAudience && !values.visibleToAll && (
        <>
          <div className="space-y-2">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p className="text-sm font-medium">
                  Organizations / Institutions
                </p>
                <p className="text-xs text-muted-foreground">
                  Choose Organizations / Institutions whose volunteers can view
                  this event.
                </p>
              </div>
            </div>
            {organizationsQuery.isPending ? (
              <div
                aria-busy="true"
                aria-label="Loading Organizations / Institutions"
                className="mt-3 space-y-2"
              >
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-8 w-2/3" />
              </div>
            ) : organizationsQuery.isError ? (
              <div role="alert" className="mt-3 text-sm text-destructive">
                Could not load organizations.{" "}
                <Button
                  type="button"
                  size="sm"
                  variant="link"
                  onClick={() => void organizationsQuery.refetch()}
                  className="h-auto p-0"
                >
                  Retry
                </Button>
              </div>
            ) : (
              <>
                <Combobox
                  multiple
                  items={organizationRows}
                  value={selectedOrganizations}
                  inputValue={audienceSearch.organization}
                  onInputValueChange={(organization) => {
                    setAudienceSearch((current) => ({
                      ...current,
                      organization,
                    }))
                    setOrganizationPage(1)
                  }}
                  onValueChange={(next) =>
                    updateAudienceSelection(
                      "organizationIds",
                      selectedOrganizations,
                      next
                    )
                  }
                  itemToStringLabel={(row) => row.name}
                  itemToStringValue={(row) => row.id}
                  isItemEqualToValue={(row, selected) => row.id === selected.id}
                  autoHighlight
                  filter={null}
                >
                  {renderSearch(
                    "Select or search Organizations / Institutions",
                    true
                  )}
                </Combobox>
                {organizationsQuery.data.meta.total_pages > 1 && (
                  <div className="mt-3 flex items-center justify-between border-t pt-3 text-xs text-muted-foreground">
                    <span>
                      Page {organizationsQuery.data.meta.page} of{" "}
                      {organizationsQuery.data.meta.total_pages}
                    </span>
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={!organizationsQuery.data.meta.has_previous}
                        onClick={() =>
                          setOrganizationPage((page) => Math.max(1, page - 1))
                        }
                      >
                        Previous
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={!organizationsQuery.data.meta.has_next}
                        onClick={() => setOrganizationPage((page) => page + 1)}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                )}
              </>
            )}
            {renderSelected(selectedOrganizations, "organizationIds")}
          </div>
          <div className="space-y-2">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p className="text-sm font-medium">Dzongkhags</p>
                <p className="text-xs text-muted-foreground">
                  Choose Dzongkhags where volunteers can view this event.
                </p>
              </div>
            </div>
            {countriesQuery.isError ? (
              <div role="alert" className="mt-3 text-sm text-destructive">
                Could not load countries.{" "}
                <Button
                  type="button"
                  size="sm"
                  variant="link"
                  onClick={() => void countriesQuery.refetch()}
                  className="h-auto p-0"
                >
                  Retry
                </Button>
              </div>
            ) : !bhutanId ? (
              <p className="mt-3 text-sm text-muted-foreground">
                Bhutan’s active Dzongkhags are unavailable.
              </p>
            ) : dzongkhagsQuery.isPending ? (
              <div
                aria-busy="true"
                aria-label="Loading Dzongkhags"
                className="mt-3 space-y-2"
              >
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-8 w-2/3" />
              </div>
            ) : dzongkhagsQuery.isError ? (
              <div role="alert" className="mt-3 text-sm text-destructive">
                Could not load Dzongkhags.{" "}
                <Button
                  type="button"
                  size="sm"
                  variant="link"
                  onClick={() => void dzongkhagsQuery.refetch()}
                  className="h-auto p-0"
                >
                  Retry
                </Button>
              </div>
            ) : (
              <Combobox
                multiple
                items={dzongkhagRows}
                value={selectedDzongkhags}
                inputValue={audienceSearch.dzongkhag}
                onInputValueChange={(dzongkhag) =>
                  setAudienceSearch((current) => ({ ...current, dzongkhag }))
                }
                onValueChange={(next) =>
                  updateAudienceSelection(
                    "dzongkhagIds",
                    selectedDzongkhags,
                    next
                  )
                }
                itemToStringLabel={(row) => row.name}
                itemToStringValue={(row) => row.id}
                isItemEqualToValue={(row, selected) => row.id === selected.id}
                autoHighlight
                filter={null}
              >
                {renderSearch("Select or search Dzongkhags")}
              </Combobox>
            )}
            {renderSelected(selectedDzongkhags, "dzongkhagIds")}
          </div>
          {context.canSelectAudienceUsers && (
            <div className="space-y-2">
              <Label>Individual users</Label>
              <Combobox
                multiple
                items={users.data ?? []}
                value={values.audienceUsers}
                inputValue={userSearch}
                onInputValueChange={setUserSearch}
                onValueChange={(rows) => update("audienceUsers", rows)}
                itemToStringLabel={(row) => row.name}
                itemToStringValue={(row) => row.id}
                isItemEqualToValue={(row, selected) => row.id === selected.id}
                filter={null}
              >
                <ComboboxInput
                  placeholder="Search by name or username"
                  aria-label="Search individual users"
                  className="w-full bg-card"
                />
                <ComboboxContent>
                  <ComboboxEmpty>
                    {userTerm.length < 2
                      ? "Enter at least two characters."
                      : users.isError
                        ? "Could not load users. Change your search to retry."
                        : users.isFetching
                          ? "Searching…"
                          : "No matching users."}
                  </ComboboxEmpty>
                  <ComboboxList>
                    {(row) => (
                      <ComboboxItem key={row.id} value={row}>
                        {row.name}
                      </ComboboxItem>
                    )}
                  </ComboboxList>
                </ComboboxContent>
              </Combobox>
              <div className="flex flex-wrap gap-2">
                {values.audienceUsers.map((row) => (
                  <Button
                    key={row.id}
                    type="button"
                    size="sm"
                    variant="secondary"
                    aria-label={`Remove ${row.name}`}
                    onClick={() =>
                      update(
                        "audienceUsers",
                        values.audienceUsers.filter(
                          (item) => item.id !== row.id
                        )
                      )
                    }
                  >
                    {row.name}
                    <X aria-hidden="true" />
                  </Button>
                ))}
              </div>
            </div>
          )}
          <div className="flex gap-2 rounded-lg border px-3 py-3 text-xs text-muted-foreground">
            <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <p>
              Selected users and volunteers in any selected Organization /
              Institution or Dzongkhag can view this event. Registration also
              requires meeting the participation requirements.
            </p>
          </div>
        </>
      )}
      {fieldErrors.audience && <FieldError>{fieldErrors.audience}</FieldError>}
      <div className="flex flex-col gap-3 rounded-lg border px-4 py-4 md:flex-row md:items-start md:gap-4">
        <div className="min-w-0 flex-1">
          <Label htmlFor="event-certificate-release">
            Enable certificate release
          </Label>
          <p className="text-sm text-muted-foreground">
            Volunteers with verified attendance can preview and download a
            certificate after the event is completed.
          </p>
        </div>
        <div className="ml-auto flex shrink-0 items-center gap-3">
          <Button
            type="button"
            variant="outline"
            size="sm"
            aria-label="Preview current certificate"
            onClick={() => setCertificatePreviewOpen(true)}
          >
            <Eye aria-hidden="true" />
            <span className="sm:hidden">Preview</span>
            <span className="hidden sm:inline">
              Preview current certificate
            </span>
          </Button>
          <Switch
            id="event-certificate-release"
            checked={values.certificateReleaseEnabled}
            onCheckedChange={(checked) =>
              update("certificateReleaseEnabled", checked)
            }
          />
        </div>
      </div>
      <Dialog
        open={certificatePreviewOpen}
        onOpenChange={(open) => {
          setCertificatePreviewOpen(open)
          if (!open) setCertificatePreviewUrl(null)
        }}
      >
        <DialogContent className="flex h-[calc(100svh-2rem)] w-[min(96vw,1200px)] max-w-none flex-col gap-0 overflow-hidden p-0 sm:max-w-none">
          <DialogHeader className="shrink-0 border-b p-4 pr-12">
            <DialogTitle>Current certificate preview</DialogTitle>
            <DialogDescription>
              Sample recipient and event details. The active design may change
              before certificates are issued.
            </DialogDescription>
          </DialogHeader>
          <div className="flex min-h-0 flex-1 items-center justify-center overflow-hidden p-3 sm:p-4">
            {certificatePreview.isFetching ||
            (certificatePreview.isPending && !certificatePreviewUrl) ? (
              <div
                className="flex items-center gap-2 text-sm text-muted-foreground"
                role="status"
              >
                <LoaderCircle
                  className="size-4 animate-spin"
                  aria-hidden="true"
                />
                Preparing sample certificate...
              </div>
            ) : certificatePreview.isError ? (
              <div className="space-y-3 text-center">
                <p role="alert" className="text-sm text-destructive">
                  {certificatePreview.error.message}
                </p>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => void certificatePreview.refetch()}
                >
                  Try again
                </Button>
              </div>
            ) : certificatePreviewUrl ? (
              <iframe
                title="Current certificate sample PDF"
                src={certificatePreviewUrl}
                className="h-full w-full border-0"
              />
            ) : null}
          </div>
        </DialogContent>
      </Dialog>
      <section
        className="space-y-3 rounded-lg border p-4"
        aria-labelledby="event-feedback-questions-title"
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h3
              id="event-feedback-questions-title"
              className="text-sm font-medium"
            >
              Volunteer feedback questions
            </h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Create custom questions for volunteers to answer after the event.
              Rating questions can use a 1-to-3, 1-to-5, or 1-to-10 scale.
              Questions lock after the first response.
            </p>
          </div>
        </div>
        {feedbackQuestionsLocked && (
          <p className="rounded-md bg-muted/50 px-3 py-2 text-sm text-muted-foreground">
            Questions are locked because a volunteer has already submitted
            feedback.
          </p>
        )}
        <div className="space-y-4">
          {values.feedbackQuestions.length === 0 ? (
            <EmptyState
              icon={MessageSquareText}
              title="No feedback questions yet"
              description="Add a question to create a custom feedback form."
              className="rounded-lg border bg-card py-10"
            />
          ) : (
            values.feedbackQuestions.map((question, index) => (
              <div
                key={question.id}
                className="space-y-5 rounded-lg border bg-card p-5"
              >
                {question.id !==
                (activeQuestionId ?? values.feedbackQuestions.at(-1)?.id) ? (
                  <Button
                    type="button"
                    variant="ghost"
                    className="h-auto w-full justify-start px-2 py-3 text-left"
                    onClick={() => setActiveQuestionId(question.id)}
                  >
                    <span className="min-w-0 flex-1">
                      <span className="block text-base font-medium">
                        {question.prompt || "Question"}
                      </span>
                      <span className="mt-2 block truncate text-sm text-muted-foreground">
                        {question.response_type === "SINGLE_CHOICE" ||
                        question.response_type === "MULTIPLE_CHOICE"
                          ? question.options[0] || "No options yet"
                          : feedbackResponseTypeLabels[question.response_type]}
                      </span>
                    </span>
                  </Button>
                ) : (
                  <>
                    <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_14rem] sm:items-start">
                      <div className="min-w-0 space-y-2">
                        <Label htmlFor={`feedback-question-${question.id}`}>
                          Question {index + 1}
                        </Label>
                        <Input
                          id={`feedback-question-${question.id}`}
                          value={question.prompt}
                          maxLength={3000}
                          disabled={feedbackQuestionsLocked}
                          placeholder="Untitled question"
                          className="h-14 rounded-none border-0 border-b bg-muted/30 px-4 text-lg shadow-none focus-visible:ring-0"
                          onChange={(event) => {
                            if (
                              feedbackWordCount(event.target.value) <=
                              EVENT_FEEDBACK_WORD_LIMITS.questionPrompt
                            ) {
                              updateQuestion(question.id, {
                                prompt: event.target.value,
                              })
                            }
                          }}
                        />
                      </div>
                      <div className="space-y-2">
                        <Label htmlFor={`feedback-type-${question.id}`}>
                          Answer format
                        </Label>
                        <Select
                          value={question.response_type}
                          onValueChange={(value) =>
                            updateQuestion(question.id, {
                              response_type:
                                value as EventFeedbackQuestion["response_type"],
                              options:
                                value === "SINGLE_CHOICE" ||
                                value === "MULTIPLE_CHOICE"
                                  ? ["Option 1"]
                                  : [],
                            })
                          }
                          disabled={feedbackQuestionsLocked}
                        >
                          <SelectTrigger
                            id={`feedback-type-${question.id}`}
                            className="w-full"
                          >
                            <SelectValue>
                              {
                                feedbackResponseTypeLabels[
                                  question.response_type
                                ]
                              }
                            </SelectValue>
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="SHORT_TEXT">
                              Short answer
                            </SelectItem>
                            <SelectItem value="LONG_TEXT">Paragraph</SelectItem>
                            <SelectItem value="SINGLE_CHOICE">
                              Multiple choice
                            </SelectItem>
                            <SelectItem value="MULTIPLE_CHOICE">
                              Checkboxes
                            </SelectItem>
                            <SelectItem value="RATING">Rating</SelectItem>
                            <SelectItem value="YES_NO">Yes or no</SelectItem>
                          </SelectContent>
                        </Select>
                        {question.response_type === "RATING" && (
                          <Select
                            value={String(question.rating_max)}
                            onValueChange={(value) =>
                              updateQuestion(question.id, {
                                rating_max: Number(value),
                              })
                            }
                            disabled={feedbackQuestionsLocked}
                            items={[
                              { value: "3", label: "1 to 3" },
                              { value: "5", label: "1 to 5" },
                              { value: "10", label: "1 to 10" },
                            ]}
                          >
                            <SelectTrigger className="w-full">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="3">1 to 3</SelectItem>
                              <SelectItem value="5">1 to 5</SelectItem>
                              <SelectItem value="10">1 to 10</SelectItem>
                            </SelectContent>
                          </Select>
                        )}
                      </div>
                    </div>
                    {(question.response_type === "SINGLE_CHOICE" ||
                      question.response_type === "MULTIPLE_CHOICE") && (
                      <div className="space-y-2">
                        <Label>Answer choices</Label>
                        <div className="space-y-2">
                          {question.options.map((option, optionIndex) => (
                            <div key={optionIndex} className="space-y-1">
                              <div className="flex min-w-0 items-center gap-2">
                                <span
                                  aria-hidden="true"
                                  className={`size-4 shrink-0 border-2 text-muted-foreground ${question.response_type === "MULTIPLE_CHOICE" ? "rounded-sm" : "rounded-full"}`}
                                />
                                <Input
                                  aria-label={`Question ${index + 1}, option ${optionIndex + 1}`}
                                  value={option}
                                  maxLength={2000}
                                  disabled={feedbackQuestionsLocked}
                                  placeholder={`Option ${optionIndex + 1}`}
                                  className="h-10 min-w-0 flex-1 rounded-none border-0 border-b px-1 shadow-none focus-visible:ring-0"
                                  onChange={(event) => {
                                    if (
                                      feedbackWordCount(event.target.value) <=
                                      EVENT_FEEDBACK_WORD_LIMITS.choiceOption
                                    ) {
                                      const options = [...question.options]
                                      options[optionIndex] = event.target.value
                                      updateQuestion(question.id, { options })
                                    }
                                  }}
                                />
                                {!feedbackQuestionsLocked && (
                                  <Button
                                    type="button"
                                    variant="ghost"
                                    size="icon-sm"
                                    className="shrink-0"
                                    aria-label={`Remove option ${optionIndex + 1}`}
                                    disabled={question.options.length <= 1}
                                    onClick={() =>
                                      updateQuestion(question.id, {
                                        options: question.options.filter(
                                          (_, currentIndex) =>
                                            currentIndex !== optionIndex
                                        ),
                                      })
                                    }
                                  >
                                    <X className="size-4" />
                                  </Button>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                        {!feedbackQuestionsLocked &&
                          question.options.length < 8 && (
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              onClick={() =>
                                updateQuestion(question.id, {
                                  options: [
                                    ...question.options,
                                    `Option ${question.options.length + 1}`,
                                  ],
                                })
                              }
                            >
                              <Plus className="size-4" /> Add option
                            </Button>
                          )}
                      </div>
                    )}
                    <div className="flex flex-wrap items-center justify-end gap-3 border-t pt-4">
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        aria-label={`Duplicate question ${index + 1}`}
                        disabled={
                          feedbackQuestionsLocked ||
                          values.feedbackQuestions.length >= 9
                        }
                        onClick={() => duplicateQuestion(question.id)}
                      >
                        <Copy className="size-4" />
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        aria-label={`Remove question ${index + 1}`}
                        disabled={feedbackQuestionsLocked}
                        onClick={() => removeQuestion(question.id)}
                      >
                        <Trash2 className="size-4" />
                      </Button>
                      <div
                        aria-hidden="true"
                        className="mx-1 h-8 w-px bg-border"
                      />
                      <label className="flex items-center gap-2 text-sm">
                        <Switch
                          checked={question.required}
                          disabled={feedbackQuestionsLocked}
                          onCheckedChange={(required) =>
                            updateQuestion(question.id, { required })
                          }
                        />
                        Required
                      </label>
                      <DropdownMenu>
                        <DropdownMenuTrigger
                          render={
                            <Button
                              type="button"
                              variant="ghost"
                              size="icon"
                              aria-label={`More actions for question ${index + 1}`}
                              disabled={feedbackQuestionsLocked}
                            />
                          }
                        >
                          <EllipsisVertical className="size-4" />
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuItem
                            disabled={feedbackQuestionsLocked || index === 0}
                            onClick={() => moveQuestion(question.id, -1)}
                          >
                            Move question up
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            disabled={
                              feedbackQuestionsLocked ||
                              index === values.feedbackQuestions.length - 1
                            }
                            onClick={() => moveQuestion(question.id, 1)}
                          >
                            Move question down
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </div>
                  </>
                )}
              </div>
            ))
          )}
          {!feedbackQuestionsLocked && (
            <div className="flex justify-end">
              <Button
                type="button"
                variant="outline"
                onClick={addQuestion}
                disabled={values.feedbackQuestions.length >= 9}
              >
                <Plus className="size-4" /> Add next question
              </Button>
            </div>
          )}
        </div>
        {fieldErrors.feedbackQuestions && (
          <FieldError>{fieldErrors.feedbackQuestions}</FieldError>
        )}
      </section>
    </div>
  )
}
