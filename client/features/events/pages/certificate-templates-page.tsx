"use client"

import { useEffect, useId, useMemo, useState, type ReactNode } from "react"
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"
import {
  Award,
  CircleCheck,
  Copy,
  Download,
  EllipsisVertical,
  ImagePlus,
  LoaderCircle,
  Pencil,
  Plus,
  Trash2,
  X,
} from "lucide-react"
import { toast } from "sonner"
import { EmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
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
import { confirmLeave } from "@/lib/leave-guard"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Separator } from "@/components/ui/separator"
import { Skeleton } from "@/components/ui/skeleton"
import { StatusBadge } from "@/components/ui/status-badge"
import { Switch } from "@/components/ui/switch"
import {
  Table,
  TableBody,
  TableCell,
  TableFrame,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { uploadCertificateImage } from "@/features/events/api/event-upload"
import {
  activateCertificateTemplate,
  certificateTemplateKeys,
  createCertificateTemplate,
  deleteCertificateTemplate,
  getCertificateTemplates,
  previewCertificateTemplate,
  previewCertificateTemplatePdf,
  type CertificateDesign,
  type CertificateKind,
  type CertificateTemplate,
  type CertificateTemplateInput,
} from "@/features/events/api/certificate-templates-api"
import { CertificateFrame } from "@/features/events/components/certificate-frame"
import { Choice } from "@/features/locations/components/management-controls"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"

const TITLE_PRESETS = [
  "Certificate of Participation",
  "Certificate of Volunteer Service",
  "Certificate of Appreciation",
  "Certificate of Achievement",
  "Certificate of Recognition",
]
const CUSTOM_TITLE = "__custom__"
const LIMITS = { name: 120, title: 60, statement: 200, person: 80 }

const DESIGNS: {
  value: CertificateDesign
  label: string
  description: string
}[] = [
  {
    value: "CLASSIC",
    label: "Classic",
    description: "Cream paper with a fine engraved border and centred text.",
  },
  {
    value: "MODERN",
    label: "Modern",
    description: "An orange patterned panel holding both logos and a motto.",
  },
  {
    value: "FRETWORK",
    label: "Fretwork",
    description: "Key-fret corners, logos either side of the title and a seal.",
  },
]

const KIND_TEXT: Record<
  CertificateKind,
  { tab: string; noun: string; defaults: Omit<Draft, "signatories"> }
> = {
  EVENT: {
    tab: "Event certificates",
    noun: "event certificate",
    defaults: {
      kind: "EVENT",
      template_name: "Event participation",
      design: "CLASSIC",
      title: "Certificate of Participation",
      statement: "in recognition of their volunteer service at",
      show_event_date: true,
      show_event_type: true,
      show_hours: true,
    },
  },
  BADGE: {
    tab: "Badge certificates",
    noun: "badge certificate",
    defaults: {
      kind: "BADGE",
      template_name: "Badge recognition",
      design: "CLASSIC",
      title: "Certificate of Recognition",
      statement: "for earning the volunteer badge",
      show_event_date: false,
      show_event_type: false,
      show_hours: true,
    },
  },
}

type DraftSignatory = {
  key: string
  name: string
  title: string
  file_id: string | null
  file_label: string | null
  uploading: boolean
}
type Draft = Omit<CertificateTemplateInput, "signatories"> & {
  signatories: DraftSignatory[]
}

let signatoryCounter = 0
function newSignatory(values: Partial<DraftSignatory> = {}): DraftSignatory {
  signatoryCounter += 1
  return {
    key: `signatory-${signatoryCounter}`,
    name: "",
    title: "",
    file_id: null,
    file_label: null,
    uploading: false,
    ...values,
  }
}

function draftFrom(
  kind: CertificateKind,
  template?: CertificateTemplate
): Draft {
  if (!template)
    return { ...KIND_TEXT[kind].defaults, signatories: [newSignatory()] }
  return {
    kind,
    template_name: template.template_name,
    design: template.design ?? "CLASSIC",
    title: template.title.slice(0, LIMITS.title),
    statement: template.statement.slice(0, LIMITS.statement),
    show_event_date: template.show_event_date,
    show_event_type: template.show_event_type,
    show_hours: template.show_hours,
    signatories: template.signatories.slice(0, 2).map((item) =>
      newSignatory({
        name: item.name,
        title: item.title,
        // Signature images from older templates were not carried over.
        file_id: template.is_legacy ? null : item.file_id,
        file_label:
          item.file_id && !template.is_legacy ? "Saved signature" : null,
      })
    ),
  }
}

function toInput(draft: Draft): CertificateTemplateInput {
  return {
    ...draft,
    template_name: draft.template_name.trim(),
    title: draft.title.trim(),
    statement: draft.statement.trim(),
    signatories: draft.signatories.map(({ name, title, file_id }) => ({
      name: name.trim(),
      title: title.trim(),
      file_id,
    })),
  }
}

function problems(draft: Draft) {
  const errors: Partial<
    Record<"template_name" | "title" | "statement", string>
  > &
    Record<string, string> = {}
  if (draft.template_name.trim().length < 2)
    errors.template_name = "Enter a name of at least 2 characters."
  if (draft.title.trim().length < 3)
    errors.title = "Enter a title of at least 3 characters."
  if (draft.statement.trim().length < 3)
    errors.statement = "Enter a statement of at least 3 characters."
  draft.signatories.forEach((item) => {
    if (!item.name.trim()) errors[item.key] = "Enter the signatory's name."
  })
  return errors
}

function useDebounced<T>(value: T, delay = 500) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return debounced
}

