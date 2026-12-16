"use client"

import { useEffect, useMemo, useRef, useState, type ChangeEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  Award,
  Eye,
  LoaderCircle,
  Maximize2,
  Plus,
  Save,
  Trash2,
} from "lucide-react"
import Image from "next/image"
import { EmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { StatusBadge } from "@/components/ui/status-badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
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
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  activateCertificateTemplate,
  certificateTemplateKeys,
  createCertificateTemplate,
  deleteCertificateTemplate,
  getCertificateTemplates,
  getDocxCertificateTemplatePreview,
  type CertificateTemplate,
  type CertificateTemplateInput,
} from "@/features/events/api/certificate-templates-api"
type FormState = CertificateTemplateInput
const PARTICIPATION_WORD_LIMIT = 250
const themes = {
  classic: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 850"><rect width="1200" height="850" fill="#fffdf9"/><path d="M0 0h1200v28H0zM0 822h1200v28H0z" fill="#f3e7d8"/><path d="M0 0h18v850H0zM1182 0h18v850h-18z" fill="#e8c9a7"/><circle cx="600" cy="425" r="320" fill="none" stroke="#f4eee6" stroke-width="2"/></svg>`,
  bhutan: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 850"><rect width="1200" height="850" fill="#fffdf8"/><path d="M0 0h1200v34H0z" fill="#c2410c"/><path d="M0 816h1200v34H0z" fill="#d8a64b"/><path d="M0 0l270 0L0 270zM1200 850H930l270-270z" fill="#fff1d9"/><circle cx="600" cy="425" r="310" fill="none" stroke="#f4e6cf" stroke-width="4"/></svg>`,
  modern: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 850"><rect width="1200" height="850" fill="#ffffff"/><path d="M0 0h20v850H0z" fill="#c2410c"/><path d="M35 35h1130v780H35z" fill="none" stroke="#e7d6c5" stroke-width="3"/><circle cx="1090" cy="110" r="55" fill="#fff3e4"/><path d="M1035 110h110M1090 55v110" stroke="#f0dbc0" stroke-width="2"/></svg>`,
} as const

const initial: FormState = {
  template_name: "VMIS participation",
  brand_label: "VMIS · VOLUNTEER PARTICIPATION",
  certificate_title: "Certificate of Participation",
  intro_text: "This certifies that",
  participation_text: "participated in",
  accent_color: "#F58220",
  orientation: "LANDSCAPE",
  organization_name: "",
  organization_logo_data: null,
  background_svg: themes.classic,
  text_color: "#29231F",
  font_family: "SERIF",
  signature_blocks: [{ image_data: "", name: "", title: "" }],
  show_event_type: true,
  show_event_date: true,
  show_certificate_number: true,
  layout_json: null,
}

function dataUrl(file: File, maxBytes: number) {
  return new Promise<string>((resolve, reject) => {
    if (file.size > maxBytes)
      return reject(
        new Error(
          `Choose a file smaller than ${Math.round(maxBytes / 1024)} KB.`
        )
      )
    const reader = new FileReader()
    reader.onerror = () => reject(new Error("Could not read that file."))
    reader.onload = () =>
      typeof reader.result === "string"
        ? resolve(reader.result)
        : reject(new Error("Could not read that file."))
    reader.readAsDataURL(file)
  })
}

