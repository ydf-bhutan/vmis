"use client"

import { useEffect, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import {
  Copy,
  ArrowDown,
  ArrowUp,
  Pencil,
  Eye,
  Info,
  LoaderCircle,
  Plus,
  Trash2,
  X,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { OrganizationLogo } from "@/features/organizations/components/organization-logo"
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
import { Switch } from "@/components/ui/switch"
import { Skeleton } from "@/components/ui/skeleton"
import {
  eventKeys,
  getActiveCertificatePreview,
  type EventFeedbackQuestion,
} from "@/features/events/api/events-api"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { FeedbackQuestionCard } from "@/features/feedback/components/feedback-question-card"
import {
  EventQuestionEditor,
  QuestionPreview,
  eventFeedbackFormats,
} from "@/features/events/components/event-details/event-feedback-questions"
import type { EventFormStepContext } from "./event-form-step-context"

export function EventFormAudienceStep({
  context,
}: {
  context: EventFormStepContext
}) {
  const [editingQuestion, setEditingQuestion] = useState<{
    question: EventFeedbackQuestion
    isNew: boolean
  } | null>(null)
  function changeEditingQuestion(
    value: { question: EventFeedbackQuestion; isNew: boolean } | null
  ) {
    setEditingQuestion(value)
    context.onQuestionEditingChange(value !== null)
  }
  const [certificatePreviewOpen, setCertificatePreviewOpen] = useState(false)
  const [certificatePreviewUrl, setCertificatePreviewUrl] = useState<
    string | null
  >(null)
  const currentUser = useCurrentUser()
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
    setSelectedOrganizations,
    selectedDzongkhags,
    setSelectedDzongkhags,
    toggleAudienceTarget,
    organizationsQuery,
    dzongkhagsQuery,
    countriesQuery,
    bhutanId,
  } = context
  const organizationRows = organizationsQuery.data?.data ?? []
  const assignedOrganizations = context.submissionPolicy?.organizations ?? []
  const assignedDzongkhags = context.submissionPolicy?.dzongkhags ?? []
  const dzongkhagRows = (dzongkhagsQuery.data?.data ?? []).map((row) => ({
    id: row.id,
    name: row.name,
  }))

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
      {context.delegatedAudience ? (
        <p className="text-sm text-muted-foreground">
          The event creator or an administrator manages the audience.
        </p>
      ) : context.restrictedAudience ? (
        context.dzongkhagCoordinator ? (
          <div className="space-y-4">
            <div className="flex items-center justify-between gap-4 rounded-lg border bg-card px-4 py-4">
              <div>
                <Label htmlFor="visible-dzongkhag-volunteers">
                  All volunteers
                </Label>
                <p className="text-sm text-muted-foreground">
                  {assignedDzongkhags.length === 1
                    ? `Show this event to all volunteers in ${assignedDzongkhags[0].name}.`
                    : "Show this event to all volunteers in your assigned Dzongkhags."}
                </p>
              </div>
              <Switch
                id="visible-dzongkhag-volunteers"
                checked={values.visibleToAll || values.dzongkhagIds.length > 0}
                onCheckedChange={(checked) => {
                  update("visibleToAll", checked)
                  update("organizationIds", [])
                  update("dzongkhagIds", [])
                  setSelectedOrganizations([])
                  setSelectedDzongkhags([])
                }}
              />
            </div>
            {!values.visibleToAll && values.dzongkhagIds.length === 0 && (
              <div className="space-y-2">
                <div>
                  <p className="text-sm font-medium">
                    Organizations / Institutions
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Choose Organizations / Institutions whose volunteers can
                    view this event.
                  </p>
                </div>
                <Combobox
                  multiple
                  items={assignedOrganizations}
                  value={selectedOrganizations}
                  inputValue={audienceSearch.organization}
                  onInputValueChange={(organization) =>
                    setAudienceSearch((current) => ({
                      ...current,
                      organization,
                    }))
                  }
                  onValueChange={(next) => {
                    updateAudienceSelection(
                      "organizationIds",
                      selectedOrganizations,
                      next
                    )
                    if (next.length) {
                      update("visibleToAll", false)
                      update("dzongkhagIds", [])
                      setSelectedDzongkhags([])
                    }
                  }}
                  itemToStringLabel={(row) => row.name}
                  itemToStringValue={(row) => row.id}
                  isItemEqualToValue={(row, selected) => row.id === selected.id}
                  autoHighlight
                >
                  {renderSearch(
                    "Select or search Organizations / Institutions"
                  )}
                </Combobox>
                {renderSelected(selectedOrganizations, "organizationIds")}
              </div>
            )}
          </div>
        ) : (
          <div className="space-y-4">
            {assignedDzongkhags.length > 1 && (
              <fieldset className="space-y-3">
                <legend className="mb-2 text-sm font-medium">
                  Choose Dzongkhags
                </legend>
                {assignedDzongkhags.map(({ id, name }) => (
                  <Label key={id} className="flex items-center gap-2">
                    <Checkbox
                      checked={values.dzongkhagIds.includes(id)}
                      onCheckedChange={(checked) =>
                        update(
                          "dzongkhagIds",
                          checked
                            ? [...values.dzongkhagIds, id]
                            : values.dzongkhagIds.filter(
                                (value) => value !== id
                              )
                        )
                      }
                    />
                    {name}
                  </Label>
                ))}
              </fieldset>
            )}
            {assignedDzongkhags.length === 1 &&
              (assignedOrganizations.length ? (
                <p className="text-sm text-muted-foreground">
                  By default, this event is visible to volunteers in{" "}
                  {assignedDzongkhags[0].name}. Select one or more Organizations
                  / Institutions below to limit visibility to their volunteers.
                </p>
              ) : (
                <p className="text-sm text-muted-foreground">
                  This event is visible to volunteers in{" "}
                  {assignedDzongkhags[0].name}.
                </p>
              ))}
            {assignedDzongkhags.length === 0 &&
              (assignedOrganizations.length > 1 ? (
                <fieldset className="space-y-3">
                  <legend className="mb-2 text-sm font-medium">
                    Event audience
                  </legend>
                  {assignedOrganizations.map(({ id, name }) => (
                    <Label key={id} className="flex items-center gap-2">
                      <Checkbox
                        checked={values.organizationIds.includes(id)}
                        onCheckedChange={(checked) =>
                          update(
                            "organizationIds",
                            checked
                              ? [...values.organizationIds, id]
                              : values.organizationIds.filter(
                                  (value) => value !== id
                                )
                          )
                        }
                      />
                      {name}
                    </Label>
                  ))}
                </fieldset>
              ) : (
                <p className="text-sm text-muted-foreground">
                  {assignedOrganizations[0]
                    ? `This event is visible to volunteers in ${assignedOrganizations[0].name}.`
                    : "Event visibility follows your active coordinator assignments."}
                </p>
              ))}
            {assignedDzongkhags.length > 0 &&
              assignedOrganizations.length > 0 && (
                <div className="space-y-2">
                  <Label>Organizations / Institutions</Label>
                  <Combobox
                    multiple
                    items={assignedOrganizations}
                    value={selectedOrganizations}
                    inputValue={audienceSearch.organization}
                    onInputValueChange={(organization) =>
                      setAudienceSearch((current) => ({
                        ...current,
                        organization,
                      }))
                    }
                    onValueChange={(next) => {
                      updateAudienceSelection(
                        "organizationIds",
                        selectedOrganizations,
                        next
                      )
                      if (assignedDzongkhags.length === 1 && next.length)
                        update("dzongkhagIds", [])
                    }}
                    itemToStringLabel={(row) => row.name}
                    itemToStringValue={(row) => row.id}
                    isItemEqualToValue={(row, selected) =>
                      row.id === selected.id
                    }
                    autoHighlight
                  >
                    {renderSearch("Search Organizations / Institutions")}
                  </Combobox>
                  {renderSelected(selectedOrganizations, "organizationIds")}
                </div>
              )}
          </div>
        )
      ) : (
        <div className="flex items-center justify-between rounded-lg border bg-card px-4 py-4">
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
      {!context.delegatedAudience &&
        !context.restrictedAudience &&
        !values.visibleToAll && (
          <>
            <div className="space-y-2">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div>
                  <p className="text-sm font-medium">
                    Organizations / Institutions
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Choose Organizations / Institutions whose volunteers can
                    view this event.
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
                    isItemEqualToValue={(row, selected) =>
                      row.id === selected.id
                    }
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
                          onClick={() =>
                            setOrganizationPage((page) => page + 1)
                          }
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
            {values.audienceUsers.length > 0 && (
              <p className="text-sm text-muted-foreground">
                Existing individual audience:{" "}
                {values.audienceUsers.map((user) => user.name).join(", ")}
              </p>
            )}
            <div className="flex gap-2 rounded-lg border px-3 py-3 text-xs text-muted-foreground">
              <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              <p>
                Volunteers in any selected Organization / Institution or
                Dzongkhag can view this event. Registration also requires
                meeting the participation requirements.
              </p>
            </div>
          </>
        )}
      {fieldErrors.audience && <FieldError>{fieldErrors.audience}</FieldError>}
      <div className="flex flex-col gap-3 rounded-lg border bg-card px-4 py-4 md:flex-row md:items-start md:gap-4">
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
            aria-invalid={Boolean(fieldErrors.certificateReleaseEnabled)}
            aria-describedby={
              fieldErrors.certificateReleaseEnabled
                ? "event-certificate-release-error"
                : undefined
            }
            onCheckedChange={(checked) =>
              update("certificateReleaseEnabled", checked)
            }
          />
        </div>
      </div>
      {fieldErrors.certificateReleaseEnabled && (
        <FieldError id="event-certificate-release-error">
          {fieldErrors.certificateReleaseEnabled}
        </FieldError>
      )}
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
        className="space-y-4"
        aria-labelledby="event-feedback-questions-title"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3
              id="event-feedback-questions-title"
              className="text-sm font-medium"
            >
              Volunteer feedback questions
            </h3>
            <p className="mt-1 text-sm text-muted-foreground">
              {feedbackQuestionsLocked
                ? "Questions are locked because feedback has been submitted."
                : "Edit the questions volunteers will answer after the event."}
            </p>
          </div>
          {!feedbackQuestionsLocked && values.feedbackQuestions.length > 0 && (
            <Button
              type="button"
              variant="secondary"
              disabled={
                Boolean(editingQuestion) || values.feedbackQuestions.length >= 9
              }
              onClick={() =>
                changeEditingQuestion({
                  isNew: true,
                  question: {
                    id: crypto.randomUUID(),
                    prompt: "",
                    response_type: "SINGLE_CHOICE",
                    required: true,
                    options: ["", ""],
                    rating_max: 5,
                  },
                })
              }
            >
              <Plus /> Add question
            </Button>
          )}
        </div>
        <div className="space-y-4">
          {values.feedbackQuestions.map((question, index) =>
            editingQuestion &&
            !editingQuestion.isNew &&
            editingQuestion.question.id === question.id ? (
              <EventQuestionEditor
                key={question.id}
                question={editingQuestion.question}
                isNew={false}
                onCancel={() => changeEditingQuestion(null)}
                onApply={(updated) => {
                  update(
                    "feedbackQuestions",
                    values.feedbackQuestions.map((item) =>
                      item.id === updated.id ? updated : item
                    )
                  )
                  changeEditingQuestion(null)
                }}
              />
            ) : (
              <FeedbackQuestionCard
                key={question.id}
                number={index + 1}
                prompt={question.prompt}
                format={eventFeedbackFormats[question.response_type]}
                required={question.required}
                actions={
                  !feedbackQuestionsLocked && (
                    <>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`Move question ${index + 1} up`}
                        disabled={Boolean(editingQuestion) || index === 0}
                        onClick={() => {
                          const next = [...values.feedbackQuestions]
                          ;[next[index - 1], next[index]] = [
                            next[index],
                            next[index - 1],
                          ]
                          update("feedbackQuestions", next)
                        }}
                      >
                        <ArrowUp />
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`Move question ${index + 1} down`}
                        disabled={
                          Boolean(editingQuestion) ||
                          index === values.feedbackQuestions.length - 1
                        }
                        onClick={() => {
                          const next = [...values.feedbackQuestions]
                          ;[next[index], next[index + 1]] = [
                            next[index + 1],
                            next[index],
                          ]
                          update("feedbackQuestions", next)
                        }}
                      >
                        <ArrowDown />
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`Edit question ${index + 1}`}
                        disabled={Boolean(editingQuestion)}
                        onClick={() =>
                          changeEditingQuestion({ question, isNew: false })
                        }
                      >
                        <Pencil />
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`Duplicate question ${index + 1}`}
                        disabled={
                          Boolean(editingQuestion) ||
                          values.feedbackQuestions.length >= 9
                        }
                        onClick={() => {
                          const next = [...values.feedbackQuestions]
                          next.splice(index + 1, 0, {
                            ...question,
                            id: crypto.randomUUID(),
                            options: [...question.options],
                          })
                          update("feedbackQuestions", next)
                        }}
                      >
                        <Copy />
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`Remove question ${index + 1}`}
                        disabled={Boolean(editingQuestion)}
                        onClick={() =>
                          update(
                            "feedbackQuestions",
                            values.feedbackQuestions.filter(
                              (item) => item.id !== question.id
                            )
                          )
                        }
                      >
                        <Trash2 />
                      </Button>
                    </>
                  )
                }
              >
                <QuestionPreview question={question} />
              </FeedbackQuestionCard>
            )
          )}
          {editingQuestion?.isNew && (
            <EventQuestionEditor
              key={editingQuestion.question.id}
              question={editingQuestion.question}
              isNew
              onCancel={() => changeEditingQuestion(null)}
              onApply={(question) => {
                update("feedbackQuestions", [
                  ...values.feedbackQuestions,
                  question,
                ])
                changeEditingQuestion(null)
              }}
            />
          )}
          {!values.feedbackQuestions.length &&
            !editingQuestion &&
            !feedbackQuestionsLocked && (
              <Button
                type="button"
                variant="secondary"
                onClick={() =>
                  changeEditingQuestion({
                    isNew: true,
                    question: {
                      id: crypto.randomUUID(),
                      prompt: "",
                      response_type: "SINGLE_CHOICE",
                      required: true,
                      options: ["", ""],
                      rating_max: 5,
                    },
                  })
                }
              >
                <Plus /> Add question
              </Button>
            )}
        </div>
        {fieldErrors.feedbackQuestions && (
          <FieldError>{fieldErrors.feedbackQuestions}</FieldError>
        )}
      </section>
    </div>
  )
}
