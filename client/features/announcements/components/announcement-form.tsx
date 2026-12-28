"use client"

import { useState, type ReactNode } from "react"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Megaphone } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"
import { DescriptionEditor } from "@/components/description-editor"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { Calendar } from "@/components/ui/calendar"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { cleanDescription } from "@/lib/description"
import {
  createAnnouncement,
  updateAnnouncement,
  uploadAnnouncementFile,
} from "../api/announcements-api"
import { announcementKeys } from "../hooks/use-announcements"
import type { Announcement, AudienceOptions } from "../types/announcement"
import { AnnouncementAttachments } from "./announcement-attachments"
import { AttachmentPicker } from "./attachment-picker"
import { AudiencePicker } from "./audience-picker"

const MAX_ATTACHMENTS = 20

const titleSchema = z
  .string()
  .trim()
  .min(3, "Title must contain at least 3 characters.")
  .max(200)

type Action = "DRAFT" | "PUBLISH_NOW" | "SAVE"

/** "YYYY-MM-DD" in the viewer's time zone. */
function localDay(value: Date) {
  const pad = (part: number) => String(part).padStart(2, "0")
  return `${value.getFullYear()}-${pad(value.getMonth() + 1)}-${pad(value.getDate())}`
}

/** A pin chosen "until" a day lasts to the end of that day. */
function endOfDay(day: string) {
  return new Date(`${day}T23:59:59`).toISOString()
}

function FormSection({
  title,
  description,
  children,
}: {
  title: string
  description?: string
  children: ReactNode
}) {
  return (
    <section className="space-y-4 border-t pt-6 first:border-t-0 first:pt-0">
      <div>
        <h2 className="text-sm font-semibold">{title}</h2>
        {description && (
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        )}
      </div>
      {children}
    </section>
  )
}

/**
 * Create and edit share this form, so both offer the same fields: content,
 * audience, pin and attachments. `record` switches it to editing.
 */
