"use client"

import { useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Megaphone } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import {
  createAnnouncement,
  uploadAnnouncementFile,
} from "../api/announcements-api"
import {
  announcementKeys,
  useAnnouncementOptions,
} from "../hooks/use-announcements"
import { AttachmentPicker } from "../components/attachment-picker"
import { AudiencePicker } from "../components/audience-picker"

const titleSchema = z
  .string()
  .trim()
  .min(3, "Title must contain at least 3 characters.")
  .max(200)

export function AnnouncementFormPage() {
  const router = useRouter()
  const queryClient = useQueryClient()
  const options = useAnnouncementOptions()
  const [title, setTitle] = useState("")
  const [description, setDescription] = useState("")
  const [targetAll, setTargetAll] = useState(true)
  const [roleIds, setRoleIds] = useState<string[]>([])
  const [locationIds, setLocationIds] = useState<string[]>([])
  const [organizationIds, setOrganizationIds] = useState<string[]>([])
  const [files, setFiles] = useState<File[]>([])
  const [progress, setProgress] = useState<Record<string, number>>({})
  const [errors, setErrors] = useState<Record<string, string>>({})

  const mutation = useMutation({
    mutationFn: async (action: "DRAFT" | "PUBLISH_NOW") => {
      const nextErrors: Record<string, string> = {}
      const hasTitle = title.trim().length > 0
      const hasContent = description.trim().length > 0
      if (action === "DRAFT" && !hasTitle && !hasContent) {
        nextErrors.form =
          "Enter an announcement title or some content before saving a draft."
      }
      if (action === "PUBLISH_NOW") {
        const titleResult = titleSchema.safeParse(title)
        if (!titleResult.success)
          nextErrors.title =
            titleResult.error.issues[0]?.message ?? "Invalid title."
        if (!hasContent)
          nextErrors.content = "Announcement content is required to publish."
        if (
          !targetAll &&
          !roleIds.length &&
          !locationIds.length &&
          !organizationIds.length
        )
          nextErrors.audience = "Select at least one audience criterion."
      }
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
      return createAnnouncement({
        title: title.trim(),
        content: description,
        target_all: targetAll,
        role_ids: targetAll ? [] : roleIds,
        location_ids: targetAll ? [] : locationIds,
        organization_ids: targetAll ? [] : organizationIds,
        attachment_file_ids: uploaded,
        action,
        scheduled_at: null,
      })
    },
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: announcementKeys.all })
      toast.success(
        saved.status === "DRAFT"
          ? "Announcement saved as draft."
          : "Announcement published."
      )
      router.push(`/dashboard/announcements/${saved.id}`)
    },
    onError: (error) => toast.error(error.message),
  })

  if (options.isPending)
    return (
      <main className="mx-auto w-full max-w-4xl space-y-4 p-5 sm:p-8">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-[520px] w-full" />
      </main>
    )
  if (options.isError)
    return (
      <main className="mx-auto w-full max-w-4xl p-5 sm:p-8">
        <div role="alert" className="rounded-lg border bg-card p-5">
          {options.error.message}
          <Button
            variant="outline"
            className="mt-3 block"
            onClick={() => void options.refetch()}
          >
            Retry
          </Button>
        </div>
      </main>
    )

  return (
    <main className="mx-auto w-full max-w-4xl p-5 sm:p-7 lg:p-8">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/announcements" />}
        variant="outline"
        size="sm"
      >
        <ArrowLeft className="size-4" />
        Back
      </Button>
      <div className="mt-5">
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight">
          <Megaphone className="size-5" />
          Create Announcement
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Share a clear update with everyone or a selected audience.
        </p>
      </div>
      <form
        className="mt-8 space-y-6"
        onSubmit={(event) => {
          event.preventDefault()
          mutation.mutate("PUBLISH_NOW")
        }}
      >
        <div className="grid gap-2">
          <Label htmlFor="announcement-title">
            Announcement Title
            <span aria-hidden="true" className="ml-1 text-destructive">
              *
            </span>
            <span className="font-normal text-muted-foreground">
              {" "}
              (required to publish)
            </span>
          </Label>
          <Input
            id="announcement-title"
            value={title}
            maxLength={200}
            onChange={(event) => {
              setTitle(event.target.value)
              setErrors((current) => ({
                ...current,
                title: "",
                form: "",
              }))
            }}
            placeholder="Enter announcement title"
            aria-invalid={Boolean(errors.title)}
            aria-describedby={
              errors.title ? "announcement-title-error" : undefined
            }
            className="h-10 bg-card"
          />
          {errors.title && (
            <p
              id="announcement-title-error"
              className="text-sm text-destructive"
            >
              {errors.title}
            </p>
          )}
        </div>

        <div className="grid gap-2">
          <Label htmlFor="announcement-description">
            Announcement Content
            <span aria-hidden="true" className="ml-1 text-destructive">
              *
            </span>{" "}
            <span className="font-normal text-muted-foreground">
              (required to publish)
            </span>
          </Label>
          <Textarea
            id="announcement-description"
            value={description}
            maxLength={100000}
            rows={6}
            onChange={(event) => {
              setDescription(event.target.value)
              setErrors((current) => ({
                ...current,
                content: "",
                form: "",
              }))
            }}
            placeholder="Write the announcement content"
            aria-invalid={Boolean(errors.content)}
            aria-describedby={
              errors.content ? "announcement-content-error" : undefined
            }
            className="min-h-32 resize-y bg-card"
          />
          {errors.content && (
            <p
              id="announcement-content-error"
              className="text-sm text-destructive"
            >
              {errors.content}
            </p>
          )}
        </div>

        <section className="space-y-4">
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
              onCheckedChange={setTargetAll}
            />
          </div>
          {!targetAll && (
            <div className="grid gap-3 md:grid-cols-3">
              <AudiencePicker
                label="User Roles"
                options={options.data?.roles ?? []}
                value={roleIds}
                onChange={setRoleIds}
              />
              <AudiencePicker
                label="Dzongkhags"
                options={options.data?.locations ?? []}
                value={locationIds}
                onChange={setLocationIds}
              />
              <AudiencePicker
                label="Schools / Institutions"
                options={options.data?.organizations ?? []}
                value={organizationIds}
                onChange={setOrganizationIds}
              />
            </div>
          )}
          {errors.audience && (
            <p className="text-sm text-destructive">{errors.audience}</p>
          )}
        </section>

        <section className="grid gap-2">
          <Label>Attachments (optional)</Label>
          <AttachmentPicker
            files={files}
            onChange={setFiles}
            progress={progress}
            disabled={mutation.isPending}
            maxSizeBytes={options.data?.attachment.max_size_bytes}
            mimeTypes={options.data?.attachment.mime_types}
          />
        </section>

        <div className="flex flex-wrap gap-3 border-t pt-5">
          {errors.form && (
            <p className="w-full text-sm text-destructive" role="alert">
              {errors.form}
            </p>
          )}
          <Button
            type="button"
            variant="outline"
            disabled={mutation.isPending}
            onClick={() => mutation.mutate("DRAFT")}
          >
            Save as Draft
          </Button>
          <Button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? "Saving…" : "Publish Announcement"}
          </Button>
        </div>
      </form>
    </main>
  )
}