function svgDataUrl(svg: string) {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

function certificateBackgroundUrl(background: string) {
  return background.startsWith("data:image/png;base64,") ||
    background.startsWith("data:image/jpeg;base64,")
    ? background
    : svgDataUrl(background)
}

async function blueSignatureDataUrl(file: File, maxBytes: number) {
  if (file.size > maxBytes)
    throw new Error(
      `Choose a signature smaller than ${Math.round(maxBytes / 1024)} KB.`
    )
  const bitmap = await createImageBitmap(file)
  try {
    const scale = Math.min(1, 1000 / bitmap.width, 360 / bitmap.height)
    const canvas = document.createElement("canvas")
    canvas.width = Math.max(1, Math.round(bitmap.width * scale))
    canvas.height = Math.max(1, Math.round(bitmap.height * scale))
    const context = canvas.getContext("2d", { willReadFrequently: true })
    if (!context) throw new Error("Could not process the signature image.")
    context.fillStyle = "#ffffff"
    context.fillRect(0, 0, canvas.width, canvas.height)
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
    const pixels = context.getImageData(0, 0, canvas.width, canvas.height)
    for (let i = 0; i < pixels.data.length; i += 4) {
      const luminance =
        pixels.data[i] * 0.299 +
        pixels.data[i + 1] * 0.587 +
        pixels.data[i + 2] * 0.114
      pixels.data[i] = 29
      pixels.data[i + 1] = 78
      pixels.data[i + 2] = 216
      pixels.data[i + 3] = Math.round(
        pixels.data[i + 3] * Math.max(0, Math.min(1, (248 - luminance) / 210))
      )
    }
    context.putImageData(pixels, 0, 0)
    const result = canvas.toDataURL("image/png")
    if (Math.ceil((result.length * 3) / 4) > maxBytes)
      throw new Error(
        "The processed signature exceeds 180 KB. Use a simpler image."
      )
    return result
  } finally {
    bitmap.close()
  }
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
  const queryClient = useQueryClient()
  const key = certificateTemplateKeys.all(user.data?.id ?? "signed-out")
  const query = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => getCertificateTemplates(signal),
    enabled: Boolean(
      user.data?.id && permissions.can("certificate_templates.read")
    ),
  })
  const templates = useMemo(() => query.data ?? [], [query.data])
  const active = useMemo(
    () => templates.find((row) => row.is_active),
    [templates]
  )
  const [form, setForm] = useState<FormState>(initial)
  const [editorTab, setEditorTab] = useState("text")
  const [message, setMessage] = useState("")
  const [uploadError, setUploadError] = useState("")
  const [isNarrow, setIsNarrow] = useState(false)
  const [previewOpen, setPreviewOpen] = useState(false)
  const [previewForm, setPreviewForm] = useState<FormState | null>(null)
  const [previewDocx, setPreviewDocx] = useState(false)
  const [previewTemplateId, setPreviewTemplateId] = useState<string | null>(
    null
  )
  const [docxPreviewUrl, setDocxPreviewUrl] = useState<string | null>(null)
  const docxPreview = useQuery({
    queryKey: [
      "certificate-template-docx-preview",
      user.data?.id ?? "signed-out",
      previewTemplateId,
    ],
    queryFn: ({ signal }) =>
      getDocxCertificateTemplatePreview(previewTemplateId!, signal),
    enabled: Boolean(
      user.data?.id && previewOpen && previewDocx && previewTemplateId
    ),
    retry: false,
    staleTime: 5 * 60 * 1000,
    gcTime: 60 * 1000,
  })
  const workspaceRef = useRef<HTMLElement>(null)
  const [templatePendingDelete, setTemplatePendingDelete] =
    useState<CertificateTemplate | null>(null)
  useEffect(() => {
    const workspace = workspaceRef.current
    if (!workspace) return
    let frame = 0
    const observer = new ResizeObserver(([entry]) => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => {
        setIsNarrow(entry.contentRect.width < 880)
      })
    })
    observer.observe(workspace)
    return () => {
      observer.disconnect()
      cancelAnimationFrame(frame)
    }
  }, [])
  useEffect(() => {
    if (!previewOpen || !previewDocx || !docxPreview.data) return
    const url = URL.createObjectURL(docxPreview.data)
    // The browser's PDF viewer needs an object URL for the authenticated blob.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setDocxPreviewUrl(url)
    return () => {
      URL.revokeObjectURL(url)
    }
  }, [docxPreview.data, previewDocx, previewOpen])
  useEffect(() => {
    if (active) {
      // Hydrate the editable draft when the server-selected active version arrives.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setForm((current) => ({
        ...current,
        template_name: active.template_name,
        brand_label: active.brand_label,
        certificate_title: active.certificate_title,
        intro_text: active.intro_text,
        participation_text: active.participation_text.replaceAll(
          "{{cid}}",
          "{{volunteer_cid}}"
        ),
        accent_color: active.accent_color,
        orientation: active.orientation,
        organization_name: active.organization_name ?? "",
        organization_logo_data: active.organization_logo_data,
        background_svg: active.background_svg,
        text_color: active.text_color,
        font_family: active.font_family,
        signature_blocks: active.signature_blocks.length
          ? active.signature_blocks
          : [{ image_data: "", name: "", title: "" }],
        show_event_type: active.show_event_type,
        show_event_date: active.show_event_date,
        show_certificate_number: active.show_certificate_number,
        layout_json: null,
      }))
    }
  }, [active])
  const refresh = async () => queryClient.invalidateQueries({ queryKey: key })
  const save = useMutation({
    mutationFn: createCertificateTemplate,
    onSuccess: async (_savedTemplate, submittedForm) => {
      setMessage("Saved a new immutable version. Activate it when it is ready.")
      setPreviewForm(submittedForm)
      setPreviewDocx(false)
      setPreviewTemplateId(null)
      setPreviewOpen(true)
      await refresh()
    },
  })
  const activate = useMutation({
    mutationFn: activateCertificateTemplate,
    onSuccess: async () => {
      setMessage(
        "Template activated. Previously issued certificates keep their saved version."
      )
      await refresh()
    },
  })
  const removeTemplate = useMutation({
    mutationFn: deleteCertificateTemplate,
    onSuccess: async () => {
      setMessage("Inactive template version deleted.")
      setTemplatePendingDelete(null)
      await refresh()
    },
  })
  const canCreate = permissions.can("certificate_templates.create")
  const canActivate = permissions.can("certificate_templates.activate")
  const canDelete = permissions.can("certificate_templates.delete")
  const hasIncompleteSigner = form.signature_blocks.some(
    (signer) =>
      !signer.image_data || !signer.name.trim() || !signer.title.trim()
  )
  const participationWordCount = form.participation_text.trim()
    ? form.participation_text.trim().split(/\s+/).length
    : 0
  const previewState = previewForm ?? form
  const previewParticipationText = previewState.participation_text
    .replaceAll("{{volunteer_cid}}", "123****8901")
    .replaceAll("{{cid}}", "123****8901")
    .replace(/\bvolunteer_cid\b/g, "123****8901")
  const previewParticipationFontSize = Math.min(
    2.1,
    Math.max(1, 65 / Math.sqrt(Math.max(previewParticipationText.length, 1)))
  )
  const previewSigners = previewState.signature_blocks
    .filter((signer) => signer.image_data || signer.name || signer.title)
    .slice(0, 3)

  function openTemplatePreview(template: CertificateTemplate) {
    setPreviewForm({
      template_name: template.template_name,
      brand_label: template.brand_label,
      certificate_title: template.certificate_title,
      intro_text: template.intro_text,
      participation_text: template.participation_text.replaceAll(
        "{{cid}}",
        "{{volunteer_cid}}"
      ),
      accent_color: template.accent_color,
      orientation: template.orientation,
      organization_name: template.organization_name ?? "",
      organization_logo_data: template.organization_logo_data,
      background_svg: template.background_svg,
      text_color: template.text_color,
      font_family: template.font_family,
      signature_blocks: template.signature_blocks.length
        ? template.signature_blocks
        : [{ image_data: "", name: "", title: "" }],
      show_event_type: template.show_event_type,
      show_event_date: template.show_event_date,
      show_certificate_number: template.show_certificate_number,
      layout_json: template.layout_json,
    })
    setPreviewDocx(template.document_template_format === "DOCX")
    setDocxPreviewUrl(null)
    setPreviewTemplateId(
      template.document_template_format === "DOCX" ? template.id : null
    )
    setPreviewOpen(true)
  }

  async function handleLogo(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ""
    if (!file) return
    setUploadError("")
    if (!["image/png", "image/jpeg"].includes(file.type))
      return setUploadError(
        "Organization / Institution logos must be PNG or JPEG."
      )
    try {
      const image_data = await dataUrl(file, 180 * 1024)
      setForm((current) => ({ ...current, organization_logo_data: image_data }))
    } catch (error) {
      setUploadError(
        error instanceof Error ? error.message : "Image upload failed."
      )
    }
  }

  async function handleSignature(
    index: number,
    event: ChangeEvent<HTMLInputElement>
  ) {
    const file = event.target.files?.[0]
    event.target.value = ""
    if (!file) return
    setUploadError("")
    if (!["image/png", "image/jpeg"].includes(file.type))
      return setUploadError("E-signatures must be PNG or JPEG.")
    try {
      const image_data = await blueSignatureDataUrl(file, 180 * 1024)
      setForm((current) => ({
        ...current,
        signature_blocks: current.signature_blocks.map((block, i) =>
          i === index ? { ...block, image_data } : block
        ),
      }))
    } catch (error) {
      setUploadError(
        error instanceof Error ? error.message : "Image upload failed."
      )
    }
  }

  async function handleBackground(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ""
    if (!file) return
    setUploadError("")
    const extension = file.name.split(".").pop()?.toLowerCase()
    if (extension === "svg" || file.type === "image/svg+xml") {
      if (file.size > 30_000)
        return setUploadError("Choose an SVG background no larger than 30 KB.")
      const svg = await file.text()
      if (!/<svg\b/i.test(svg))
        return setUploadError("The selected file is not a valid SVG image.")
      setForm((current) => ({ ...current, background_svg: svg }))
      return
    }
    if (!["png", "jpg", "jpeg"].includes(extension ?? ""))
      return setUploadError("Choose a PNG, JPG, JPEG, or SVG background.")
    const mimeType = extension === "png" ? "image/png" : "image/jpeg"
    if (file.type && file.type !== mimeType)
      return setUploadError("The selected image type does not match its file.")
    try {
      const image = await dataUrl(file, 2 * 1024 * 1024)
      const normalizedImage = image.replace(
        /^data:[^;,]+;base64,/,
        `data:${mimeType};base64,`
      )
      setForm((current) => ({ ...current, background_svg: normalizedImage }))
    } catch (error) {
      setUploadError(
        error instanceof Error ? error.message : "Could not read the image."
      )
    }
  }

  const certificatePreview = (
    <div
      className="[container-type:inline-size] relative w-full overflow-hidden"
      style={{
        aspectRatio:
          previewState.orientation === "LANDSCAPE" ? "297 / 210" : "210 / 297",
      }}
    >
      <div
        className="absolute inset-0 flex flex-col items-center justify-center bg-cover px-[7%] pt-[5%] pb-[15%] text-center leading-[1.4] [overflow-wrap:anywhere]"
        style={{
          color: previewState.text_color,
          fontFamily: {
            SANS: "Arial, sans-serif",
            CLASSIC: "Georgia, serif",
            SERIF: "'Times New Roman', serif",
          }[previewState.font_family],
          backgroundColor: "#fffdf9",
          backgroundImage: previewState.background_svg
            ? `url("${certificateBackgroundUrl(previewState.background_svg)}")`
            : undefined,
        }}
      >
        <div
          className={`mb-[2%] flex w-full items-center gap-[4%] ${previewState.organization_logo_data || previewState.organization_name?.trim() ? "justify-between" : "justify-center"}`}
        >
          <Image
            src="/images/brand/logo.png"
            alt="VMIS logo"
            width={100}
            height={100}
            className="h-[6cqw] w-auto max-w-[22%] object-contain"
          />
          {previewState.organization_logo_data ? (
            <Image
              src={previewState.organization_logo_data}
              alt="Organization / Institution logo"
              width={100}
              height={100}
              unoptimized
              className="ml-auto h-[6cqw] w-auto max-w-[22%] object-contain"
            />
          ) : previewState.organization_name?.trim() ? (
            <span className="max-w-[28%] text-[1.6cqw] font-semibold">
              {previewState.organization_name}
            </span>
          ) : null}
        </div>
        <p
          className="max-w-full text-[1.8cqw] font-semibold tracking-[0.18em]"
          style={{ color: previewState.accent_color }}
        >
          {previewState.brand_label}
        </p>
        <h2 className="mt-[2%] max-w-full text-[4cqw] leading-[1.1] font-bold">
          {previewState.certificate_title}
        </h2>
        <p className="mt-[2%] text-[2.2cqw]">{previewState.intro_text}</p>
        <p className="mt-[1%] w-[60%] max-w-full border-b border-current/30 pb-[0.5cqw] text-[4.2cqw] font-bold">
          Volunteer name
        </p>
        <p
          className="mt-[1%] leading-[1.2]"
          style={{ fontSize: `${previewParticipationFontSize}cqw` }}
        >
          {previewParticipationText}
        </p>
        <p className="mt-[1%] max-w-full text-[3.2cqw] font-semibold">
          Event name
        </p>
        {(previewState.show_event_type || previewState.show_event_date) && (
          <p
            className="mt-[1%] text-[1.9cqw] opacity-80"
            style={{ color: previewState.accent_color }}
          >
            {[
              previewState.show_event_type && "Event type",
              previewState.show_event_date && "Event date",
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        )}
        {previewState.show_certificate_number && (
          <p
            className="mt-[2%] text-[1.7cqw] opacity-80"
            style={{ color: previewState.accent_color }}
          >
            Certificate no. VMIS-2026-000001
          </p>
        )}
        <div className="absolute right-[7%] bottom-[7%] left-[7%] z-10 flex min-h-[7cqw] items-end justify-center gap-[8%]">
          {previewSigners.map((signer, index) => (
            <div
              key={index}
              className="flex min-h-[7cqw] min-w-0 flex-1 flex-col items-center text-[1.5cqw]"
            >
              {signer.image_data && (
                <Image
                  src={signer.image_data}
                  alt={`${signer.name || "Authorized"} signature`}
                  width={200}
                  height={80}
                  unoptimized
                  className="mb-[0.5cqw] h-[4cqw] w-auto max-w-full object-contain"
                  style={{
                    filter:
                      "brightness(0) saturate(100%) invert(20%) sepia(86%) saturate(2495%) hue-rotate(212deg) brightness(98%) contrast(97%)",
                  }}
                />
              )}
              <span
                aria-hidden="true"
                className="mb-[0.5cqw] block w-full border-t"
                style={{
                  borderColor:
                    "color-mix(in srgb, currentColor 30%, transparent)",
                }}
              />
              <span className="max-w-full truncate text-[1.7cqw] font-semibold">
                {signer.name}
              </span>
              <span>{signer.title}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )

  const editorPanel = (
    <Card className="min-w-0 border border-border ring-0">
      <CardHeader className="grid-cols-[minmax(0,1fr)_auto] items-start gap-x-3 gap-y-2 sm:gap-x-4 sm:gap-y-0">
        <div className="contents sm:block sm:min-w-0 sm:space-y-1">
          <CardTitle className="col-start-1 row-start-1 text-sm sm:text-base">
            Create a new version
          </CardTitle>
          <CardDescription className="col-span-2 row-start-2 break-words">
            Edit the certificate, review the preview, then save a new version.
            Fields marked * are required.
          </CardDescription>
        </div>
        <div className="col-start-2 row-start-1 justify-self-end">
          <Button
            type="submit"
            form="certificate-template-form"
            aria-label="Save new version"
            disabled={!canCreate || save.isPending}
          >
            {save.isPending ? (
              <LoaderCircle className="animate-spin" />
            ) : (
              <Save />
            )}
            <span className="sm:hidden">Save</span>
            <span className="hidden sm:inline">Save new version</span>
          </Button>
        </div>
      </CardHeader>
      <CardContent className="@container/editor">
        <form
          id="certificate-template-form"
          className="space-y-6"
          onSubmit={(event) => {
            event.preventDefault()
            setMessage("")
            setUploadError("")
            if (
              !form.template_name.trim() ||
              !form.brand_label.trim() ||
              !form.certificate_title.trim() ||
              !form.intro_text.trim() ||
              !form.participation_text.trim()
            ) {
              setEditorTab("text")
              setUploadError("Complete the required text fields before saving.")
              return
            }
            if (participationWordCount > PARTICIPATION_WORD_LIMIT) {
              setEditorTab("text")
              setUploadError(
                `Keep the participation phrase to ${PARTICIPATION_WORD_LIMIT} words or fewer.`
              )
              return
            }
            if (hasIncompleteSigner) {
              setEditorTab("signatures")
              setUploadError(
                "Add each signer's name, title, and signature image."
              )
              return
            }
            save.mutate({ ...form, layout_json: null })
          }}
        >
          {(uploadError || save.isError) && (
            <p role="alert" className="text-sm text-destructive">
              {uploadError ||
                save.error?.message ||
                "Could not save the template."}
            </p>
          )}
          {message && (
            <p role="status" className="text-sm text-muted-foreground">
              {message}
            </p>
          )}
          <Tabs
            value={editorTab}
            onValueChange={(value) => setEditorTab(String(value))}
          >
            <TabsList aria-label="Certificate editor sections">
              <TabsTrigger value="text">Text</TabsTrigger>
              <TabsTrigger value="branding">Design &amp; logos</TabsTrigger>
              <TabsTrigger value="signatures">Signatures</TabsTrigger>
            </TabsList>
            <TabsContent value="text" className="space-y-6 pt-4">
              <section className="grid gap-4 @min-[38rem]/editor:grid-cols-2">
                {(
                  [
                    ["template_name", "Template name"],
                    ["brand_label", "Text above the title"],
                    ["certificate_title", "Certificate title"],
                    ["intro_text", "Opening sentence"],
                  ] as const
                ).map(([field, label]) => (
                  <div
                    key={field}
                    className={`min-w-0 space-y-2 ${field === "certificate_title" || field === "intro_text" ? "@min-[38rem]/editor:col-span-2" : ""}`}
                  >
                    <Label htmlFor={field}>
                      {label} <span className="text-destructive">*</span>
                    </Label>
                    <Input
                      id={field}
                      aria-required="true"
                      value={form[field]}
                      maxLength={
                        field === "template_name" || field === "brand_label"
                          ? 120
                          : field === "certificate_title"
                            ? 160
                            : field === "intro_text"
                              ? 240
                              : 160
                      }
                      onChange={(event) =>
                        setForm((current) => ({
                          ...current,
                          [field]: event.target.value,
                        }))
                      }
                    />
                  </div>
                ))}
              </section>

              <section className="min-w-0 space-y-2">
                <Label htmlFor="participation_text">
                  Participation phrase{" "}
                  <span className="text-destructive">*</span>
                </Label>
                <Textarea
                  id="participation_text"
                  aria-required="true"
                  aria-describedby="participation-text-count participation-text-help"
                  aria-invalid={
                    participationWordCount > PARTICIPATION_WORD_LIMIT
                  }
                  value={form.participation_text}
                  rows={5}
                  onChange={(event) => {
                    setForm((current) => ({
                      ...current,
                      participation_text: event.target.value,
                    }))
                    if (
                      event.target.value.trim().split(/\s+/).length <=
                      PARTICIPATION_WORD_LIMIT
                    ) {
                      setUploadError((current) =>
                        current.startsWith("Keep the participation phrase")
                          ? ""
                          : current
                      )
                    }
                  }}
                />
                <p
                  id="participation-text-count"
                  className={`text-right text-xs ${participationWordCount > PARTICIPATION_WORD_LIMIT ? "text-destructive" : "text-muted-foreground"}`}
                >
                  {participationWordCount}/{PARTICIPATION_WORD_LIMIT} words
                </p>
                {participationWordCount > 100 && (
                  <p className="text-sm text-muted-foreground">
                    Long phrases appear smaller on the certificate. Check the
                    preview before saving.
                  </p>
                )}
                <p
                  id="participation-text-help"
                  className="text-sm text-muted-foreground"
                >
                  Use{" "}
                  <code className="font-semibold text-foreground">
                    {"{{volunteer_cid}}"}
                  </code>{" "}
                  where the recipient’s masked CID belongs. Do not enter a
                  person’s CID here; VMIS shows “CID unavailable” when needed.
                </p>
              </section>
            </TabsContent>
            <TabsContent value="branding" className="space-y-6 pt-4">
              <section className="space-y-4">
                <div>
                  <h3 className="font-medium">
                    Organization / Institution details
                  </h3>
                  <p className="text-sm text-muted-foreground">
                    VMIS stays on the left. Add the Organization / Institution,
                    cluster, or institution mark on the right.
                  </p>
                </div>
                <div className="grid gap-3 @min-[38rem]/editor:grid-cols-2">
                  <div className="min-w-0 space-y-2">
                    <Label htmlFor="organization_name">
                      Organization / Institution
                    </Label>
                    <Input
                      id="organization_name"
                      value={form.organization_name ?? ""}
                      maxLength={160}
                      onChange={(event) =>
                        setForm((current) => ({
                          ...current,
                          organization_name: event.target.value,
                        }))
                      }
                    />
                  </div>
                  <div className="min-w-0 space-y-2">
                    <Label htmlFor="organization_logo">
                      Organization / Institution logo (optional)
                    </Label>
                    <Input
                      id="organization_logo"
                      type="file"
                      accept="image/png,image/jpeg"
                      onChange={(event) => void handleLogo(event)}
                    />
                  </div>
                </div>
                {form.organization_logo_data && (
                  <div className="flex items-center gap-3">
                    <Image
                      src={form.organization_logo_data}
                      alt="Organization / Institution logo preview"
                      width={128}
                      height={48}
                      unoptimized
                      className="h-12 max-w-32 object-contain"
                    />
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        setForm((current) => ({
                          ...current,
                          organization_logo_data: null,
                        }))
                      }
                    >
                      <Trash2 />
                      Remove logo
                    </Button>
                  </div>
                )}
              </section>

              <section className="grid grid-cols-2 gap-4">
                <div className="min-w-0 space-y-2">
                  <Label>Page size and orientation</Label>
                  <Select
                    value={form.orientation}
                    onValueChange={(value) =>
                      value &&
                      setForm((current) => ({
                        ...current,
                        orientation: value as FormState["orientation"],
                      }))
                    }
                  >
                    <SelectTrigger className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="LANDSCAPE">A4 landscape</SelectItem>
                      <SelectItem value="PORTRAIT">A4 portrait</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="min-w-0 space-y-2">
                  <Label>Font style</Label>
                  <Select
                    value={form.font_family}
                    onValueChange={(value) =>
                      value &&
                      setForm((current) => ({
                        ...current,
                        font_family: value as FormState["font_family"],
                      }))
                    }
                  >
                    <SelectTrigger className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="SERIF">Serif</SelectItem>
                      <SelectItem value="SANS">Sans serif</SelectItem>
                      <SelectItem value="CLASSIC">Classic serif</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="min-w-0 space-y-2">
                  <Label htmlFor="accent_color">
                    Border and top text color
                  </Label>
                  <Input
                    id="accent_color"
                    type="color"
                    className="h-10 w-20 p-1"
                    value={form.accent_color}
                    onChange={(event) =>
                      setForm((current) => ({
                        ...current,
                        accent_color: event.target.value,
                      }))
                    }
                  />
                  <p className="text-sm text-muted-foreground">
                    Changes the certificate border and the text above its title.
                  </p>
                </div>
                <div className="min-w-0 space-y-2">
                  <Label htmlFor="text_color">Text color</Label>
                  <Input
                    id="text_color"
                    type="color"
                    className="h-10 w-20 p-1"
                    value={form.text_color}
                    onChange={(event) =>
                      setForm((current) => ({
                        ...current,
                        text_color: event.target.value,
                      }))
                    }
                  />
                </div>
              </section>

              <section className="space-y-4">
                <div>
                  <h3 className="font-medium">Certificate background</h3>
                  <p className="text-sm text-muted-foreground">
                    Choose a ready-made design or upload a background image.
                  </p>
                </div>
                <div className="grid gap-3 @min-[38rem]/editor:grid-cols-2">
                  <div className="min-w-0 space-y-2">
                    <Label>Ready-made backgrounds</Label>
                    <Select
                      value={
                        form.background_svg === null
                          ? "none"
                          : (Object.entries(themes).find(
                              ([, svg]) => svg === form.background_svg
                            )?.[0] ?? "custom")
                      }
                      onValueChange={(value) => {
                        if (value === "none")
                          setForm((current) => ({
                            ...current,
                            background_svg: null,
                          }))
                        else if (value && value in themes)
                          setForm((current) => ({
                            ...current,
                            background_svg:
                              themes[value as keyof typeof themes],
                          }))
                      }}
                    >
                      <SelectTrigger className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="none">No background</SelectItem>
                        <SelectItem value="classic">Classic paper</SelectItem>
                        <SelectItem value="bhutan">Bhutan warmth</SelectItem>
                        <SelectItem value="modern">Modern frame</SelectItem>
                        {form.background_svg !== null &&
                          !Object.values(themes).includes(
                            form.background_svg as never
                          ) && (
                            <SelectItem value="custom">
                              Uploaded background
                            </SelectItem>
                          )}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="min-w-0 space-y-2">
                    <Label htmlFor="background_svg">
                      Upload custom background
                    </Label>
                    <Input
                      id="background_svg"
                      type="file"
                      accept="image/png,image/jpeg,image/svg+xml,.png,.jpg,.jpeg,.svg"
                      onChange={(event) => void handleBackground(event)}
                    />
                    <p className="text-sm text-muted-foreground">
                      PNG, JPG, or JPEG up to 2 MB. SVG up to 30 KB.
                    </p>
                  </div>
                </div>
              </section>

              <section className="space-y-4">
                <h3 className="font-medium">Details to show</h3>
                {(
                  [
                    ["show_event_type", "Event type"],
                    ["show_event_date", "Event date"],
                    ["show_certificate_number", "Certificate number"],
                  ] as const
                ).map(([field, label]) => (
                  <div
                    key={field}
                    className="flex items-center justify-between gap-4"
                  >
                    <Label htmlFor={field}>{label}</Label>
                    <Switch
                      id={field}
                      checked={form[field]}
                      onCheckedChange={(checked) =>
                        setForm((current) => ({
                          ...current,
                          [field]: checked,
                        }))
                      }
                    />
                  </div>
                ))}
              </section>
            </TabsContent>
            <TabsContent value="signatures" className="space-y-6 pt-4">
              <section className="space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="font-medium">
                      Authorized signatures{" "}
                      <span className="text-destructive">*</span>
                    </h3>
                    <p className="text-sm text-muted-foreground">
                      Add at least one and up to three signature images. Each
                      signature needs a printed name and title.
                    </p>
                  </div>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={form.signature_blocks.length >= 3}
                    onClick={() =>
                      setForm((current) => ({
                        ...current,
                        signature_blocks: [
                          ...current.signature_blocks,
                          { image_data: "", name: "", title: "" },
                        ],
                      }))
                    }
                  >
                    <Plus />
                    Add signature
                  </Button>
                </div>
                {form.signature_blocks.map((signer, index) => (
                  <div
                    key={index}
                    className="grid gap-3 rounded-md border p-3 @min-[38rem]/editor:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]"
                  >
                    <div className="min-w-0 space-y-2">
                      <Label htmlFor={`signer-name-${index}`}>
                        Signer name <span className="text-destructive">*</span>
                      </Label>
                      <Input
                        id={`signer-name-${index}`}
                        aria-required="true"
                        value={signer.name}
                        maxLength={120}
                        onChange={(event) =>
                          setForm((current) => ({
                            ...current,
                            signature_blocks: current.signature_blocks.map(
                              (row, i) =>
                                i === index
                                  ? { ...row, name: event.target.value }
                                  : row
                            ),
                          }))
                        }
                      />
                    </div>
                    <div className="min-w-0 space-y-2">
                      <Label htmlFor={`signer-title-${index}`}>
                        Title / position{" "}
                        <span className="text-destructive">*</span>
                      </Label>
                      <Input
                        id={`signer-title-${index}`}
                        aria-required="true"
                        value={signer.title}
                        maxLength={120}
                        onChange={(event) =>
                          setForm((current) => ({
                            ...current,
                            signature_blocks: current.signature_blocks.map(
                              (row, i) =>
                                i === index
                                  ? { ...row, title: event.target.value }
                                  : row
                            ),
                          }))
                        }
                      />
                    </div>
                    <div className="space-y-2 @min-[38rem]/editor:col-span-2 @min-[38rem]/editor:col-start-1">
                      <Label htmlFor={`signer-image-${index}`}>
                        Signature image (PNG or JPEG){" "}
                        <span className="text-destructive">*</span>
                      </Label>
                      <Input
                        id={`signer-image-${index}`}
                        aria-required="true"
                        type="file"
                        accept="image/png,image/jpeg"
                        onChange={(event) => void handleSignature(index, event)}
                      />
                      {signer.image_data && (
                        <Image
                          src={signer.image_data}
                          alt={`${signer.name || "Signer"} signature preview`}
                          width={192}
                          height={48}
                          unoptimized
                          className="h-12 max-w-48 object-contain"
                        />
                      )}
                    </div>
                    {form.signature_blocks.length > 1 && (
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        aria-label={`Remove signature ${index + 1}`}
                        className="@min-[38rem]/editor:col-start-3 @min-[38rem]/editor:row-start-1"
                        onClick={() =>
                          setForm((current) => ({
                            ...current,
                            signature_blocks: current.signature_blocks.filter(
                              (_, i) => i !== index
                            ),
                          }))
                        }
                      >
                        <Trash2 />
                      </Button>
                    )}
                  </div>
                ))}
              </section>
            </TabsContent>
          </Tabs>

          {!canCreate ? (
            <p className="text-sm text-muted-foreground">
              You need certificate template create permission to save a new
              version.
            </p>
          ) : hasIncompleteSigner ? (
            <p className="text-sm text-muted-foreground">
              Add each signer’s name, title, and e-signature image before
              saving.
            </p>
          ) : null}
        </form>
      </CardContent>
    </Card>
  )

  const previewPanel = (
    <Card className="min-w-0 border border-border ring-0">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle>Live preview</CardTitle>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Enlarge certificate preview"
            title="Enlarge certificate preview"
            onClick={() => {
              setPreviewForm(null)
              setPreviewDocx(false)
              setPreviewTemplateId(null)
              setPreviewOpen(true)
            }}
          >
            <Maximize2 aria-hidden="true" />
          </Button>
        </div>
        <CardDescription>
          Preview resizes with the divider. Downloaded certificates use the
          selected A4 orientation.
        </CardDescription>
      </CardHeader>
      <CardContent>{certificatePreview}</CardContent>
    </Card>
  )

  const historyPanel = (
    <Card className="border border-border ring-0">
      <CardHeader>
        <CardTitle>Version history</CardTitle>
        <CardDescription>
          {templates.length} saved{" "}
          {templates.length === 1 ? "version" : "versions"}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {query.isLoading ? (
          <div
            aria-busy="true"
            aria-label="Loading certificate templates"
            className="space-y-3"
          >
            {Array.from({ length: 3 }, (_, index) => (
              <div
                key={index}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3"
              >
                <div className="space-y-2">
                  <Skeleton className="h-4 w-44" />
                  <Skeleton className="h-3 w-32" />
                </div>
                <Skeleton className="h-9 w-24" />
              </div>
            ))}
          </div>
        ) : templates.length === 0 ? (
          <EmptyState
            icon={Award}
            title="No certificate versions yet"
            description="Create and save a version, then activate it for new certificates."
            className="border-0 bg-transparent"
          />
        ) : (
          templates.map((template) => (
            <div
              key={template.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3"
            >
              <div>
                <p className="font-medium">
                  {template.template_name} · v{template.version}
                </p>
                <p className="text-sm text-muted-foreground">
                  {template.certificate_title} · A4{" "}
                  {template.orientation.toLowerCase()} ·{" "}
                  {template.document_template_format === "DOCX"
                    ? "DOCX document"
                    : "Visual design"}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => openTemplatePreview(template)}
                >
                  <Eye aria-hidden="true" />
                  Preview
                </Button>
                {template.is_active ? (
                  <StatusBadge>Active</StatusBadge>
                ) : (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={!canActivate || activate.isPending}
                    onClick={() => activate.mutate(template.id)}
                  >
                    {activate.isPending ? (
                      <LoaderCircle className="animate-spin" />
                    ) : null}
                    Activate
                  </Button>
                )}
                {template.is_in_use ? (
                  <span className="text-sm text-muted-foreground">
                    In use by an event
                  </span>
                ) : canDelete && !template.is_active ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setTemplatePendingDelete(template)}
                  >
                    <Trash2 />
                    Delete version
                  </Button>
                ) : null}
              </div>
            </div>
          ))
        )}
        {activate.isError && (
          <p role="alert" className="text-sm text-destructive">
            {activate.error.message}
          </p>
        )}
        {removeTemplate.isError && (
          <p role="alert" className="text-sm text-destructive">
            {removeTemplate.error.message}
          </p>
        )}
        {!canCreate && (
          <p className="text-sm text-muted-foreground">
            You can view versions, but lack permission to create them.
          </p>
        )}
      </CardContent>
    </Card>
  )

  return (
    <main ref={workspaceRef} className="min-w-0 space-y-6 p-4 md:p-6">
      <header className="space-y-1">
        <PageTitle icon={Award}>Certificate templates</PageTitle>
        <p className="text-sm text-muted-foreground">
          Build a reusable certificate, preview it at A4 size, then activate a
          saved version for future certificates.
        </p>
      </header>
      {active ? (
        <div className="grid grid-cols-[auto_minmax(0,1fr)] items-start gap-3 border-b pb-4 sm:flex sm:flex-wrap sm:items-center">
          <StatusBadge>Active</StatusBadge>
          <div className="min-w-0 flex-1">
            <p className="font-medium break-words">
              {active.template_name} · v{active.version}
            </p>
            <p className="text-sm text-muted-foreground">
              {active.document_template_format === "DOCX"
                ? "DOCX document"
                : "Visual design"}{" "}
              · A4 {active.orientation.toLowerCase()}
            </p>
          </div>
          <Button
            type="button"
            variant="outline"
            className="col-span-2 justify-self-end sm:ml-auto"
            onClick={() => openTemplatePreview(active)}
          >
            <Eye aria-hidden="true" />
            Preview active
          </Button>
        </div>
      ) : query.isLoading ? (
        <Skeleton className="h-12 w-full" />
      ) : !query.isError ? (
        <p className="border-b pb-4 text-sm text-muted-foreground">
          No active certificate template. Save and activate a version to use it
          for new certificates.
        </p>
      ) : null}
      {query.isError ? (
        <Card className="border border-border ring-0">
          <CardContent className="p-5 text-sm text-destructive">
            {query.error.message}
          </CardContent>
        </Card>
      ) : isNarrow ? (
        <div className="grid min-w-0 gap-6">
          {editorPanel}
          {previewPanel}
        </div>
      ) : (
        <ResizablePanelGroup orientation="horizontal" className="items-stretch">
          <ResizablePanel
            id="certificate-editor"
            defaultSize="55%"
            minSize="420px"
            className="min-w-0"
          >
            {editorPanel}
          </ResizablePanel>
          <ResizableHandle
            withHandle
            className="mx-3"
            aria-label="Resize certificate editor and preview"
          />
          <ResizablePanel
            id="certificate-preview"
            defaultSize="45%"
            minSize="400px"
            className="min-w-0"
          >
            {previewPanel}
          </ResizablePanel>
        </ResizablePanelGroup>
      )}
      {!query.isError && historyPanel}
      <Dialog
        open={previewOpen}
        onOpenChange={(open) => {
          setPreviewOpen(open)
          if (!open) {
            setPreviewForm(null)
            setPreviewDocx(false)
            setPreviewTemplateId(null)
            setDocxPreviewUrl(null)
          }
        }}
      >
        <DialogContent className="flex h-[calc(100svh-2rem)] max-h-[1120px] w-[min(96vw,1300px)] max-w-none min-w-0 flex-col gap-0 overflow-hidden p-0 sm:max-w-none">
          <DialogHeader className="shrink-0 border-b p-4 pr-12">
            <DialogTitle>Certificate preview</DialogTitle>
            <DialogDescription>
              {previewDocx
                ? "Saved DOCX document with sample recipient and event details."
                : `A4 ${previewState.orientation.toLowerCase()} / Sample recipient details`}
            </DialogDescription>
          </DialogHeader>
          {previewDocx ? (
            <div className="flex min-h-0 flex-1 items-center justify-center overflow-hidden p-4">
              {docxPreview.isPending ||
              (docxPreview.isSuccess && !docxPreviewUrl) ? (
                <div
                  className="flex items-center gap-2 text-sm text-muted-foreground"
                  role="status"
                >
                  <LoaderCircle
                    className="size-4 animate-spin"
                    aria-hidden="true"
                  />
                  Preparing sample PDF...
                </div>
              ) : docxPreview.isError ? (
                <div className="space-y-3 text-center">
                  <p role="alert" className="text-sm text-destructive">
                    {docxPreview.error.message}
                  </p>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => void docxPreview.refetch()}
                  >
                    Try again
                  </Button>
                </div>
              ) : docxPreviewUrl ? (
                <iframe
                  title="Sample DOCX certificate PDF"
                  src={docxPreviewUrl}
                  className="h-full w-full border-0"
                />
              ) : null}
            </div>
          ) : (
            <div className="[container-type:size] flex min-h-0 flex-1 items-center justify-center overflow-hidden p-4">
              <div
                style={{
                  width: `min(100cqw, calc(100cqh * ${previewState.orientation === "LANDSCAPE" ? "297 / 210" : "210 / 297"}))`,
                }}
              >
                {certificatePreview}
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
      <Dialog
        open={Boolean(templatePendingDelete)}
        onOpenChange={(open) => {
          if (!open && !removeTemplate.isPending) setTemplatePendingDelete(null)
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete inactive template version?</DialogTitle>
            <DialogDescription>
              {templatePendingDelete?.template_name} · v
              {templatePendingDelete?.version} will be permanently removed.
              Active versions and versions already used by an event cannot be
              deleted.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              disabled={removeTemplate.isPending}
              onClick={() => setTemplatePendingDelete(null)}
            >
              Keep version
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={!templatePendingDelete || removeTemplate.isPending}
              onClick={() =>
                templatePendingDelete &&
                removeTemplate.mutate(templatePendingDelete.id)
              }
            >
              {removeTemplate.isPending ? (
                <LoaderCircle className="animate-spin" />
              ) : (
                <Trash2 />
              )}
              Delete version
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </main>
  )
}