export function AnnouncementForm({
  options,
  record,
}: {
  options: AudienceOptions
  record?: Announcement
}) {
  const access = usePermissions()
  const router = useRouter()
  const queryClient = useQueryClient()
  const editing = Boolean(record)
  const status = record?.status ?? "DRAFT"
  const live = status !== "DRAFT"
  const canPublish = access.can("announcements.publish")
  const backHref = record
    ? `/dashboard/announcements/${record.id}`
    : "/dashboard/announcements"

  const [title, setTitle] = useState(record?.title ?? "")
  const [description, setDescription] = useState(record?.content ?? "")
  const [targetAll, setTargetAll] = useState(record?.target_all ?? true)
  const [roleIds, setRoleIds] = useState(
    record?.roles.map((item) => item.id) ?? []
  )
  const [locationIds, setLocationIds] = useState(
    record?.locations.map((item) => item.id) ?? []
  )
  const [organizationIds, setOrganizationIds] = useState(
    record?.organizations.map((item) => item.id) ?? []
  )
  const [pinned, setPinned] = useState(record?.is_pinned ?? false)
  const [pinnedUntil, setPinnedUntil] = useState<string | null>(
    record?.is_pinned ? record.pinned_until : null
  )
  const [removed, setRemoved] = useState<string[]>([])
  const [files, setFiles] = useState<File[]>([])
  const [progress, setProgress] = useState<Record<string, number>>({})
  const [errors, setErrors] = useState<Record<string, string>>({})
  // The version this edit started from. A background refresh must not move
  // it, or a save could silently overwrite someone else's changes.
  const [openedVersion] = useState(record?.updated_at)

  // The editor reads its content once, so discarding opens a fresh one.
  const [editorKey, setEditorKey] = useState(0)
  const changes = useFormChanges(
    {
      title,
      description,
      targetAll,
      roleIds,
      locationIds,
      organizationIds,
      pinned,
      pinnedUntil,
      removed,
      files,
    },
    (values) => {
      setTitle(values.title)
      setDescription(values.description)
      setEditorKey((key) => key + 1)
      setTargetAll(values.targetAll)
      setRoleIds(values.roleIds)
      setLocationIds(values.locationIds)
      setOrganizationIds(values.organizationIds)
      setPinned(values.pinned)
      setPinnedUntil(values.pinnedUntil)
      setRemoved(values.removed)
      setFiles(values.files)
      setErrors({})
    }
  )

  const kept = (record?.attachments ?? []).filter(
    (item) => !removed.includes(item.id)
  )
  const today = localDay(new Date())

  function clearError(...keys: string[]) {
    setErrors((current) => {
      const next: Record<string, string> = { ...current, form: "" }
      for (const key of keys) next[key] = ""
      return next
    })
  }

  const mutation = useMutation({
    mutationFn: async (action: Action) => {
      const nextErrors: Record<string, string> = {}
      const publishing = action === "PUBLISH_NOW" || (action === "SAVE" && live)
      const hasTitle = title.trim().length > 0
      const hasContent = cleanDescription(description).text.trim().length > 0
      if (description.length > 100000)
        nextErrors.description = "Use a shorter description."
      if (!publishing && !hasTitle && !hasContent)
        nextErrors.form = "Enter a title or some content before saving a draft."
      if (publishing) {
        const titleResult = titleSchema.safeParse(title)
        if (!titleResult.success)
          nextErrors.title =
            titleResult.error.issues[0]?.message ?? "Invalid title."
        if (!hasContent)
          nextErrors.description = "Add a description before publishing."
        if (
          !targetAll &&
          !roleIds.length &&
          !locationIds.length &&
          !organizationIds.length
        )
          nextErrors.audience = "Select at least one audience group."
      }
      if (pinned && pinnedUntil && new Date(pinnedUntil) <= new Date())
        nextErrors.pin = "Choose a day from today onwards."
      if (kept.length + files.length > MAX_ATTACHMENTS)
        nextErrors.attachments = `Attach at most ${MAX_ATTACHMENTS} files.`
      setErrors(nextErrors)
      if (Object.keys(nextErrors).length)
        throw new Error("Please correct the highlighted fields.")

      const uploaded: string[] = []
      for (const file of files) {
        const key = `${file.name}:${file.size}`
        uploaded.push(
          await uploadAnnouncementFile(file, (value) =>
            setProgress((current) => ({ ...current, [key]: value }))
          )
        )
      }
      const shared = {
        title: title.trim(),
        content: description,
        target_all: targetAll,
        role_ids: targetAll ? [] : roleIds,
        location_ids: targetAll ? [] : locationIds,
        organization_ids: targetAll ? [] : organizationIds,
        is_pinned: pinned,
        pinned_until: pinned ? pinnedUntil : null,
        attachment_file_ids: uploaded,
      }
      if (record)
        return updateAnnouncement(record.id, {
          ...shared,
          remove_attachment_ids: removed,
          expected_updated_at: openedVersion,
        })
      return createAnnouncement({
        ...shared,
        action: action === "PUBLISH_NOW" ? "PUBLISH_NOW" : "DRAFT",
        scheduled_at: null,
      })
    },
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: announcementKeys.all })
      toast.success(
        editing
          ? "Announcement updated."
          : saved.status === "DRAFT"
            ? "Announcement saved as a draft."
            : "Announcement published."
      )
      router.push(`/dashboard/announcements/${saved.id}`)
    },
    onError: (error) => toast.error(error.message),
  })
  const busy = mutation.isPending

  return (
    <main className="w-full p-5 sm:p-7 lg:p-8">
      <CatalogEditorSection
        title={editing ? "Edit announcement" : "Create announcement"}
        description={
          editing
            ? "Update the announcement, who it is for and its attachments."
            : "Share a clear update with everyone or a selected audience."
        }
        icon={Megaphone}
        pending={busy}
        onClose={() => router.push(backHref)}
      >
        <form
          className="space-y-6"
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate(
              editing ? "SAVE" : canPublish ? "PUBLISH_NOW" : "DRAFT"
            )
          }}
        >
          <FormSection
            title="Content"
            description={
              status === "PUBLISHED"
                ? "Readers see your changes as soon as you save."
                : status === "SCHEDULED"
                  ? "The announcement keeps its scheduled publication time."
                  : undefined
            }
          >
            <div className="grid gap-2">
              <Label htmlFor="announcement-title">
                Title
                <span aria-hidden="true" className="ml-1 text-destructive">
                  *
                </span>
              </Label>
              <Input
                id="announcement-title"
                value={title}
                maxLength={200}
                disabled={busy}
                onChange={(event) => {
                  setTitle(event.target.value)
                  clearError("title")
                }}
                placeholder="Enter announcement title"
                aria-invalid={Boolean(errors.title)}
                aria-describedby={
                  errors.title ? "announcement-title-error" : undefined
                }
                className="bg-card"
              />
              {errors.title && (
                <FieldError id="announcement-title-error">
                  {errors.title}
                </FieldError>
              )}
            </div>

            <div className="grid gap-2">
              <Label
                id="announcement-description-label"
                htmlFor="announcement-description"
              >
                Description
                <span aria-hidden="true" className="ml-1 text-destructive">
                  *
                </span>
              </Label>
              <DescriptionEditor
                key={editorKey}
                id="announcement-description"
                labelId="announcement-description-label"
                errorId="announcement-description-error"
                initialHtml={description}
                invalid={Boolean(errors.description)}
                required={live}
                placeholder="Write the details readers need to know…"
                disabled={busy}
                onChange={(html) => {
                  setDescription(html)
                  clearError("description")
                }}
                editorClassName="min-h-40"
              />
              {errors.description && (
                <FieldError id="announcement-description-error">
                  {errors.description}
                </FieldError>
              )}
            </div>
          </FormSection>

          <FormSection
            title="Audience"
            description="Choose who receives this announcement."
          >
            <div className="flex items-center justify-between gap-4 rounded-lg border bg-card p-4">
              <div>
                <Label htmlFor="target-all">Publish to all users</Label>
                <p className="mt-1 text-sm text-muted-foreground">
                  Turn this off to choose a specific audience.
                </p>
              </div>
              <Switch
                id="target-all"
                checked={targetAll}
                disabled={busy}
                onCheckedChange={(checked) => {
                  setTargetAll(checked)
                  clearError("audience")
                }}
              />
            </div>
            {!targetAll && (
              <div className="grid gap-3 md:grid-cols-3">
                <AudiencePicker
                  label="User roles"
                  options={options.roles}
                  value={roleIds}
                  onChange={(value) => {
                    setRoleIds(value)
                    clearError("audience")
                  }}
                />
                <AudiencePicker
                  label="Dzongkhags"
                  options={options.locations}
                  value={locationIds}
                  onChange={(value) => {
                    setLocationIds(value)
                    clearError("audience")
                  }}
                />
                <AudiencePicker
                  label="Organizations / Institutions"
                  options={options.organizations}
                  value={organizationIds}
                  onChange={(value) => {
                    setOrganizationIds(value)
                    clearError("audience")
                  }}
                />
              </div>
            )}
            {errors.audience && <FieldError>{errors.audience}</FieldError>}
          </FormSection>

          <FormSection
            title="Pin"
            description="Pinned announcements stay at the top of the list and on everyone's dashboard, including people who join later."
          >
            <div className="flex items-center justify-between gap-4 rounded-lg border bg-card p-4">
              <div>
                <Label htmlFor="announcement-pinned">Pin to the top</Label>
                <p className="mt-1 text-sm text-muted-foreground">
                  Use this for information everyone should keep seeing, such as
                  guidelines or a key date.
                </p>
              </div>
              <Switch
                id="announcement-pinned"
                checked={pinned}
                disabled={busy}
                onCheckedChange={(checked) => {
                  setPinned(checked)
                  if (!checked) setPinnedUntil(null)
                  clearError("pin")
                }}
              />
            </div>
            {pinned && (
              <div className="grid gap-2 sm:max-w-xs">
                <Label htmlFor="announcement-pinned-until">
                  Keep pinned until (optional)
                </Label>
                <Calendar
                  id="announcement-pinned-until"
                  futureYears={1}
                  value={pinnedUntil ? localDay(new Date(pinnedUntil)) : ""}
                  onValueChange={(day) => {
                    setPinnedUntil(day ? endOfDay(day) : null)
                    clearError("pin")
                  }}
                  disabled={(date) => localDay(date) < today}
                  placeholder="Until you unpin it"
                />
                {errors.pin ? (
                  <FieldError>{errors.pin}</FieldError>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    Leave empty to keep it pinned until you turn this off.
                  </p>
                )}
              </div>
            )}
          </FormSection>

          {(access.can("files.upload") ||
            kept.length > 0 ||
            removed.length > 0) && (
            <FormSection
              title="Attachments (optional)"
              description="Readers can view these in the app or download them."
            >
              {record && (
                <AnnouncementAttachments
                  announcementId={record.id}
                  attachments={kept}
                  disabled={busy}
                  emptyText={null}
                  onRemove={(item) => {
                    setRemoved((current) => [...current, item.id])
                    clearError("attachments")
                  }}
                />
              )}
              {removed.length > 0 && (
                <p className="text-sm text-muted-foreground">
                  {removed.length === 1
                    ? "1 attachment will be removed when you save."
                    : `${removed.length} attachments will be removed when you save.`}{" "}
                  <Button
                    type="button"
                    variant="link"
                    className="h-auto p-0"
                    disabled={busy}
                    onClick={() => setRemoved([])}
                  >
                    Undo
                  </Button>
                </p>
              )}
              {access.can("files.upload") && (
                <AttachmentPicker
                  files={files}
                  onChange={(next) => {
                    setFiles(next)
                    clearError("attachments")
                  }}
                  progress={progress}
                  disabled={busy}
                  maxSizeBytes={options.attachment.max_size_bytes}
                  mimeTypes={options.attachment.mime_types}
                />
              )}
              {errors.attachments && (
                <FieldError>{errors.attachments}</FieldError>
              )}
            </FormSection>
          )}

          {errors.form && (
            <p className="text-sm text-destructive" role="alert">
              {errors.form}
            </p>
          )}
          <FormActions
            changes={changes}
            editing={editing}
            pending={busy}
            saved={mutation.isSuccess}
            submitLabel={status === "DRAFT" ? "Save draft" : "Save changes"}
          >
            <div className="flex flex-wrap justify-end gap-3 border-t pt-6">
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => mutation.mutate("DRAFT")}
              >
                Save as draft
              </Button>
              {canPublish && (
                <Button type="submit" disabled={busy}>
                  {busy ? "Saving…" : "Publish announcement"}
                </Button>
              )}
            </div>
          </FormActions>
        </form>
      </CatalogEditorSection>
    </main>
  )
}
