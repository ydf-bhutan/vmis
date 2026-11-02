"use client"

import { useRef } from "react"
import { FileText, ImagePlus, Upload, X } from "lucide-react"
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
    addFiles,
    attachments,
    setAttachments,
    attachmentSize,
    canUpload,
    bannerImage,
    selectBannerImage,
    clearBannerImage,
    bannerImageUrl,
  } = context
  const bannerInputRef = useRef<HTMLInputElement>(null)
  const descriptionWordCount = countWords(
    richTextToPlainText(values.description)
  )

  return (
    <div className="space-y-5">
      <div className="space-y-3">
        <div>
          <Label htmlFor="event-banner">Event banner (optional)</Label>
          <p className="mt-1 text-sm text-muted-foreground">
            Choose the VMIS theme or add an image. This preview matches the
            banner on the event detail page.
          </p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Button
            type="button"
            variant="outline"
            aria-pressed={!bannerImage}
            onClick={clearBannerImage}
            className={`h-auto min-w-0 flex-col items-stretch gap-2 p-2 text-left whitespace-normal hover:border-border hover:ring-0 ${!bannerImage ? "border-primary ring-2 ring-primary/20" : ""}`}
          >
            <div
              className="relative flex h-28 w-full items-end overflow-hidden rounded-md border bg-gradient-to-br from-orange-50 via-amber-100 to-orange-200 p-3"
              role="img"
              aria-label="Preview of the default VMIS banner theme"
            >
              <div className="absolute inset-x-0 bottom-0 h-2/3 bg-gradient-to-r from-orange-600/60 via-orange-400/15 to-transparent [clip-path:polygon(0_20%,24%_42%,52%_100%,78%_35%,100%_0,100%_100%,0_100%)]" />
            </div>
            <span className="flex w-full items-center justify-between gap-2 px-1">
              <span>
                <span className="block text-sm font-medium">
                  VMIS default theme
                </span>
              </span>
            </span>
          </Button>

          <Button
            type="button"
            variant="outline"
            aria-pressed={Boolean(bannerImage)}
            disabled={!canUpload}
            onClick={() => bannerInputRef.current?.click()}
            className={`h-auto min-w-0 flex-col items-stretch gap-2 p-2 text-left whitespace-normal hover:border-border hover:ring-0 ${bannerImage ? "border-primary ring-2 ring-primary/20" : ""}`}
          >
            <div
              className={`relative flex h-28 w-full items-end overflow-hidden rounded-md border p-3 ${bannerImageUrl ? "bg-cover bg-center" : "bg-muted/40"}`}
              style={
                bannerImageUrl
                  ? {
                      backgroundImage: `linear-gradient(90deg, rgba(255,255,255,.94), rgba(255,255,255,.35)), url("${bannerImageUrl}")`,
                    }
                  : undefined
              }
              role="img"
              aria-label={
                bannerImageUrl
                  ? "Preview of the uploaded event banner"
                  : "Upload an image to preview a custom banner"
              }
            >
              <div className="absolute inset-x-0 bottom-0 h-2/3 bg-gradient-to-r from-orange-600/50 via-orange-400/10 to-transparent [clip-path:polygon(0_20%,24%_42%,52%_100%,78%_35%,100%_0,100%_100%,0_100%)]" />
              {!bannerImageUrl && (
                <ImagePlus className="absolute top-2 right-2 size-5 text-muted-foreground" />
              )}
            </div>
            <span className="flex w-full items-center justify-between gap-2 px-1">
              <span>
                <span className="block text-sm font-medium">
                  Use your image
                </span>
                <span className="block text-xs font-normal text-muted-foreground">
                  {bannerImage
                    ? "Choose another image"
                    : "PNG or JPEG, up to 5 MB"}
                </span>
              </span>
              <Upload className="size-4 shrink-0 text-muted-foreground" />
            </span>
          </Button>
        </div>
        <Input
          id="event-banner"
          ref={bannerInputRef}
          type="file"
          accept="image/png,image/jpeg"
          disabled={!canUpload}
          className="sr-only"
          aria-label="Upload an event banner image"
          onChange={(event) => {
            const file = event.target.files?.[0]
            if (file) selectBannerImage(file)
            event.currentTarget.value = ""
          }}
        />
        {bannerImage && (
          <div className="flex flex-wrap items-center gap-2 rounded-lg border bg-muted/20 px-3 py-2 text-sm">
            <ImagePlus className="size-4 shrink-0 text-muted-foreground" />
            <span className="min-w-0 flex-1 truncate font-medium">
              {bannerImage.name}
            </span>
            <span className="text-xs text-muted-foreground">
              {(bannerImage.size / 1024 / 1024).toFixed(2)} MB
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={!canUpload}
              onClick={() => bannerInputRef.current?.click()}
            >
              Replace
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={clearBannerImage}
            >
              <X className="size-4" />
              Use default
            </Button>
          </div>
        )}
      </div>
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
      <div className="space-y-2">
        <Label>Attachments (optional)</Label>
        <div className="rounded-xl border bg-card p-5 text-center sm:p-7">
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
