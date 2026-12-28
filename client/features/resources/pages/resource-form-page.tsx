"use client"

import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft,
  Download,
  FileText,
  LibraryBig,
  Globe,
  Play,
  RotateCcw,
  Trash2,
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
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { Calendar } from "@/components/ui/calendar"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { Choice } from "@/features/locations/components/management-controls"
import { ApiError, isTransientApiError } from "@/lib/api/http"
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
import { DeleteResourceDialog } from "../components/delete-resource-dialog"
import { publicResourceKeys } from "../hooks/use-public-resources"
import { extractYouTubeVideoId } from "../lib/youtube"
import {
  resourceKeys,
  useManagedResource,
  useResourceOptions,
} from "../hooks/use-resources"

const detailsSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, "Enter a resource name.")
    .max(200, "Use 200 characters or fewer."),
  category: z.string().min(1, "Select a resource category."),
  date: z.iso.date({ error: "Select a valid resource date." }),
  description: z.string().max(100000, "The description is too long."),
  youtube: z
    .string()
    .max(2048, "The video link is too long.")
    .refine(
      (value) => !value || Boolean(extractYouTubeVideoId(value)),
      "Enter a valid YouTube video link."
    ),
})

function today() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`
}

function formatFileSize(bytes: number) {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

function ResourceFormHeading({
  editing,
  action,
}: {
  editing: boolean
  action?: ReactNode
}) {
  return (
    <>
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/resources" />}
        variant="outline"
      >
        <ArrowLeft className="size-4" /> Back
      </Button>
      <div className="mt-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <PageTitle icon={LibraryBig}>
            {editing ? "Edit resource" : "Add resource"}
          </PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {editing
              ? "Update the details, materials, and audience for this resource."
              : "Share a document or video with the people who need it."}
          </p>
        </div>
        {action}
      </div>
    </>
  )
}

type MaterialType = "DOCUMENTS" | "VIDEO" | "PLATFORM"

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
  const [youtubeUrl, setYoutubeUrl] = useState("")
  const [platformUrl, setPlatformUrl] = useState("")
  const [materialType, setMaterialType] = useState<MaterialType>("DOCUMENTS")
  const [dateInputError, setDateInputError] = useState("")
  const [accessAll, setAccessAll] = useState(true)
  const [isPublic, setIsPublic] = useState(false)
  const [roleIds, setRoleIds] = useState<string[]>([])
  const [files, setFiles] = useState<File[]>([])
  const [progress, setProgress] = useState<Record<string, number>>({})
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [confirmLifecycle, setConfirmLifecycle] = useState(false)
  const uploadedFiles = useRef(new Map<File, string>())
  const activeUpload = useRef<AbortController | null>(null)

  useEffect(() => () => activeUpload.current?.abort(), [resourceId])

  const values = {
    name,
    categoryId,
    resourceDate,
    description,
    youtubeUrl,
    platformUrl,
    materialType,
    accessAll,
    isPublic,
    roleIds,
    files,
  }
  const applyValues = useCallback((next: typeof values) => {
    setName(next.name)
    setCategoryId(next.categoryId)
    setResourceDate(next.resourceDate)
    setDescription(next.description)
    setYoutubeUrl(next.youtubeUrl)
    setPlatformUrl(next.platformUrl)
    setMaterialType(next.materialType)
    setAccessAll(next.accessAll)
    setIsPublic(next.isPublic)
    setRoleIds(next.roleIds)
    setFiles(next.files)
    setErrors({})
    setDateInputError("")
  }, [])
  const changes = useFormChanges(values, applyValues)
  const { markSaved } = changes

  useLayoutEffect(() => {
    if (!resource.data || initialized.current === resource.data.id) return
    initialized.current = resource.data.id
    setProgress({})
    uploadedFiles.current.clear()
    const loaded = {
      name: resource.data.name,
      categoryId: resource.data.category.id,
      resourceDate: resource.data.resource_date,
      description: resource.data.description,
      youtubeUrl: resource.data.youtube_video_id
        ? `https://www.youtube.com/watch?v=${resource.data.youtube_video_id}`
        : "",
      platformUrl: resource.data.learning_platform_url ?? "",
      materialType: (resource.data.learning_platform_url &&
      !resource.data.attachments.length
        ? "PLATFORM"
        : resource.data.youtube_video_id && !resource.data.attachments.length
          ? "VIDEO"
          : "DOCUMENTS") as MaterialType,
      accessAll: resource.data.access_all,
      isPublic: resource.data.is_public,
      roleIds: resource.data.roles.map((role) => role.id),
      files: [],
    }
    applyValues(loaded)
    markSaved(loaded)
  }, [resource.data, applyValues, markSaved])

  function validate() {
    const next: Record<string, string> = {}
    const parsed = detailsSchema.safeParse({
      name,
      category: categoryId,
      date: resourceDate,
      description,
      youtube: materialType === "VIDEO" ? youtubeUrl.trim() : "",
    })
    if (!parsed.success)
      for (const issue of parsed.error.issues) {
        const field = String(issue.path[0])
        next[field] ??= issue.message
      }
    if (dateInputError) next.date = dateInputError
    if (materialType === "VIDEO" && !youtubeUrl.trim())
      next.youtube = "Enter a YouTube video link."
    if (materialType === "PLATFORM") {
      try {
        const value = platformUrl.trim()
        const url = new URL(value)
        if (
          url.protocol !== "https:" ||
          url.username ||
          url.password ||
          /[\s\\]/.test(value)
        )
          throw new Error()
      } catch {
        next.platform = "Enter a valid HTTPS learning platform link."
      }
    }
    if (!accessAll && roleIds.length === 0)
      next.access = "Select at least one access level."
    setErrors(next)
    return Object.keys(next).length === 0
  }

  const save = useMutation({
    mutationFn: async ({
      requestedStatus,
      signal,
    }: {
      requestedStatus?: "DRAFT" | "ACTIVE"
      signal: AbortSignal
    }) => {
      if (!validate()) throw new Error("Please correct the highlighted fields.")
      const input = {
        name: name.trim(),
        resource_category_id: categoryId,
        resource_date: resourceDate,
        description,
        youtube_url: materialType === "VIDEO" ? youtubeUrl.trim() : null,
        learning_platform_url:
          materialType === "PLATFORM" ? platformUrl.trim() : null,
        access_all: accessAll,
        is_public: isPublic,
        role_ids: accessAll ? [] : roleIds,
      }
      const attachmentFileIds: string[] = []
      for (const file of materialType === "DOCUMENTS" ? files : []) {
        const key = `${file.name}:${file.size}`
        let fileId = uploadedFiles.current.get(file)
        if (!fileId) {
          fileId = await uploadResourceFile(
            file,
            (value) => setProgress((current) => ({ ...current, [key]: value })),
            signal
          )
          uploadedFiles.current.set(file, fileId)
        }
        attachmentFileIds.push(fileId)
      }
      if (!editing)
        return createResource(
          {
            ...input,
            action: requestedStatus ?? "ACTIVE",
            attachment_file_ids: attachmentFileIds,
          },
          signal
        )
      return updateResource(
        resourceId!,
        {
          ...input,
          status: requestedStatus,
          attachment_file_ids: attachmentFileIds,
        },
        signal
      )
    },
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: resourceKeys.all })
      await queryClient.invalidateQueries({ queryKey: publicResourceKeys.all })
      toast.success(
        saved.status === "DRAFT"
          ? "Resource saved as draft."
          : editing
            ? "Resource updated."
            : "Resource created."
      )
    },
    onError: (error) => {
      if (error.name === "AbortError") return
      const fields: Record<string, string> = {
        name: "name",
        resource_category_id: "category",
        resource_date: "date",
        description: "description",
        youtube_url: "youtube",
        learning_platform_url: "platform",
        role_ids: "access",
        access_all: "access",
        is_public: "access",
        attachment_file_ids: "materials",
      }
      const next: Record<string, string> = { form: error.message }
      if (error instanceof ApiError)
        for (const issue of error.validationErrors) {
          const field = issue.loc.find(
            (part) => typeof part === "string" && fields[part]
          )
          if (typeof field === "string") next[fields[field]] ??= issue.msg
        }
      setErrors((current) => ({ ...current, ...next }))
      toast.error(error.message)
    },
    onSettled: (_data, _error, variables) => {
      if (activeUpload.current?.signal === variables.signal)
        activeUpload.current = null
    },
  })

  const [confirmDelete, setConfirmDelete] = useState(false)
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
      await queryClient.invalidateQueries({ queryKey: publicResourceKeys.all })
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
      <main
        aria-busy="true"
        className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8"
      >
        <ResourceFormHeading editing={editing} />
        {editing && <Skeleton className="mt-5 h-5 w-16" />}
        <div className="mt-7 space-y-5">
          <div className="grid gap-2">
            <Label>Resource name *</Label>
            <Skeleton className="h-8 w-full" />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            {["Category *", "Resource date *"].map((label) => (
              <div key={label} className="grid gap-2">
                <Label>{label}</Label>
                <Skeleton className="h-8 w-full" />
              </div>
            ))}
          </div>
          <div className="grid gap-2">
            <Label>Description</Label>
            <Skeleton className="h-32 w-full" />
          </div>
        </div>
      </main>
    )
  }
  if (
    (options.isError &&
      (!options.data || !isTransientApiError(options.error))) ||
    (editing &&
      resource.isError &&
      (!resource.data || !isTransientApiError(resource.error)))
  ) {
    const error = options.error ?? resource.error
    return (
      <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
        <ResourceFormHeading editing={editing} />
        <div role="alert" className="mt-7 rounded-lg border bg-card p-5">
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

  function submitResource(status?: "DRAFT" | "ACTIVE") {
    if (busy || archived || activeUpload.current) return
    const operation = new AbortController()
    activeUpload.current = operation
    save.mutate(
      { requestedStatus: status, signal: operation.signal },
      {
        onSuccess: () => router.push("/dashboard/resources"),
      }
    )
  }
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
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-8">
      <ResourceFormHeading
        editing={editing}
        action={
          record?.attachments.length ? (
            <Button
              variant="outline"
              disabled={download.isPending}
              onClick={() => download.mutate(undefined)}
            >
              <Download className="size-4" /> Download Resource
            </Button>
          ) : null
        }
      />

      {record && (
        <div className="mt-5">
          <ResourceStatusBadge status={record.status} />
        </div>
      )}

      <form
        noValidate
        className="mt-7 space-y-7"
        onSubmit={(event) => {
          event.preventDefault()
          submitResource(editing ? undefined : "ACTIVE")
        }}
      >
        {errors.form && (
          <p role="alert" className="text-sm text-destructive">
            {errors.form}
          </p>
        )}
        <fieldset
          disabled={archived || busy}
          className="min-w-0 space-y-8 disabled:opacity-70"
        >
          <section aria-label="Resource information" className="space-y-5">
            <div className="grid gap-2">
              <Label htmlFor="resource-name">Resource name *</Label>
              <Input
                id="resource-name"
                value={name}
                maxLength={200}
                onChange={(event) => setName(event.target.value)}
                placeholder="Give this resource a clear name"
                aria-required="true"
                aria-invalid={Boolean(errors.name)}
                aria-describedby={
                  errors.name ? "resource-name-error" : undefined
                }
                className="bg-card"
              />
              {errors.name && (
                <p
                  id="resource-name-error"
                  className="text-sm text-destructive"
                >
                  {errors.name}
                </p>
              )}
            </div>
            <div className="grid items-start gap-5 sm:grid-cols-2">
              <Choice
                id="resource-category"
                label="Category"
                required
                value={categoryId}
                onChange={setCategoryId}
                placeholder="Select a category"
                error={errors.category}
                options={categoryOptions.map((category) => ({
                  value: category.id,
                  label: category.name,
                }))}
              />
              <div className="grid min-w-0 content-start gap-2">
                <Label htmlFor="resource-date">Resource date *</Label>
                <Calendar
                  id="resource-date"
                  value={resourceDate}
                  onValueChange={(value) => {
                    setResourceDate(value)
                    setDateInputError("")
                  }}
                  onManualError={(message) => setDateInputError(message ?? "")}
                  aria-invalid={Boolean(errors.date || dateInputError)}
                  aria-describedby={
                    errors.date || dateInputError
                      ? "resource-date-error"
                      : undefined
                  }
                  triggerLabel="Open resource date calendar"
                  helperText="Choose the resource date"
                />
                {(errors.date || dateInputError) && (
                  <p
                    id="resource-date-error"
                    className="text-sm text-destructive"
                  >
                    {dateInputError || errors.date}
                  </p>
                )}
              </div>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="resource-description">
                Description{" "}
                <span className="font-normal text-muted-foreground">
                  (optional)
                </span>
              </Label>
              <Textarea
                id="resource-description"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                placeholder="Explain what people will find or learn from this resource"
                maxLength={100000}
                rows={4}
                aria-invalid={Boolean(errors.description)}
                aria-describedby={
                  errors.description ? "resource-description-error" : undefined
                }
                className="resize-y bg-card"
              />
              {errors.description && (
                <p
                  id="resource-description-error"
                  className="text-sm text-destructive"
                >
                  {errors.description}
                </p>
              )}
            </div>
          </section>

          <section
            aria-labelledby="resource-materials-heading"
            className="space-y-5 border-t pt-6"
          >
            <div className="space-y-1">
              <h2
                id="resource-materials-heading"
                className="text-base font-semibold"
              >
                Materials
              </h2>
              <p className="text-sm text-muted-foreground">
                Choose one format for this resource.
              </p>
            </div>
            <RadioGroup
              value={materialType}
              onValueChange={(value) => {
                if (
                  value === "DOCUMENTS" ||
                  value === "VIDEO" ||
                  value === "PLATFORM"
                )
                  setMaterialType(value)
              }}
              aria-label="Resource format"
              className="flex flex-wrap gap-x-8 gap-y-4"
            >
              <Label
                htmlFor="resource-format-documents"
                className="flex cursor-pointer items-center gap-2"
              >
                <RadioGroupItem
                  id="resource-format-documents"
                  value="DOCUMENTS"
                  disabled={busy || archived}
                />
                <FileText
                  className="size-4 text-muted-foreground"
                  aria-hidden="true"
                />{" "}
                Documents
              </Label>
              <Label
                htmlFor="resource-format-video"
                className="flex items-center gap-2 has-disabled:opacity-50"
              >
                <RadioGroupItem
                  id="resource-format-video"
                  value="VIDEO"
                  disabled={
                    busy || archived || Boolean(record?.attachments.length)
                  }
                />
                <Play
                  className="size-4 text-muted-foreground"
                  aria-hidden="true"
                />{" "}
                YouTube video
              </Label>
              <Label
                htmlFor="resource-format-platform"
                className="flex items-center gap-2 has-disabled:opacity-50"
              >
                <RadioGroupItem
                  id="resource-format-platform"
                  value="PLATFORM"
                  disabled={
                    busy || archived || Boolean(record?.attachments.length)
                  }
                />
                <Globe
                  className="size-4 text-muted-foreground"
                  aria-hidden="true"
                />
                Learning platform
              </Label>
            </RadioGroup>
            {Boolean(record?.attachments.length) && (
              <p className="text-sm text-muted-foreground">
                This resource already contains documents. To share a video or
                learning platform, add a separate resource.
              </p>
            )}
            {Boolean(record?.attachments.length && record.youtube_video_id) && (
              <p className="text-sm text-muted-foreground">
                Saving this resource as documents will remove its existing
                YouTube link.
              </p>
            )}

            {materialType === "PLATFORM" ? (
              <div className="grid gap-2">
                <Label htmlFor="resource-platform-url">
                  Learning platform link *
                </Label>
                <Input
                  id="resource-platform-url"
                  type="url"
                  inputMode="url"
                  value={platformUrl}
                  maxLength={2048}
                  onChange={(event) => setPlatformUrl(event.target.value)}
                  placeholder="https://example.com/course"
                  aria-required="true"
                  aria-invalid={Boolean(errors.platform)}
                  aria-describedby={
                    errors.platform ? "resource-platform-error" : undefined
                  }
                  className="bg-card"
                />
                {errors.platform && (
                  <p
                    id="resource-platform-error"
                    className="text-sm text-destructive"
                    role="alert"
                  >
                    {errors.platform}
                  </p>
                )}
              </div>
            ) : materialType === "VIDEO" ? (
              <div className="grid gap-2">
                <Label htmlFor="resource-youtube-url">
                  YouTube video link *
                </Label>
                <Input
                  id="resource-youtube-url"
                  inputMode="url"
                  value={youtubeUrl}
                  maxLength={2048}
                  onChange={(event) => setYoutubeUrl(event.target.value)}
                  placeholder="https://www.youtube.com/watch?v=..."
                  aria-required="true"
                  aria-invalid={Boolean(errors.youtube)}
                  aria-describedby={
                    errors.youtube
                      ? "resource-youtube-help resource-youtube-error"
                      : "resource-youtube-help"
                  }
                  className="bg-card"
                />
                <p
                  id="resource-youtube-help"
                  className="text-sm text-muted-foreground"
                >
                  Use a public or unlisted YouTube video with embedding enabled.
                </p>
                {errors.youtube && (
                  <p
                    id="resource-youtube-error"
                    className="text-sm text-destructive"
                    role="alert"
                  >
                    {errors.youtube}
                  </p>
                )}
              </div>
            ) : (
              <div className="space-y-5">
                {record?.attachments.length ? (
                  <div className="space-y-2">
                    <h3 className="text-sm font-medium">Saved documents</h3>
                    <ul className="divide-y">
                      {record.attachments.map((attachment) => (
                        <li
                          key={attachment.id}
                          className="flex items-center gap-3 py-3"
                        >
                          <FileText
                            className="size-4 shrink-0 text-muted-foreground"
                            aria-hidden="true"
                          />
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-sm font-medium">
                              {attachment.file_name}
                            </p>
                            <p className="text-xs text-muted-foreground">
                              {attachment.mime_type === "application/pdf"
                                ? "PDF document"
                                : attachment.mime_type ===
                                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                                  ? "Word document"
                                  : attachment.mime_type ===
                                      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                                    ? "Excel spreadsheet"
                                    : attachment.mime_type ===
                                        "application/vnd.openxmlformats-officedocument.presentationml.presentation"
                                      ? "PowerPoint presentation"
                                      : "Document"}{" "}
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
                            <Download aria-hidden="true" />
                          </Button>
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                {access.can("files.upload") ? (
                  <div className="space-y-2">
                    <p className="text-sm font-medium">
                      {record?.attachments.length
                        ? "Add documents"
                        : "Documents"}{" "}
                      <span className="font-normal text-muted-foreground">
                        (optional)
                      </span>
                    </p>
                    <FileUploadPicker
                      files={files}
                      onChange={setFiles}
                      progress={progress}
                      disabled={busy || archived}
                      maxSizeBytes={options.data?.attachment.max_size_bytes}
                      mimeTypes={options.data?.attachment.mime_types ?? []}
                      accept=".pdf,.docx,.xlsx,.pptx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.openxmlformats-officedocument.presentationml.presentation"
                      typeDescription="PDF, Word (.docx), Excel (.xlsx), or PowerPoint (.pptx) documents"
                    />
                  </div>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    Your account does not have permission to upload documents.
                  </p>
                )}
              </div>
            )}
            {errors.materials && (
              <p role="alert" className="text-sm text-destructive">
                {errors.materials}
              </p>
            )}
          </section>

          <section
            aria-labelledby="resource-audience-heading"
            className="space-y-4 border-t pt-6"
          >
            <div className="space-y-1">
              <h2
                id="resource-audience-heading"
                className="text-base font-semibold"
              >
                Who can view this resource?
              </h2>
              <p className="text-sm text-muted-foreground">
                Public resources appear on the website and can be viewed and
                downloaded without signing in.
              </p>
            </div>
            <RadioGroup
              value={isPublic ? "PUBLIC" : accessAll ? "EVERYONE" : "ROLES"}
              onValueChange={(value) => {
                setIsPublic(value === "PUBLIC")
                setAccessAll(value !== "ROLES")
                if (value !== "ROLES") setRoleIds([])
              }}
              aria-label="Resource audience"
              className="flex flex-wrap gap-x-8 gap-y-4"
            >
              <Label
                htmlFor="resource-access-public"
                className="flex cursor-pointer items-center gap-2"
              >
                <RadioGroupItem
                  id="resource-access-public"
                  value="PUBLIC"
                  disabled={busy || archived}
                />
                Public
              </Label>
              <Label
                htmlFor="resource-access-everyone"
                className="flex cursor-pointer items-center gap-2"
              >
                <RadioGroupItem
                  id="resource-access-everyone"
                  value="EVERYONE"
                  disabled={busy || archived}
                />
                Everyone in VMIS
              </Label>
              <Label
                htmlFor="resource-access-roles"
                className="flex cursor-pointer items-center gap-2"
              >
                <RadioGroupItem
                  id="resource-access-roles"
                  value="ROLES"
                  disabled={busy || archived}
                />
                Selected roles
              </Label>
            </RadioGroup>
            <p className="text-sm text-muted-foreground">
              {isPublic
                ? "Only active resources appear publicly. Check that your materials are suitable for anyone to access."
                : "This resource stays inside VMIS and requires sign-in."}
            </p>
            {!accessAll && (
              <div className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-2">
                  {roleOptions.map((role) => (
                    <Label
                      key={role.id}
                      className="flex cursor-pointer items-center gap-2 text-sm"
                    >
                      <Checkbox
                        checked={roleIds.includes(role.id)}
                        onCheckedChange={() => toggleRole(role.id, role.code)}
                        disabled={busy || archived}
                      />
                      {role.code === "ADMIN" ? "Admin only" : role.name}
                    </Label>
                  ))}
                </div>
                <p className="text-xs text-muted-foreground">
                  Admin only cannot be combined with other roles.
                </p>
              </div>
            )}
            {errors.access && (
              <p role="alert" className="text-sm text-destructive">
                {errors.access}
              </p>
            )}
          </section>
        </fieldset>

        {editing && archived && access.can("resources.archive") && (
          <section className="space-y-3 border-t pt-5">
            <h2 className="text-base font-semibold">Restore Resource</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Restore this resource to the status it had before archiving.
            </p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() => setConfirmLifecycle(true)}
            >
              <RotateCcw className="size-4" />
              Restore Resource
            </Button>
          </section>
        )}

        {editing && access.can("resources.delete") && (
          <div className="border-t pt-5">
            <Button
              type="button"
              variant="destructive"
              disabled={busy}
              onClick={() => setConfirmDelete(true)}
            >
              <Trash2 /> Delete resource
            </Button>
          </div>
        )}
        <FormActions
          extra={
            record?.status === "DRAFT" &&
            !changes.dirty && (
              <Button
                type="button"
                disabled={busy}
                onClick={() => submitResource("ACTIVE")}
              >
                Publish resource
              </Button>
            )
          }
          changes={changes}
          editing={editing}
          pending={busy}
          saved={save.isSuccess}
          disabled={archived}
          submitLabel="Save changes"
          secondary={
            record?.status === "DRAFT" && (
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => submitResource("ACTIVE")}
              >
                Save and publish
              </Button>
            )
          }
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-5">
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => submitResource("DRAFT")}
            >
              Save draft
            </Button>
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
              <Button type="submit" disabled={busy} loading={save.isPending}>
                {busy ? "Saving..." : "Publish resource"}
              </Button>
            </div>
          </div>
        </FormActions>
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
      <DeleteResourceDialog
        resource={confirmDelete && record ? record : null}
        onClose={() => setConfirmDelete(false)}
        onDeleted={() => router.push("/dashboard/resources")}
      />
    </main>
  )
}