function errorText(error: unknown, fallback: string) {
  return error instanceof Error && error.message ? error.message : fallback
}

function savedDate(value: string) {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(value))
}

async function openPdf(input: CertificateTemplateInput) {
  const blob = await previewCertificateTemplatePdf(input)
  const url = URL.createObjectURL(blob)
  window.open(url, "_blank", "noopener")
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

export function CertificateTemplatesPage() {
  return (
    <PermissionGate permissions="certificate_templates.read">
      <CertificateTemplatesContent />
    </PermissionGate>
  )
}

function CertificateTemplatesContent() {
  const user = useCurrentUser()
  const permissions = usePermissions()
  const userId = user.data?.id ?? "signed-out"
  const query = useQuery({
    queryKey: certificateTemplateKeys.all(userId),
    queryFn: ({ signal }) => getCertificateTemplates(signal),
    enabled: Boolean(user.data?.id),
  })
  const [kind, setKind] = useState<CertificateKind>("EVENT")
  const [editing, setEditing] = useState<{
    draft: Draft
    changesOnly: boolean
  } | null>(null)

  if (editing)
    return (
      <main className="p-5 sm:p-7 lg:p-8">
        <TemplateEditor
          initial={editing.draft}
          changesOnly={editing.changesOnly}
          onClose={() => setEditing(null)}
          canActivate={permissions.can("certificate_templates.activate")}
        />
      </main>
    )

  return (
    <main className="mx-auto w-full max-w-[1500px] space-y-6 p-5 sm:p-7 lg:p-8">
      <div className="space-y-1">
        <PageTitle icon={Award}>Certificate templates</PageTitle>
        <p className="text-sm text-muted-foreground">
          Choose the wording and signatures on certificates. The layout, logos
          and verification details stay the same, so every certificate looks
          consistent and can be checked online.
        </p>
      </div>
      <Tabs
        value={kind}
        onValueChange={(value) => setKind(value as CertificateKind)}
      >
        <TabsList>
          <TabsTrigger value="EVENT">{KIND_TEXT.EVENT.tab}</TabsTrigger>
          <TabsTrigger value="BADGE">{KIND_TEXT.BADGE.tab}</TabsTrigger>
        </TabsList>
        {(["EVENT", "BADGE"] as const).map((value) => (
          <TabsContent key={value} value={value} className="mt-6">
            {query.isPending ? (
              <div className="space-y-4" aria-label="Loading templates">
                <Skeleton className="h-64 w-full max-w-xl" />
                <Skeleton className="h-40 w-full" />
              </div>
            ) : query.isError ? (
              <EmptyState
                title="Templates could not be loaded"
                description={errorText(query.error, "Try again in a moment.")}
                action={
                  <Button
                    variant="outline"
                    onClick={() => void query.refetch()}
                  >
                    Try again
                  </Button>
                }
              />
            ) : (
              <KindOverview
                kind={value}
                templates={query.data.filter((row) => row.kind === value)}
                onEdit={(draft, changesOnly = false) =>
                  setEditing({ draft, changesOnly })
                }
              />
            )}
          </TabsContent>
        ))}
      </Tabs>
    </main>
  )
}

function KindOverview({
  kind,
  templates,
  onEdit,
}: {
  kind: CertificateKind
  templates: CertificateTemplate[]
  onEdit: (draft: Draft, changesOnly?: boolean) => void
}) {
  const user = useCurrentUser()
  const permissions = usePermissions()
  const queryClient = useQueryClient()
  const userId = user.data?.id ?? "signed-out"
  const canCreate = permissions.can("certificate_templates.create")
  const canActivate = permissions.can("certificate_templates.activate")
  const canDelete = permissions.can("certificate_templates.delete")
  const active = templates.find((row) => row.is_active)
  const activeInput = useMemo(
    () => (active ? toInput(draftFrom(kind, active)) : null),
    [active, kind]
  )
  const preview = useQuery({
    queryKey: ["certificate-template-preview", userId, activeInput],
    queryFn: ({ signal }) => previewCertificateTemplate(activeInput!, signal),
    enabled: Boolean(user.data?.id && canCreate && activeInput),
    staleTime: 5 * 60 * 1000,
  })
  const [deleting, setDeleting] = useState<CertificateTemplate | null>(null)
  const [pdfPending, setPdfPending] = useState(false)
  const refresh = () =>
    queryClient.invalidateQueries({
      queryKey: certificateTemplateKeys.all(userId),
    })
  const activate = useMutation({
    mutationFn: activateCertificateTemplate,
    onSuccess: async (row) => {
      toast.success(
        `“${row.template_name}” is now used for new ${KIND_TEXT[kind].noun}s.`
      )
      await refresh()
    },
    onError: (error) =>
      toast.error(errorText(error, "The template could not be activated.")),
  })
  const remove = useMutation({
    mutationFn: deleteCertificateTemplate,
    onSuccess: async () => {
      toast.success("Template version deleted.")
      setDeleting(null)
      await refresh()
    },
  })

  async function downloadSample() {
    if (!activeInput) return
    setPdfPending(true)
    try {
      await openPdf(activeInput)
    } catch (error) {
      toast.error(errorText(error, "The sample PDF could not be created."))
    } finally {
      setPdfPending(false)
    }
  }

  return (
    <div className="space-y-8">
      {active ? (
        <section
          aria-labelledby={`${kind}-active`}
          className="grid gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] lg:items-start"
        >
          {canCreate ? (
            <CertificateFrame
              html={preview.data}
              loading={preview.isFetching}
              title={`Preview of the active ${KIND_TEXT[kind].noun}`}
            />
          ) : null}
          <div className="min-w-0 space-y-4">
            <div className="space-y-1">
              <h2 id={`${kind}-active`} className="text-base font-semibold">
                In use now
              </h2>
              <p className="text-sm text-muted-foreground">
                New {KIND_TEXT[kind].noun}s use this template. Certificates
                already issued keep the version they were issued with.
              </p>
            </div>
            <dl className="grid gap-3 text-sm">
              <Fact label="Template">{active.template_name}</Fact>
              <Fact label="Design">
                {DESIGNS.find((item) => item.value === active.design)?.label}
              </Fact>
              <Fact label="Title">{active.title}</Fact>
              <Fact label="Statement">{active.statement}</Fact>
              <Fact label="Signed by">
                {active.signatories.length
                  ? active.signatories
                      .map((item) =>
                        item.title ? `${item.name}, ${item.title}` : item.name
                      )
                      .join("; ")
                  : "No signatures"}
              </Fact>
            </dl>
            {canCreate && (
              <div className="flex flex-wrap gap-2">
                <Button onClick={() => onEdit(draftFrom(kind, active), true)}>
                  <Pencil />
                  Edit template
                </Button>
                <Button
                  variant="outline"
                  disabled={pdfPending}
                  onClick={() => void downloadSample()}
                >
                  {pdfPending ? (
                    <LoaderCircle className="motion-safe:animate-spin" />
                  ) : (
                    <Download />
                  )}
                  Sample PDF
                </Button>
              </div>
            )}
          </div>
        </section>
      ) : (
        <EmptyState
          icon={Award}
          title={`No active ${KIND_TEXT[kind].noun} template`}
          description="Certificates cannot be issued until a template is active."
          action={
            canCreate && (
              <Button onClick={() => onEdit(draftFrom(kind))}>
                <Plus />
                Create template
              </Button>
            )
          }
        />
      )}

      {templates.length > 0 && (
        <section aria-labelledby={`${kind}-history`} className="space-y-3">
          <div className="space-y-1">
            <h2 id={`${kind}-history`} className="text-base font-semibold">
              Saved versions
            </h2>
            <p className="text-sm text-muted-foreground">
              Every save is kept. Older versions from the previous editor can be
              copied but not activated.
            </p>
          </div>
          <TableFrame>
            <Table responsive className="min-w-[860px] table-fixed text-sm">
              <TableHeader>
                <TableRow>
                  <TableHead className="w-[24%]">Template</TableHead>
                  <TableHead className="w-28">Design</TableHead>
                  <TableHead>Title</TableHead>
                  <TableHead className="w-32">Status</TableHead>
                  <TableHead className="w-32">Saved</TableHead>
                  <TableHead className="w-20">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {templates.map((row) => {
                  const status = row.is_active
                    ? "Active"
                    : row.is_legacy
                      ? "Older version"
                      : row.is_in_use
                        ? "Used before"
                        : "Saved"
                  const canRemove =
                    canDelete && !row.is_active && !row.is_in_use
                  const canTurnOn =
                    canActivate && !row.is_active && !row.is_legacy
                  return (
                    <TableRow key={row.id}>
                      <TableCell
                        mobile="title"
                        className="truncate font-medium"
                      >
                        {row.template_name}
                      </TableCell>
                      <TableCell mobileLabel="Design">
                        {DESIGNS.find((item) => item.value === row.design)
                          ?.label ?? "Custom"}
                      </TableCell>
                      <TableCell mobileLabel="Title" className="truncate">
                        {row.title}
                      </TableCell>
                      <TableCell mobile="status">
                        <StatusBadge>{status}</StatusBadge>
                      </TableCell>
                      <TableCell mobileLabel="Saved">
                        {savedDate(row.created_at)}
                      </TableCell>
                      <TableCell mobile="action">
                        {canCreate || canTurnOn || canRemove ? (
                          <DropdownMenu>
                            <DropdownMenuTrigger
                              render={
                                <Button
                                  variant="ghost"
                                  size="icon-sm"
                                  aria-label={`Actions for ${row.template_name}`}
                                />
                              }
                            >
                              <EllipsisVertical className="size-4" />
                            </DropdownMenuTrigger>
                            <DropdownMenuContent
                              align="end"
                              className="min-w-56"
                            >
                              {canTurnOn && (
                                <DropdownMenuItem
                                  disabled={activate.isPending}
                                  onClick={() => activate.mutate(row.id)}
                                >
                                  <CircleCheck className="size-4" />
                                  Use for new certificates
                                </DropdownMenuItem>
                              )}
                              {canCreate && (
                                <DropdownMenuItem
                                  onClick={() => onEdit(draftFrom(kind, row))}
                                >
                                  <Copy className="size-4" />
                                  Edit a copy
                                </DropdownMenuItem>
                              )}
                              {canRemove && (
                                <DropdownMenuItem
                                  className="text-destructive"
                                  onClick={() => {
                                    remove.reset()
                                    setDeleting(row)
                                  }}
                                >
                                  <Trash2 className="size-4" />
                                  Delete
                                </DropdownMenuItem>
                              )}
                            </DropdownMenuContent>
                          </DropdownMenu>
                        ) : (
                          <span className="text-muted-foreground">—</span>
                        )}
                      </TableCell>
                    </TableRow>
                  )
                })}
              </TableBody>
            </Table>
          </TableFrame>
        </section>
      )}

      <AlertDialog
        open={Boolean(deleting)}
        onOpenChange={(open) => {
          if (!open && !remove.isPending) setDeleting(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Delete this version?</AlertDialogTitle>
            <AlertDialogDescription className="wrap-anywhere">
              Permanently delete “{deleting?.template_name}”? No certificate was
              issued with it. This cannot be undone.
            </AlertDialogDescription>
            {remove.isError && (
              <p role="alert" className="text-sm text-destructive">
                {errorText(remove.error, "The version could not be deleted.")}
              </p>
            )}
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={remove.isPending}
                onClick={() => setDeleting(null)}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={remove.isPending}
                onClick={() => deleting && remove.mutate(deleting.id)}
              >
                {remove.isPending ? "Deleting…" : "Delete"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </div>
  )
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid gap-0.5 sm:grid-cols-[7rem_minmax(0,1fr)] sm:gap-3">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-medium [overflow-wrap:anywhere]">{children}</dd>
    </div>
  )
}

function TemplateEditor({
  initial,
  changesOnly,
  onClose,
  canActivate,
}: {
  initial: Draft
  /** New templates and copies of other versions can be saved as they are. */
  changesOnly: boolean
  onClose: () => void
  canActivate: boolean
}) {
  const user = useCurrentUser()
  const queryClient = useQueryClient()
  const userId = user.data?.id ?? "signed-out"
  const ids = useId()
  const [draft, setDraft] = useState(initial)
  const [activateAfter, setActivateAfter] = useState(canActivate)
  const [showErrors, setShowErrors] = useState(false)
  const [pdfPending, setPdfPending] = useState(false)
  const [customTitle, setCustomTitle] = useState(
    !TITLE_PRESETS.includes(initial.title)
  )
  const text = KIND_TEXT[draft.kind]
  const errors = problems(draft)
  const valid = Object.keys(errors).length === 0
  const uploading = draft.signatories.some((item) => item.uploading)
  const input = useMemo(() => toInput(draft), [draft])
  const debounced = useDebounced(valid && !uploading ? input : null)
  const preview = useQuery({
    queryKey: ["certificate-template-preview", userId, debounced],
    queryFn: ({ signal }) => previewCertificateTemplate(debounced!, signal),
    enabled: Boolean(user.data?.id && debounced),
    placeholderData: keepPreviousData,
    staleTime: 5 * 60 * 1000,
    retry: false,
  })
  const save = useMutation({
    mutationFn: async (data: CertificateTemplateInput) => {
      const saved = await createCertificateTemplate(data)
      return activateAfter ? activateCertificateTemplate(saved.id) : saved
    },
    onSuccess: async (saved) => {
      toast.success(
        saved.is_active
          ? `Saved. New ${text.noun}s now use “${saved.template_name}”.`
          : "Saved as a new version. Activate it when it is ready."
      )
      await queryClient.invalidateQueries({
        queryKey: certificateTemplateKeys.all(userId),
      })
      onClose()
    },
  })

  const changes = useFormChanges({ draft, activateAfter }, (values) => {
    setDraft(values.draft)
    setActivateAfter(values.activateAfter)
    setCustomTitle(!TITLE_PRESETS.includes(values.draft.title))
    setShowErrors(false)
    save.reset()
  })

  function update(values: Partial<Draft>) {
    setDraft((current) => ({ ...current, ...values }))
  }
  function updateSignatory(key: string, values: Partial<DraftSignatory>) {
    setDraft((current) => ({
      ...current,
      signatories: current.signatories.map((item) =>
        item.key === key ? { ...item, ...values } : item
      ),
    }))
  }
  async function attachSignature(key: string, file: File | undefined) {
    if (!file) return
    updateSignatory(key, { uploading: true })
    try {
      const fileId = await uploadCertificateImage(file)
      updateSignatory(key, {
        file_id: fileId,
        file_label: file.name,
        uploading: false,
      })
    } catch (error) {
      updateSignatory(key, { uploading: false })
      toast.error(errorText(error, "The signature could not be uploaded."))
    }
  }
  async function downloadSample() {
    setPdfPending(true)
    try {
      await openPdf(input)
    } catch (error) {
      toast.error(errorText(error, "The sample PDF could not be created."))
    } finally {
      setPdfPending(false)
    }
  }
  function submit() {
    setShowErrors(true)
    if (!valid || uploading) return
    save.mutate(input)
  }

  const fieldError = (key: string) =>
    showErrors && errors[key] ? (
      <p className="text-sm text-destructive">{errors[key]}</p>
    ) : null

  return (
    <CatalogEditorSection
      wide
      icon={Award}
      title={`Edit ${text.noun}`}
      description="Saving creates a new version. Certificates already issued are not changed."
      onClose={onClose}
      pending={save.isPending}
    >
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          submit()
        }}
        className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] lg:items-start"
      >
        <div className="min-w-0 space-y-6">
          <div className="space-y-2">
            <Label htmlFor={`${ids}-name`}>Template name</Label>
            <Input
              id={`${ids}-name`}
              value={draft.template_name}
              maxLength={LIMITS.name}
              onChange={(event) =>
                update({ template_name: event.target.value })
              }
              aria-invalid={showErrors && Boolean(errors.template_name)}
            />
            <p className="text-sm text-muted-foreground">
              Only staff see this name.
            </p>
            {fieldError("template_name")}
          </div>

          <section className="space-y-3" aria-labelledby={`${ids}-design`}>
            <h3 id={`${ids}-design`} className="text-sm font-medium">
              Design
            </h3>
            <RadioGroup
              aria-labelledby={`${ids}-design`}
              value={draft.design}
              onValueChange={(value) =>
                update({ design: value as CertificateDesign })
              }
              className="gap-3 sm:grid-cols-3"
            >
              {DESIGNS.map((design) => (
                <Label
                  key={design.value}
                  className="flex cursor-pointer items-start gap-3 rounded-lg border p-3 font-normal transition-colors hover:bg-muted/50 has-data-checked:border-primary-text has-data-checked:bg-accent/50"
                >
                  <RadioGroupItem value={design.value} className="mt-0.5" />
                  <span className="space-y-1">
                    <span className="block text-sm font-medium">
                      {design.label}
                    </span>
                    <span className="block text-sm text-muted-foreground">
                      {design.description}
                    </span>
                  </span>
                </Label>
              ))}
            </RadioGroup>
          </section>

          <Separator />

          <div className="space-y-2">
            <Choice
              label="Certificate title"
              value={customTitle ? CUSTOM_TITLE : draft.title}
              onChange={(value) => {
                if (value === CUSTOM_TITLE) {
                  setCustomTitle(true)
                  return
                }
                setCustomTitle(false)
                update({ title: value })
              }}
              options={[
                ...TITLE_PRESETS.map((title) => ({
                  value: title,
                  label: title,
                })),
                { value: CUSTOM_TITLE, label: "Write my own title" },
              ]}
            />
            {customTitle && (
              <>
                <Label htmlFor={`${ids}-title`} className="sr-only">
                  Your title
                </Label>
                <Input
                  id={`${ids}-title`}
                  value={draft.title}
                  maxLength={LIMITS.title}
                  placeholder="For example, Certificate of Volunteerism"
                  onChange={(event) => update({ title: event.target.value })}
                  aria-invalid={showErrors && Boolean(errors.title)}
                />
                <p className="text-right text-xs text-muted-foreground">
                  {draft.title.length}/{LIMITS.title}
                </p>
              </>
            )}
            {fieldError("title")}
          </div>

          <div className="space-y-2">
            <Label htmlFor={`${ids}-statement`}>Statement</Label>
            <Textarea
              id={`${ids}-statement`}
              value={draft.statement}
              maxLength={LIMITS.statement}
              rows={3}
              onChange={(event) => update({ statement: event.target.value })}
              aria-invalid={showErrors && Boolean(errors.statement)}
            />
            <div className="flex justify-between gap-4 text-sm text-muted-foreground">
              <span>
                Appears after the volunteer&apos;s name and before the{" "}
                {draft.kind === "EVENT" ? "event" : "badge"} name.
              </span>
              <span className="shrink-0 text-xs">
                {draft.statement.length}/{LIMITS.statement}
              </span>
            </div>
            {fieldError("statement")}
          </div>

          <section className="space-y-3" aria-labelledby={`${ids}-details`}>
            <h3 id={`${ids}-details`} className="text-sm font-medium">
              Details to show
            </h3>
            {draft.kind === "EVENT" && (
              <>
                <ToggleRow
                  label="Event date"
                  checked={draft.show_event_date}
                  onChange={(show_event_date) => update({ show_event_date })}
                />
                <ToggleRow
                  label="Event type"
                  checked={draft.show_event_type}
                  onChange={(show_event_type) => update({ show_event_type })}
                />
              </>
            )}
            <ToggleRow
              label="Verified volunteer hours"
              checked={draft.show_hours}
              onChange={(show_hours) => update({ show_hours })}
            />
          </section>

          <Separator />

          <section className="space-y-4" aria-labelledby={`${ids}-signers`}>
            <div className="space-y-1">
              <h3 id={`${ids}-signers`} className="text-sm font-medium">
                Signatures
              </h3>
              <p className="text-sm text-muted-foreground">
                Optional, up to two. The QR code and certificate ID are what
                make a certificate checkable; a signature shows who stands
                behind it.
              </p>
            </div>
            {draft.signatories.map((item, index) => (
              <div key={item.key} className="space-y-3">
                {index > 0 && <Separator />}
                <div className="flex items-center justify-between gap-3">
                  <span className="text-sm font-medium">
                    Signatory {index + 1}
                  </span>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() =>
                      update({
                        signatories: draft.signatories.filter(
                          (other) => other.key !== item.key
                        ),
                      })
                    }
                  >
                    <X />
                    Remove
                  </Button>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor={`${ids}-${item.key}-name`}>Name</Label>
                    <Input
                      id={`${ids}-${item.key}-name`}
                      value={item.name}
                      maxLength={LIMITS.person}
                      onChange={(event) =>
                        updateSignatory(item.key, { name: event.target.value })
                      }
                      aria-invalid={showErrors && Boolean(errors[item.key])}
                    />
                    {fieldError(item.key)}
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor={`${ids}-${item.key}-title`}>Position</Label>
                    <Input
                      id={`${ids}-${item.key}-title`}
                      value={item.title}
                      maxLength={LIMITS.person}
                      placeholder="For example, Programme Lead"
                      onChange={(event) =>
                        updateSignatory(item.key, { title: event.target.value })
                      }
                    />
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={item.uploading}
                    render={<label />}
                    nativeButton={false}
                  >
                    {item.uploading ? (
                      <LoaderCircle className="motion-safe:animate-spin" />
                    ) : (
                      <ImagePlus />
                    )}
                    {item.file_id ? "Replace signature" : "Add signature image"}
                    <input
                      type="file"
                      accept="image/png,image/jpeg"
                      className="sr-only"
                      disabled={item.uploading}
                      onChange={(event) => {
                        void attachSignature(item.key, event.target.files?.[0])
                        event.target.value = ""
                      }}
                    />
                  </Button>
                  {item.file_id && (
                    <>
                      <span className="max-w-[16rem] truncate text-sm text-muted-foreground">
                        {item.file_label ?? "Saved signature"}
                      </span>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() =>
                          updateSignatory(item.key, {
                            file_id: null,
                            file_label: null,
                          })
                        }
                      >
                        Remove image
                      </Button>
                    </>
                  )}
                </div>
                <p className="text-xs text-muted-foreground">
                  PNG or JPEG. A dark signature on a white or transparent
                  background works best.
                </p>
              </div>
            ))}
            {draft.signatories.length < 2 && (
              <Button
                type="button"
                variant="outline"
                onClick={() =>
                  update({
                    signatories: [...draft.signatories, newSignatory()],
                  })
                }
              >
                <Plus />
                Add signatory
              </Button>
            )}
          </section>

          <Separator />

          {canActivate && (
            <ToggleRow
              label="Use for new certificates after saving"
              description={`Otherwise the version is saved and the current ${text.noun} template stays in use.`}
              checked={activateAfter}
              onChange={setActivateAfter}
            />
          )}

          {save.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorText(save.error, "The template could not be saved.")}
            </p>
          )}
        </div>

        <div className="min-w-0 space-y-3 lg:sticky lg:top-4">
          <div className="flex items-center justify-between gap-3">
            <h3 className="text-sm font-medium">Preview</h3>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={!valid || uploading || pdfPending}
              onClick={() => void downloadSample()}
            >
              {pdfPending ? (
                <LoaderCircle className="motion-safe:animate-spin" />
              ) : (
                <Download />
              )}
              Sample PDF
            </Button>
          </div>
          <CertificateFrame
            html={preview.data}
            loading={preview.isFetching}
            title={`Preview of the ${text.noun}`}
          />
          <p className="text-sm text-muted-foreground" aria-live="polite">
            {preview.isError
              ? errorText(preview.error, "The preview could not be updated.")
              : !valid
                ? "Complete the highlighted fields to update the preview."
                : "Shown with a sample volunteer. Each issued certificate gets its own ID and QR code."}
          </p>
        </div>
        <div className="lg:col-span-full">
          <FormActions
            changes={changes}
            editing={changesOnly}
            pending={save.isPending || uploading}
            saved={save.isSuccess}
            submitLabel="Save template"
          >
            <div className="flex flex-wrap justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={save.isPending}
                onClick={() => confirmLeave(onClose)}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={save.isPending || uploading}>
                {save.isPending ? "Saving…" : "Save template"}
              </Button>
            </div>
          </FormActions>
        </div>
      </form>
    </CatalogEditorSection>
  )
}

function ToggleRow({
  label,
  description,
  checked,
  onChange,
}: {
  label: string
  description?: string
  checked: boolean
  onChange: (value: boolean) => void
}) {
  const id = useId()
  return (
    <div className="flex items-center justify-between gap-6">
      <div className="space-y-0.5">
        <Label htmlFor={id}>{label}</Label>
        {description && (
          <p id={`${id}-description`} className="text-sm text-muted-foreground">
            {description}
          </p>
        )}
      </div>
      <Switch
        id={id}
        checked={checked}
        aria-describedby={description ? `${id}-description` : undefined}
        onCheckedChange={onChange}
      />
    </div>
  )
}
