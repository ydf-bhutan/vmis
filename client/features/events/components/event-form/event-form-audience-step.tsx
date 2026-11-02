"use client"

import { Info, MessageSquareText, Plus, Search, Trash2, X } from "lucide-react"
import { Button } from "@/components/ui/button"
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
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import type { EventFeedbackQuestion } from "@/features/events/api/events-api"
import type { EventFormStepContext } from "./event-form-step-context"

const feedbackResponseTypeLabels: Record<
  EventFeedbackQuestion["response_type"],
  string
> = {
  RATING: "Rating (1–5)",
  YES_NO: "Yes or no",
  SINGLE_CHOICE: "Choose one",
  MULTIPLE_CHOICE: "Choose multiple",
  SHORT_TEXT: "Short answer",
  LONG_TEXT: "Long answer",
}

export function EventFormAudienceStep({
  context,
}: {
  context: EventFormStepContext
}) {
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
    if (values.feedbackQuestions.length >= 5) return
    update("feedbackQuestions", [
      ...values.feedbackQuestions,
      {
        id: crypto.randomUUID(),
        prompt: "",
        response_type: "SHORT_TEXT",
        required: true,
        options: [],
      },
    ])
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

  function renderSearch(placeholder: string) {
    return (
      <div className="relative mt-3">
        <Search
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 left-2.5 z-10 size-4 -translate-y-1/2 text-muted-foreground"
        />
        <ComboboxInput
          showTrigger={false}
          placeholder={placeholder}
          aria-label={placeholder}
          className="w-full bg-card [&_[data-slot=input-group-control]]:pl-9"
        />
        <ComboboxContent className="max-w-[calc(100vw-2rem)]">
          <ComboboxEmpty>No matching records.</ComboboxEmpty>
          <ComboboxList>
            {(row) => (
              <ComboboxItem key={row.id} value={row}>
                {row.name}
              </ComboboxItem>
            )}
          </ComboboxList>
        </ComboboxContent>
      </div>
    )
  }

  function renderSelected(
    rows: typeof selectedOrganizations,
    key: "organizationIds" | "dzongkhagIds"
  ) {
    if (!rows.length) return null
    return (
      <div className="mt-3 space-y-2 border-t pt-3">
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
              className="h-7 max-w-full gap-1 px-2"
            >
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
      <div className="flex items-center justify-between rounded-lg border px-4 py-4">
        <div>
          <Label htmlFor="visible-volunteers">All volunteers</Label>
          <p className="text-sm text-muted-foreground">
            Make this event visible to all registered volunteers when it is
            published.
          </p>
        </div>
        <Switch
          id="visible-volunteers"
          checked={values.visibleToAll}
          onCheckedChange={(checked) => update("visibleToAll", checked)}
        />
      </div>
      {!values.visibleToAll && (
        <>
          <div className="rounded-xl border bg-muted/10 p-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p className="text-sm font-medium">Select Organization</p>
                <p className="text-xs text-muted-foreground">
                  Choose Organizations / Institutions whose volunteers can view
                  this event.
                </p>
              </div>
            </div>
            {organizationsQuery.isPending ? (
              <p className="mt-3 text-sm text-muted-foreground">
                Loading active organizations…
              </p>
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
                  {renderSearch("Search Organization / Institution")}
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
          <div className="rounded-xl border bg-muted/10 p-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p className="text-sm font-medium">Select Dzongkhag</p>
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
              <p className="mt-3 text-sm text-muted-foreground">
                Loading Dzongkhags…
              </p>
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
                {renderSearch("Search Dzongkhag")}
              </Combobox>
            )}
            {renderSelected(selectedDzongkhags, "dzongkhagIds")}
          </div>
          {fieldErrors.audience && (
            <FieldError>{fieldErrors.audience}</FieldError>
          )}
          <div className="flex gap-2 rounded-lg border px-3 py-3 text-xs text-muted-foreground">
            <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <p>
              Volunteers belonging to any selected organization or located in
              any selected Dzongkhag can view this event. Age and gender
              requirements still determine who can register.
            </p>
          </div>
        </>
      )}
      <div className="flex items-center justify-between gap-4 rounded-lg border px-4 py-4">
        <div>
          <Label htmlFor="event-certificate-release">
            Enable certificate release
          </Label>
          <p className="text-sm text-muted-foreground">
            Volunteers with verified attendance can preview and download a
            certificate after the event is completed.
          </p>
        </div>
        <Switch
          id="event-certificate-release"
          checked={values.certificateReleaseEnabled}
          onCheckedChange={(checked) =>
            update("certificateReleaseEnabled", checked)
          }
        />
      </div>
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
              Add up to five questions volunteers answer after the event. The
              standard ratings are always included: overall experience, event
              organization, activity relevance, and feeling safe and supported.
              Volunteers rate each from 1 (poor) to 5 (excellent).
            </p>
          </div>
          {!feedbackQuestionsLocked && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={addQuestion}
              disabled={values.feedbackQuestions.length >= 5}
            >
              <Plus className="size-4" /> Add question
            </Button>
          )}
        </div>
        {feedbackQuestionsLocked && (
          <p className="rounded-md bg-muted/50 px-3 py-2 text-sm text-muted-foreground">
            Questions are locked because a volunteer has already submitted
            feedback.
          </p>
        )}
        {values.feedbackQuestions.length === 0 ? (
          <EmptyState
            icon={MessageSquareText}
            title="No custom questions yet"
            description="Volunteers will rate overall experience, event organization, activity relevance, and feeling safe and supported from 1 (poor) to 5 (excellent). Add custom questions if you need more feedback."
            className="py-6"
          />
        ) : (
          <div className="space-y-3">
            {values.feedbackQuestions.map((question, index) => (
              <div
                key={question.id}
                className="space-y-3 rounded-lg border bg-muted/10 p-4"
              >
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-[minmax(0,1fr)_13rem_auto] sm:items-start">
                  <div className="min-w-0 space-y-1.5">
                    <Label htmlFor={`feedback-question-${question.id}`}>
                      Question {index + 1}
                    </Label>
                    <Textarea
                      id={`feedback-question-${question.id}`}
                      value={question.prompt}
                      maxLength={180}
                      rows={2}
                      className="min-h-20 resize-y"
                      disabled={feedbackQuestionsLocked}
                      placeholder="What would you like volunteers to answer?"
                      onChange={(event) =>
                        updateQuestion(question.id, {
                          prompt: event.target.value,
                        })
                      }
                    />
                    <p className="text-right text-xs text-muted-foreground">
                      {question.prompt.length}/180 characters
                    </p>
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor={`feedback-type-${question.id}`}>
                      Answer format
                    </Label>
                    <Select
                      value={question.response_type}
                      onValueChange={(value) =>
                        updateQuestion(question.id, {
                          response_type:
                            value as EventFeedbackQuestion["response_type"],
                          options: [],
                        })
                      }
                      disabled={feedbackQuestionsLocked}
                    >
                      <SelectTrigger
                        id={`feedback-type-${question.id}`}
                        className="w-full"
                      >
                        <SelectValue>
                          {feedbackResponseTypeLabels[question.response_type]}
                        </SelectValue>
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="RATING">Rating (1–5)</SelectItem>
                        <SelectItem value="YES_NO">Yes or no</SelectItem>
                        <SelectItem value="SINGLE_CHOICE">
                          Choose one
                        </SelectItem>
                        <SelectItem value="MULTIPLE_CHOICE">
                          Choose multiple
                        </SelectItem>
                        <SelectItem value="SHORT_TEXT">Short answer</SelectItem>
                        <SelectItem value="LONG_TEXT">Long answer</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  {!feedbackQuestionsLocked && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      aria-label={`Remove question ${index + 1}`}
                      className="justify-self-start sm:mt-6 sm:justify-self-end"
                      onClick={() =>
                        update(
                          "feedbackQuestions",
                          values.feedbackQuestions.filter(
                            (item) => item.id !== question.id
                          )
                        )
                      }
                    >
                      <Trash2 className="size-4" />
                    </Button>
                  )}
                </div>
                {(question.response_type === "SINGLE_CHOICE" ||
                  question.response_type === "MULTIPLE_CHOICE") && (
                  <div className="space-y-1.5">
                    <Label htmlFor={`feedback-options-${question.id}`}>
                      Answer choices
                    </Label>
                    <p className="text-xs text-muted-foreground">
                      Enter 2–8 choices, one per line. Each choice can be up to
                      120 characters.
                    </p>
                    <Textarea
                      id={`feedback-options-${question.id}`}
                      rows={4}
                      maxLength={967}
                      className="min-h-24 resize-y"
                      disabled={feedbackQuestionsLocked}
                      value={question.options.join("\n")}
                      placeholder={"Option one\nOption two"}
                      onChange={(event) =>
                        updateQuestion(question.id, {
                          options: event.target.value.split("\n").slice(0, 8),
                        })
                      }
                    />
                  </div>
                )}
                <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-3">
                  <div>
                    <p className="text-sm font-medium">Answer requirement</p>
                    <p className="text-xs text-muted-foreground">
                      {question.required
                        ? "Volunteers must answer this question."
                        : "Volunteers can skip this question."}
                    </p>
                  </div>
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
                </div>
              </div>
            ))}
          </div>
        )}
        {fieldErrors.feedbackQuestions && (
          <FieldError>{fieldErrors.feedbackQuestions}</FieldError>
        )}
      </section>
    </div>
  )
}
