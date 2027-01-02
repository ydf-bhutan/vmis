"use client"

import { useRef, useState, type FormEvent, type ReactNode } from "react"
import { useRouter } from "next/navigation"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { BookOpenText, FileText, PencilLine } from "lucide-react"
import { toast } from "sonner"
import { FileUploadPicker } from "@/components/file-upload-picker"
import { FormActions } from "@/components/form-actions"
import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Switch } from "@/components/ui/switch"
import { AudiencePicker } from "@/features/announcements/components/audience-picker"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { Choice } from "@/features/locations/components/management-controls"
import { useFormChanges } from "@/hooks/use-form-changes"
import {
  addKnowledgeVersion,
  createKnowledge,
  updateKnowledge,
  uploadKnowledgeFile,
} from "../api/knowledge-api"
import { knowledgeKeys } from "../hooks/use-knowledge"
import { acceptedFiles, fileType, titleFromFile } from "../lib/files"
import type {
  KnowledgeDocument,
  KnowledgeKind,
  KnowledgeOptions,
  KnowledgeSource,
} from "../types/knowledge"
import { TextEditor } from "./text-editor"

const base = "/dashboard/knowledge-base"
const MAX_ARTICLE = 200_000

/** `record` switches the form to editing; `article` is its newest text. */
export function KnowledgeForm({
  options,
  record,
  article = "",
}: {
  options: KnowledgeOptions
  record?: KnowledgeDocument
  article?: string
}) {
  const router = useRouter()
  const client = useQueryClient()
  // What this edit started from, so it never overwrites someone else's version.
  const [opened] = useState({ version: record?.latest_version.id, article })
  const [kind, setKind] = useState<KnowledgeKind>(record?.kind ?? "FILE")
  const [files, setFiles] = useState<File[]>([])
  const [content, setContent] = useState(article)
  const [title, setTitle] = useState(record?.title ?? "")
  const [category, setCategory] = useState(record?.category ?? "")
  const [everyone, setEveryone] = useState(record?.access_all ?? true)
  const [roleIds, setRoleIds] = useState(
    record?.roles.map((role) => role.id) ?? []
  )
  const [reviewDate, setReviewDate] = useState(record?.review_date ?? "")
  const [dateError, setDateError] = useState("")
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [progress, setProgress] = useState<Record<string, number>>({})
  // Saving again after an error does not send the same file twice.
  const uploaded = useRef<{ file: File; id: string } | null>(null)
  const clear = (key: string) =>
    setErrors((current) => ({ ...current, [key]: "" }))

  const changes = useFormChanges(
    { files, content, title, category, everyone, roleIds, reviewDate },
    (values) => {
      setFiles(values.files)
      setContent(values.content)
      setTitle(values.title)
      setCategory(values.category)
      setEveryone(values.everyone)
      setRoleIds(values.roleIds)
      setReviewDate(values.reviewDate)
      setDateError("")
      setErrors({})
    }
  )

  function validate() {
    const next: Record<string, string> = {}
    if (title.trim().length < 3)
      next.title = "Enter a title of at least 3 characters."
    if (!category) next.category = "Choose a category."
    if (!everyone && !roleIds.length) next.roles = "Choose at least one role."
    if (!record && kind === "FILE" && !files.length)
      next.file = "Choose a file to upload."
    if (kind === "ARTICLE" && content.trim().length < 20)
      next.content = "Write at least 20 characters."
    if (kind === "ARTICLE" && content.trim().length > MAX_ARTICLE)
      next.content =
        "This article is too long. Split it into articles of up to 200,000 characters."
    setErrors(next)
    return !Object.keys(next).length && !dateError
  }

  async function source(): Promise<KnowledgeSource | null> {
    if (kind === "ARTICLE")
      return record && content.trim() === opened.article.trim()
        ? null
        : { content: content.trim() }
    const file = files.at(0)
    if (!file) return null
    if (uploaded.current?.file !== file) {
      const key = `${file.name}:${file.size}`
      const id = await uploadKnowledgeFile(
        file,
        options.upload.purpose,
        (value) => setProgress({ [key]: value })
      )
      uploaded.current = { file, id }
    }
    return { file_id: uploaded.current.id }
  }

  const save = useMutation({
    mutationFn: async () => {
      const details = {
        title: title.trim(),
        category,
        access_all: everyone,
        role_ids: everyone ? [] : roleIds,
        review_date: reviewDate || null,
      }
      const next = await source()
      if (!record) return createKnowledge({ ...details, ...next! })
      const saved = await updateKnowledge(record.id, details)
      return next
        ? addKnowledgeVersion(record.id, next, opened.version!)
        : saved
    },
    onSuccess: async (saved) => {
      await client.invalidateQueries({ queryKey: knowledgeKeys.all })
      toast.success(record ? "Document updated." : "Document added.")
      router.push(`${base}/${saved.id}`)
    },
    onError: (error) => toast.error(error.message),
  })
  const busy = save.isPending || save.isSuccess
  const backHref = record ? `${base}/${record.id}` : base

  function submit(event: FormEvent) {
    event.preventDefault()
    if (validate()) save.mutate()
    else toast.error("Please correct the highlighted fields.")
  }

  const picker = (
    <div className="grid gap-2">
      <FileUploadPicker
        files={files}
        maxFiles={1}
        maxSizeBytes={options.upload.max_size_bytes}
        mimeTypes={options.upload.mime_types}
        accept={acceptedFiles}
        typeOf={fileType}
        typeDescription="PDF, Word, Markdown or text"
        progress={progress}
        disabled={busy}
        onChange={(next) => {
          setFiles(next)
          clear("file")
          if (!title.trim() && next[0]) {
            setTitle(titleFromFile(next[0]))
            clear("title")
          }
        }}
      />
      {errors.file && <FieldError>{errors.file}</FieldError>}
    </div>
  )

  return (
    <main className="w-full p-5 pb-24 sm:p-7 sm:pb-24 lg:p-8 lg:pb-24">
      <CatalogEditorSection
        title={record ? "Edit document" : "Add document"}
        description={
          record
            ? "Change its details or add a newer version."
            : "Upload a file or write an article. You check the text before Vimo uses it."
        }
        icon={BookOpenText}
        pending={save.isPending}
        onClose={() => router.push(backHref)}
      >
        <form className="space-y-6" onSubmit={submit} noValidate>
          <FormSection
            title={
              !record
                ? "Content"
                : kind === "FILE"
                  ? "Replace the file"
                  : "Article"
            }
            description={
              !record
                ? "When Vimo runs with an online AI provider, the parts that match a question are sent to that provider. Add only information that may be shared this way."
                : "Vimo keeps using the published version until you publish the new one."
            }
          >
            {!record && (
              <RadioGroup
                value={kind}
                disabled={busy}
                onValueChange={(value) => setKind(value as KnowledgeKind)}
                aria-label="Type of document"
                className="flex flex-wrap gap-x-8 gap-y-4"
              >
                <Label
                  htmlFor="knowledge-file"
                  className="flex cursor-pointer items-center gap-2"
                >
                  <RadioGroupItem id="knowledge-file" value="FILE" />
                  <FileText
                    aria-hidden="true"
                    className="size-4 text-muted-foreground"
                  />
                  Upload a file
                </Label>
                <Label
                  htmlFor="knowledge-write"
                  className="flex cursor-pointer items-center gap-2"
                >
                  <RadioGroupItem id="knowledge-write" value="ARTICLE" />
                  <PencilLine
                    aria-hidden="true"
                    className="size-4 text-muted-foreground"
                  />
                  Write an article
                </Label>
              </RadioGroup>
            )}
            {kind === "FILE" ? (
              picker
            ) : (
              <TextEditor
                label="Text"
                value={content}
                help="Give each topic its own heading. Vimo finds answers by heading."
                error={errors.content}
                disabled={busy}
                onChange={(value) => {
                  setContent(value)
                  clear("content")
                }}
              />
            )}
            {record && kind === "FILE" && (
              <p className="text-xs text-muted-foreground">
                Current file: {record.latest_version.file_name}. Leave this
                empty to keep it.
                {record.latest_version.corrected &&
                  " Corrections to the text are not carried over to a new file."}
              </p>
            )}
          </FormSection>

          <FormSection title="Details">
            <div className="grid gap-2">
              <Label htmlFor="knowledge-title">Title *</Label>
              <Input
                id="knowledge-title"
                value={title}
                maxLength={200}
                disabled={busy}
                aria-required="true"
                aria-invalid={Boolean(errors.title)}
                aria-describedby={
                  errors.title
                    ? "knowledge-title-error"
                    : "knowledge-title-help"
                }
                placeholder="For example, Volunteer handbook"
                onChange={(event) => {
                  setTitle(event.target.value)
                  clear("title")
                }}
                className="bg-card"
              />
              {errors.title ? (
                <FieldError id="knowledge-title-error">
                  {errors.title}
                </FieldError>
              ) : (
                <p
                  id="knowledge-title-help"
                  className="text-xs text-muted-foreground"
                >
                  Vimo shows this title as the source of its answers.
                </p>
              )}
            </div>
            <div className="grid items-start gap-5 sm:grid-cols-2">
              <Choice
                label="Category"
                required
                value={category}
                disabled={busy}
                placeholder="Select a category"
                error={errors.category}
                options={options.categories}
                onChange={(value) => {
                  setCategory(value)
                  clear("category")
                }}
              />
              <div className="grid min-w-0 content-start gap-2">
                <Label htmlFor="knowledge-review">
                  Review by{" "}
                  <span className="font-normal text-muted-foreground">
                    (optional)
                  </span>
                </Label>
                <Calendar
                  id="knowledge-review"
                  value={reviewDate}
                  futureYears={10}
                  onValueChange={(value) => {
                    setReviewDate(value)
                    setDateError("")
                  }}
                  onManualError={(message) => setDateError(message ?? "")}
                  aria-invalid={Boolean(dateError)}
                  aria-describedby="knowledge-review-help"
                  triggerLabel="Open review date calendar"
                />
                <p
                  id="knowledge-review-help"
                  role={dateError ? "alert" : undefined}
                  className={
                    dateError
                      ? "text-sm text-destructive"
                      : "text-xs text-muted-foreground"
                  }
                >
                  {dateError ||
                    "When to check that the information is still correct."}
                </p>
              </div>
            </div>
          </FormSection>

          <FormSection
            title="Who gets answers from it"
            description="Vimo never uses this document when it answers anyone else."
          >
            <div className="flex items-center justify-between gap-4 rounded-lg border bg-card p-4">
              <Label htmlFor="knowledge-everyone">
                Everyone who can use Vimo
              </Label>
              <Switch
                id="knowledge-everyone"
                checked={everyone}
                disabled={busy}
                onCheckedChange={(checked) => {
                  setEveryone(checked)
                  clear("roles")
                }}
              />
            </div>
            {!everyone && (
              <AudiencePicker
                label="Only these roles"
                options={options.roles}
                value={roleIds}
                onChange={(value) => {
                  setRoleIds(value)
                  clear("roles")
                }}
              />
            )}
            {errors.roles && <FieldError>{errors.roles}</FieldError>}
          </FormSection>

          <FormActions
            changes={changes}
            editing={Boolean(record)}
            pending={save.isPending}
            saved={save.isSuccess}
          >
            <div className="flex flex-wrap justify-end gap-2 border-t pt-6">
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => router.push(base)}
              >
                Cancel
              </Button>
              <Button type="submit" loading={save.isPending} disabled={busy}>
                {kind === "FILE" ? "Upload document" : "Save article"}
              </Button>
            </div>
          </FormActions>
        </form>
      </CatalogEditorSection>
    </main>
  )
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
        <h2 className="text-base font-semibold">{title}</h2>
        {description && (
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        )}
      </div>
      {children}
    </section>
  )
}
