"use client"

import { FileText, Upload, X } from "lucide-react"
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
import { richTextToPlainText } from "@/lib/description"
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
    addFiles,
    attachments,
    setAttachments,
    attachmentSize,
    canUpload,
  } = context
  return (
    <div className="space-y-5">
      <div className="space-y-2">
        <Label htmlFor="event-title">Event name *</Label>
        <Input
          id="event-title"
          aria-invalid={Boolean(fieldErrors.title)}
          aria-describedby={fieldErrors.title ? "event-title-error" : undefined}
          maxLength={255}
          value={values.title}
          onChange={(event) => update("title", event.target.value)}
          placeholder="e.g. Community service"
          className="h-10 bg-card"
        />
        {fieldErrors.title && (
          <FieldError id="event-title-error">{fieldErrors.title}</FieldError>
        )}
      </div>
      <div className="space-y-2">
        <Label htmlFor="event-type">Event type *</Label>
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
              variant="link"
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
          {richTextToPlainText(values.description).length}/10,000 characters
        </p>
      </div>
      <div className="space-y-2">
        <Label>Attachments (optional)</Label>
        <div className="rounded-xl border border-dashed bg-muted/10 p-5 text-center sm:p-7">
          <Upload className="mx-auto mb-3 size-6 text-muted-foreground" />
          <p className="text-sm">
            <span className="font-medium text-primary">Upload PDF files</span>{" "}
            or choose files below
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            PDF, up to 10 MB each, 10 files maximum
          </p>
          <Input
            id="event-attachments"
            type="file"
            accept="application/pdf,.pdf"
            multiple
            className="mx-auto mt-4 max-w-sm bg-card"
            disabled={!canUpload}
            onChange={(event) => {
              addFiles(event.target.files)
              event.currentTarget.value = ""
            }}
          />
          {!canUpload && (
            <p className="mt-2 text-xs text-muted-foreground">
              File upload and view-own permissions are required.
            </p>
          )}
        </div>
        {attachments.length > 0 && (
          <div className="space-y-2">
            {attachments.map((file, index) => (
              <div
                key={`${file.name}-${file.id ?? index}`}
                className="flex items-center gap-2 rounded-lg border px-3 py-2 text-sm"
              >
                <FileText className="size-4 shrink-0 text-muted-foreground" />
                <span className="min-w-0 flex-1 truncate">{file.name}</span>
                <span className="text-xs text-muted-foreground">
                  {(file.size / 1024 / 1024).toFixed(1)} MB
                </span>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Remove ${file.name}`}
                  onClick={() =>
                    setAttachments((current) =>
                      current.filter((_, itemIndex) => itemIndex !== index)
                    )
                  }
                >
                  <X className="size-4" />
                </Button>
              </div>
            ))}
            <p className="text-right text-xs text-muted-foreground">
              Total size {(attachmentSize / 1024 / 1024).toFixed(1)} MB
            </p>
          </div>
        )}
      </div>
    </div>
  )
}
