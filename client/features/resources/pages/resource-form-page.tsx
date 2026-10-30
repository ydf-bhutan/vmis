"use client"

import { useEffect, useRef, useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  Archive,
  ArrowLeft,
  Download,
  FileText,
  LibraryBig,
  RotateCcw,
} from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"

import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { PageTitle } from "@/components/page-title"
import { FileUploadPicker } from "@/components/file-upload-picker"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { Choice } from "@/features/locations/components/management-controls"
import {
  createResource,
  openResourceDownload,
  resourceAction,
  resourceAttachmentDownload,
  resourcePrimaryDownload,
  updateResource,
  uploadResourceFile,
} from "../api/resources-api"
import { ResourceStatusBadge } from "../components/resource-status-badge"
import {
  resourceKeys,
  useManagedResource,
  useResourceOptions,
} from "../hooks/use-resources"

const nameSchema = z
  .string()
  .trim()
  .min(1, "Resource name is required.")
  .max(200)

function today() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`
}

function formatFileSize(bytes: number) {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

export function ResourceFormPage({ resourceId }: { resourceId?: string }) {
  const editing = Boolean(resourceId)
  const access = usePermissions()
  const router = useRouter()
  const queryClient = useQueryClient()
  const options = useResourceOptions()
  const resource = useManagedResource(resourceId)
  const initialized = useRef<string | null>(null)
  const [name, setName] = useState("")
  const [categoryId, setCategoryId] = useState("")
  const [resourceDate, setResourceDate] = useState(today)
  const [description, setDescription] = useState("")
  const [accessAll, setAccessAll] = useState(true)
  const [roleIds, setRoleIds] = useState<string[]>([])
  const [files, setFiles] = useState<File[]>([])
  const [progress, setProgress] = useState<Record<string, number>>({})
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [confirmLifecycle, setConfirmLifecycle] = useState(false)

  useEffect(() => {
    if (!resource.data || initialized.current === resource.data.id) return
    initialized.current = resource.data.id
    setName(resource.data.name)
    setCategoryId(resource.data.category.id)
    setResourceDate(resource.data.resource_date)
    setDescription(resource.data.description)
    setAccessAll(resource.data.access_all)
    setRoleIds(resource.data.roles.map((role) => role.id))
  }, [resource.data])

  function validate() {
    const next: Record<string, string> = {}
    const nameResult = nameSchema.safeParse(name)
    if (!nameResult.success)
      next.name = nameResult.error.issues[0]?.message ?? "Invalid name."
    if (!categoryId) next.category = "Select a resource category."
    if (!resourceDate) next.date = "Select a valid date."
    if (!accessAll && roleIds.length === 0)
      next.access = "Select at least one access level."
    setErrors(next)
    return Object.keys(next).length === 0
  }

  const save = useMutation({
    mutationFn: async (requestedStatus?: "DRAFT" | "ACTIVE") => {
      if (!validate()) throw new Error("Please correct the highlighted fields.")
      const input = {
        name: name.trim(),
        resource_category_id: categoryId,
        resource_date: resourceDate,
        description,
        access_all: accessAll,
        role_ids: accessAll ? [] : roleIds,
      }
      if (!editing) {
        const attachmentFileIds: string[] = []
        for (const file of files) {
          const key = `${file.name}:${file.size}`
          attachmentFileIds.push(
            await uploadResourceFile(file, (value) =>
              setProgress((current) => ({ ...current, [key]: value }))
            )
          )
        }
        return createResource({
          ...input,
          action: requestedStatus ?? "ACTIVE",
          attachment_file_ids: attachmentFileIds,
        })
      }
      const attachmentFileIds: string[] = []
      for (const file of files) {
        const key = `${file.name}:${file.size}`
        attachmentFileIds.push(
          await uploadResourceFile(file, (value) =>
            setProgress((current) => ({ ...current, [key]: value }))
          )
        )
      }
      return updateResource(resourceId!, {
        ...input,
        status: requestedStatus,
        attachment_file_ids: attachmentFileIds,
      })
    },
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: resourceKeys.all })
      toast.success(
        saved.status === "DRAFT"
          ? "Resource saved as draft."
          : editing
            ? "Resource updated."
            : "Resource created."
      )
      router.push("/dashboard/resources")
    },
    onError: (error) => toast.error(error.message),
  })

  const lifecycle = useMutation({
    mutationFn: () =>
      resourceAction(
        resourceId!,
        resource.data?.status === "ARCHIVED" ? "restore" : "archive"
      ),
    onSuccess: async (saved) => {
      setConfirmLifecycle(false)
      toast.success(
        saved.status === "ARCHIVED"
          ? "Resource archived."
          : "Resource restored."
      )
      await queryClient.invalidateQueries({ queryKey: resourceKeys.all })
    },
    onError: (error) => toast.error(error.message),
  })

  const download = useMutation({
    mutationFn: (attachmentId?: string) =>
      attachmentId
        ? resourceAttachmentDownload(resourceId!, attachmentId)
        : resourcePrimaryDownload(resourceId!),
    onSuccess: (data) => openResourceDownload(data.download_url),
    onError: (error) => toast.error(error.message),
  })

  if (options.isPending || (editing && resource.isPending)) {
    return (
      <main className="mx-auto w-full max-w-5xl space-y-5 p-5 sm:p-7 lg:p-8">
        <Skeleton className="h-9 w-32" />
        <Skeleton className="h-16 w-64" />
        <Skeleton className="h-[620px] w-full" />
      </main>
    )
  }
  if (options.isError || (editing && resource.isError)) {
    const error = options.error ?? resource.error
    return (
      <main className="mx-auto w-full max-w-5xl p-5 sm:p-7 lg:p-8">
        <div role="alert" className="rounded-lg border bg-card p-5">
          <p>{error?.message}</p>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() => {
              void options.refetch()
              if (editing) void resource.refetch()
            }}
          >
            Retry
          </Button>
        </div>
      </main>
    )
  }

  const record = resource.data
  const archived = record?.status === "ARCHIVED"
  const busy = save.isPending || lifecycle.isPending
  const activeRoles = options.data?.roles ?? []
  const roleOptions = [
    ...activeRoles,
    ...(record?.roles
      .filter((role) => !activeRoles.some((active) => active.id === role.id))
      .map((role) => ({ ...role, name: `${role.name} (inactive)` })) ?? []),
  ]
  const activeCategories = options.data?.categories ?? []
  const categoryOptions = [
    ...activeCategories,
    ...(record &&
    !activeCategories.some((category) => category.id === record.category.id)
      ? [{ ...record.category, name: `${record.category.name} (inactive)` }]
      : []),
  ]

  function toggleRole(roleId: string, roleCode?: string | null) {
    setAccessAll(false)
    setRoleIds((current) => {
      if (current.includes(roleId)) return current.filter((id) => id !== roleId)
      if (roleCode === "ADMIN") return [roleId]
      const adminId = roleOptions.find((role) => role.code === "ADMIN")?.id
      return [...current.filter((id) => id !== adminId), roleId]
    })
  }

  return (
    <main className="mx-auto w-full max-w-5xl p-5 sm:p-7 lg:p-8">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/resources" />}
        variant="outline"
        size="sm"
      >
        <ArrowLeft className="size-4" /> Back
      </Button>

      <div className="mt-5 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <PageTitle icon={LibraryBig}>
            {" "}
            {editing ? "Edit Resource" : "Add Resource"}
          </PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {editing
              ? "Update the resource and its attachments."
              : "Add a new reference or learning resource."}
          </p>
        </div>
        {record?.attachments.length ? (
          <Button
            variant="outline"
            disabled={download.isPending}
            onClick={() => download.mutate(undefined)}
          >
            <Download className="size-4" /> Download Resource
          </Button>
        ) : null}
      </div>

      {record && (
        <div className="mt-5">
          <ResourceStatusBadge status={record.status} />
        </div>
      )}

      <form
        className="mt-7 space-y-7"
        onSubmit={(event) => {
          event.preventDefault()
          save.mutate(editing ? undefined : "ACTIVE")
        }}
      >
        <fieldset
          disabled={archived || busy}
          className="space-y-7 disabled:opacity-70"
        >
          <div className="grid gap-2">
            <Label htmlFor="resource-name">Resource Name *</Label>
            <Input
              id="resource-name"
              value={name}
              maxLength={200}
              onChange={(event) => setName(event.target.value)}
              placeholder="Enter a Resource name"
              aria-invalid={Boolean(errors.name)}
              aria-describedby={errors.name ? "resource-name-error" : undefined}
              className="bg-card"
            />
            {errors.name && (
              <p id="resource-name-error" className="text-sm text-destructive">
                {errors.name}
              </p>
            )}
          </div>

          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <Choice
                id="resource-category"
                label="Resource Category"
                required
                value={categoryId}
                onChange={setCategoryId}
                placeholder="Select a category"
                options={categoryOptions.map((category) => ({
                  value: category.id,
                  label: category.name,
                }))}
              />
              {errors.category && (
                <p className="mt-2 text-sm text-destructive">
                  {errors.category}
                </p>
              )}
            </div>
            <div className="grid gap-2">
              <Label htmlFor="resource-date">Date *</Label>
              <Calendar
                id="resource-date"
                value={resourceDate}
                onValueChange={setResourceDate}
                onManualError={(message) =>
                  setErrors((current) => ({ ...current, date: message ?? "" }))
                }
                aria-invalid={Boolean(errors.date)}
                aria-describedby={
                  errors.date ? "resource-date-error" : undefined
                }
                placeholder="Select a date"
                triggerLabel="Open resource date calendar"
                helperText="Choose the resource date"
              />
              {errors.date && (
                <p
                  id="resource-date-error"
                  className="text-sm text-destructive"
                >
                  {errors.date}
                </p>
              )}
            </div>
          </div>

          <section
            className="space-y-3"
            aria-labelledby="resource-access-label"
          >
            <Label id="resource-access-label">Access Level *</Label>
            <div className="grid gap-3 rounded-lg border bg-card p-4 sm:grid-cols-2 lg:grid-cols-3">
              <label className="flex items-center gap-2 text-sm">
                <Checkbox
                  checked={accessAll}
                  onCheckedChange={(checked) => {
                    setAccessAll(checked === true)
                    if (checked) setRoleIds([])
                  }}
                />
                Everyone
              </label>
              {roleOptions.map((role) => (
                <label
                  key={role.id}
                  className="flex items-center gap-2 text-sm"
                >
                  <Checkbox
                    checked={!accessAll && roleIds.includes(role.id)}
                    onCheckedChange={() => toggleRole(role.id, role.code)}
                  />
                  {role.code === "ADMIN" ? "Admin Only" : role.name}
                </label>
              ))}
            </div>
            {errors.access && (
              <p className="text-sm text-destructive">{errors.access}</p>
            )}
          </section>

          <div className="grid gap-2">
            <Label htmlFor="resource-description">Resource Description</Label>
            <Textarea
              id="resource-description"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Describe what this resource contains..."
              maxLength={100000}
              rows={6}
              className="resize-y bg-card"
            />
          </div>

          {record?.attachments.length ? (
            <section className="space-y-3">
              <Label>Existing Attachments</Label>
              <ul className="space-y-2">
                {record.attachments.map((attachment) => (
                  <li
                    key={attachment.id}
                    className="flex items-center gap-3 rounded-lg border bg-card px-3 py-2"
                  >
                    <FileText className="size-4 shrink-0" />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">
                        {attachment.file_name}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {attachment.mime_type} ·{" "}
                        {formatFileSize(attachment.file_size)}
                      </p>
                    </div>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Download ${attachment.file_name}`}
                      disabled={download.isPending}
                      onClick={() => download.mutate(attachment.id)}
                    >
                      <Download className="size-4" />
                    </Button>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          {access.can("files.upload") && (
            <section className="grid gap-2">
              <Label>{editing ? "Upload New File" : "Upload Attachment"}</Label>
              <FileUploadPicker
                files={files}
                onChange={setFiles}
                progress={progress}
                disabled={busy}
                maxSizeBytes={options.data?.attachment.max_size_bytes}
                mimeTypes={options.data?.attachment.mime_types ?? []}
                accept=".pdf,.mp3,.m4a,.ogg,.mp4,.mov,.webm,application/pdf,audio/mpeg,audio/mp4,audio/ogg,video/mp4,video/quicktime,video/webm"
                typeDescription="PDF, Audio, or Video"
              />
            </section>
          )}
        </fieldset>

        {editing && access.can("resources.archive") && (
          <section className="rounded-lg border bg-card p-5">
            <h2 className="font-semibold">
              {archived ? "Restore Resource" : "Archive Resource"}
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              {archived
                ? "Restore this resource to the status it had before archiving."
                : "Archived resources are removed from the active library but kept for records and future reference."}
            </p>
            <Button
              type="button"
              variant={archived ? "outline" : "destructive"}
              className="mt-4"
              disabled={busy}
              onClick={() => setConfirmLifecycle(true)}
            >
              {archived ? (
                <RotateCcw className="size-4" />
              ) : (
                <Archive className="size-4" />
              )}
              {archived ? "Restore Resource" : "Archive Resource"}
            </Button>
          </section>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-5">
          <div>
            {!editing && (
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => save.mutate("DRAFT")}
              >
                Save as Draft
              </Button>
            )}
            {editing && record?.status === "DRAFT" && (
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => save.mutate("ACTIVE")}
              >
                Publish Resource
              </Button>
            )}
          </div>
          <div className="flex gap-2">
            <Button
              nativeButton={false}
              render={<Link href="/dashboard/resources" />}
              type="button"
              variant="outline"
              disabled={busy}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={busy || archived}>
              {busy ? "Saving…" : editing ? "Save Changes" : "Create"}
            </Button>
          </div>
        </div>
      </form>

      <AlertDialog
        open={confirmLifecycle}
        onOpenChange={(open) => !open && setConfirmLifecycle(false)}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              {archived ? "Restore Resource?" : "Archive Resource?"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {archived
                ? "The resource will return to its previous status."
                : "The resource will no longer appear in the active library."}
            </AlertDialogDescription>
            <div className="mt-5 flex justify-end gap-2">
              <Button
                variant="outline"
                onClick={() => setConfirmLifecycle(false)}
              >
                Cancel
              </Button>
              <Button
                variant={archived ? "default" : "destructive"}
                disabled={lifecycle.isPending}
                onClick={() => lifecycle.mutate()}
              >
                {lifecycle.isPending
                  ? "Saving…"
                  : archived
                    ? "Restore Resource"
                    : "Archive Resource"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </main>
  )
}
