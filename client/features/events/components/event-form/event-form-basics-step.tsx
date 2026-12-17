"use client"

import { EventBannerPicker } from "./event-banner-picker"
import { FileText, X } from "lucide-react"
import { DocumentUpload } from "@/features/registration/components/document-upload"
import { Button } from "@/components/ui/button"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { DescriptionEditor } from "@/components/description-editor"
import { countWords, richTextToPlainText } from "@/lib/description"
import { EVENT_DESCRIPTION_WORD_LIMIT } from "@/features/events/lib/event-rich-text-limits"
import type { EventFormStepContext } from "./event-form-step-context"

export function EventFormBasicsStep({
  context,
}: {
  context: EventFormStepContext
}) {
  const {
    values,
    fieldErrors,
    update,
    options,
    attachments,
    setAttachments,
    canUpload,
    bannerImage,
    selectBannerImage,
    clearBannerImage,
    bannerImageUrl,
  } = context
  const descriptionWordCount = countWords(
    richTextToPlainText(values.description)
  )

  return (
    <div className="space-y-5">
      <div className="space-y-2">
        <Label htmlFor="event-title">
          Event name{" "}
          <span className="text-destructive" aria-hidden="true">
            *
          </span>
        </Label>
        <Input
          id="event-title"
          aria-invalid={Boolean(fieldErrors.title)}
          aria-describedby={fieldErrors.title ? "event-title-error" : undefined}
          maxLength={255}
          value={values.title}
          onChange={(event) => update("title", event.target.value)}
          placeholder="e.g. Community service"
          className="bg-card"
        />
        {fieldErrors.title && (
          <FieldError id="event-title-error">{fieldErrors.title}</FieldError>
        )}
      </div>
      <div className="space-y-2">
        <Label htmlFor="event-type">
          Event type{" "}
          <span className="text-destructive" aria-hidden="true">
            *
          </span>
        </Label>
        <Select
          value={values.eventTypeId || null}
          onValueChange={(value) => update("eventTypeId", value ?? "")}
          items={(options.data?.eventTypes ?? []).map((item) => ({
            value: item.id,
            label: item.name,
          }))}
        >
          <SelectTrigger
            id="event-type"
            aria-invalid={Boolean(fieldErrors.eventTypeId)}
            aria-describedby={
              fieldErrors.eventTypeId ? "event-type-error" : undefined
            }
            className="w-full bg-card"
          >
            <SelectValue
              placeholder={
                options.isPending
                  ? "Loading event types…"
                  : "Select an event type"
              }
            />
          </SelectTrigger>
          <SelectContent searchable>
            {(options.data?.eventTypes ?? []).map((item) => (
              <SelectItem key={item.id} value={item.id}>
                {item.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {fieldErrors.eventTypeId && (
          <FieldError id="event-type-error">
            {fieldErrors.eventTypeId}
          </FieldError>
        )}
        {(options.isError ||
          options.data?.failedCatalogs.includes("eventTypes")) && (
          <p role="alert" className="text-xs text-destructive">
            Could not load event types.{" "}
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => void options.refetch()}
              className="h-auto p-0"
            >
              Retry
            </Button>
          </p>
        )}
      </div>
      <div className="space-y-2">
        <Label id="event-description-label" htmlFor="event-description">
          Event description
        </Label>
        <DescriptionEditor
          id="event-description"
          labelId="event-description-label"
          errorId="event-description-error"
          initialHtml={values.description}
          onChange={(html) => update("description", html)}
          invalid={Boolean(fieldErrors.description)}
          required={false}
          placeholder="Describe the event purpose, planned activities, and what volunteers should expect."
        />
        {fieldErrors.description && (
          <FieldError id="event-description-error">
            {fieldErrors.description}
          </FieldError>
        )}
        <p className="text-right text-xs text-muted-foreground">
          {descriptionWordCount.toLocaleString()}/
          {EVENT_DESCRIPTION_WORD_LIMIT.toLocaleString()} words
        </p>
      </div>
      <EventBannerPicker
        title={values.title}
        theme={values.bannerTheme}
        onThemeChange={(theme) => update("bannerTheme", theme)}
        bannerImage={bannerImage}
        bannerImageUrl={bannerImageUrl}
        selectBannerImage={selectBannerImage}
        clearBannerImage={clearBannerImage}
        canUpload={canUpload}
        error={fieldErrors.bannerImage}
      />
      <div className="space-y-3">
        {attachments.length <= 1 && (
          <DocumentUpload
            id="event-attachment"
            label="Supporting document (optional)"
            file={attachments[0]?.file ?? null}
            savedFileName={
              attachments[0]?.id && !attachments[0]?.file
                ? attachments[0].name
                : undefined
            }
            disabled={!canUpload}
            helpText=""
            onChange={(file) => {
              if (file)
                setAttachments([{ name: file.name, size: file.size, file }])
            }}
            onRemoveSaved={() => setAttachments((current) => current.slice(1))}
          />
        )}
        {attachments.length > 1 && (
          <div className="space-y-2">
            <p className="text-sm text-muted-foreground">
              This event has multiple existing attachments. Remove them until
              only one remains before choosing a replacement.
            </p>
            {attachments.map((attachment, index) => (
              <div
                key={attachment.id ?? index}
                className="flex items-center gap-2 rounded-lg border bg-card px-3 py-2 text-sm"
              >
                <FileText className="size-4 shrink-0 text-muted-foreground" />
                <span className="min-w-0 flex-1 truncate">
                  {attachment.name}
                </span>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Remove ${attachment.name}`}
                  onClick={() =>
                    setAttachments((current) =>
                      current.filter((_, position) => position !== index)
                    )
                  }
                >
                  <X className="size-4" />
                </Button>
              </div>
            ))}
          </div>
        )}
        {fieldErrors.attachments && (
          <FieldError>{fieldErrors.attachments}</FieldError>
        )}
      </div>
    </div>
  )
}
