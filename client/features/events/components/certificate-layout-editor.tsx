"use client"

import {
  Fragment,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react"
import type { KeyboardEvent } from "react"
import {
  Image as KonvaImage,
  Layer,
  Rect,
  Stage,
  Text,
  Transformer,
} from "react-konva"
import type Konva from "konva"
import type {
  CertificateLayoutElement,
  CertificateVisualLayout,
} from "@/features/events/api/certificate-templates-api"
import { Copy, Redo2, RotateCcw, Trash2, Undo2, Upload } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"

export type { CertificateLayoutElement, CertificateVisualLayout }

const fields = [
  ["participant_name", "Volunteer name"],
  ["volunteer_cid", "Volunteer CID"],
  ["event_name", "Event name"],
  ["event_date", "Event date"],
  ["event_type", "Event type"],
  ["certificate_number", "Certificate number"],
  ["organization_name", "Organization name"],
  ["signer_name", "Signer name"],
  ["signer_title", "Signer title"],
  ["issue_date", "Issue date"],
] as const

const samples: Record<string, string> = {
  participant_name: "Volunteer name",
  volunteer_cid: "CID 12345678",
  event_name: "Event name",
  event_date: "2 Nov 2026",
  event_type: "Community service",
  certificate_number: "VMIS-2026-000001",
  organization_name: "Organization name",
  signer_name: "Signer name",
  signer_title: "Title / position",
  issue_date: "2 Nov 2026",
}

function makeElement(
  type: CertificateLayoutElement["type"],
  index: number
): CertificateLayoutElement {
  return {
    id: `element-${crypto.randomUUID().replaceAll("-", "")}`,
    type,
    field: type === "dynamic_text" ? "participant_name" : null,
    text: type === "static_text" ? "Certificate of Participation" : null,
    file_id: null,
    x: 0.22,
    y: 0.28 + Math.min(index, 4) * 0.06,
    width: 0.56,
    height: 0.12,
    font_family: "SERIF",
    font_size: type === "dynamic_text" ? 38 : 28,
    font_weight: type === "dynamic_text" ? "bold" : "normal",
    color: "#29231F",
    alignment: "center",
    rotation: 0,
    z_index: index,
  }
}

export function createDefaultCertificateLayout(
  orientation: CertificateVisualLayout["orientation"]
): CertificateVisualLayout {
  const elements: CertificateLayoutElement[] = [
    {
      ...makeElement("static_text", 0),
      id: "brand-line",
      text: "VMIS · VOLUNTEER PARTICIPATION",
      x: 0.12,
      y: 0.04,
      width: 0.76,
      height: 0.05,
      font_size: 14,
      font_weight: "bold",
      color: "#c2410c",
    },
    {
      ...makeElement("static_text", 1),
      id: "certificate-title",
      text: "Certificate of Participation",
      x: 0.15,
      y: 0.12,
      width: 0.7,
      height: 0.1,
      font_size: 34,
      font_weight: "bold",
    },
    {
      ...makeElement("static_text", 2),
      id: "certificate-intro",
      text: "This certifies that",
      x: 0.2,
      y: 0.29,
      width: 0.6,
      height: 0.06,
      font_size: 20,
    },
    {
      ...makeElement("dynamic_text", 3),
      id: "participant-name",
      field: "participant_name",
      x: 0.15,
      y: 0.37,
      width: 0.7,
      height: 0.1,
      font_size: 36,
      font_weight: "bold",
    },
    {
      ...makeElement("static_text", 4),
      id: "participation-line",
      text: "participated in",
      x: 0.2,
      y: 0.49,
      width: 0.6,
      height: 0.06,
      font_size: 20,
    },
    {
      ...makeElement("dynamic_text", 5),
      id: "event-name",
      field: "event_name",
      x: 0.15,
      y: 0.57,
      width: 0.7,
      height: 0.08,
      font_size: 28,
      font_weight: "bold",
    },
    {
      ...makeElement("dynamic_text", 6),
      id: "event-date",
      field: "event_date",
      x: 0.2,
      y: 0.67,
      width: 0.6,
      height: 0.06,
      font_size: 18,
    },
  ]
  return {
    orientation,
    canvas_width: 842,
    canvas_height: orientation === "LANDSCAPE" ? 595 : (1191 as const),
    elements,
  }
}

function useLoadedImage(source?: string) {
  const [image, setImage] = useState<HTMLImageElement | undefined>()
  useEffect(() => {
    if (!source) return
    const next = new window.Image()
    next.onload = () => setImage(next)
    next.src = source
  }, [source])
  return image
}

function CanvasBackground({
  source,
  x = 0,
  y = 0,
  width,
  height,
}: {
  source?: string
  x?: number
  y?: number
  width: number
  height: number
}) {
  const image = useLoadedImage(source)
  return image ? (
    <KonvaImage
      image={image}
      x={x}
      y={y}
      width={width}
      height={height}
      listening={false}
    />
  ) : null
}

function CanvasImage({
  element,
  width,
  height,
  source,
  onSelect,
  onChange,
  readOnly = false,
}: {
  element: CertificateLayoutElement
  width: number
  height: number
  source?: string
  onSelect: () => void
  onChange: (patch: Partial<CertificateLayoutElement>) => void
  readOnly?: boolean
}) {
  const image = useLoadedImage(source)
  const ref = useRef<Konva.Image>(null)
  return (
    <KonvaImage
      id={element.id}
      ref={ref}
      image={image}
      x={element.x * width}
      y={element.y * height}
      width={element.width * width}
      height={element.height * height}
      draggable={!readOnly}
      onClick={readOnly ? undefined : onSelect}
      onTap={readOnly ? undefined : onSelect}
      onDragEnd={
        readOnly
          ? undefined
          : (event) =>
              onChange({
                x: Math.max(
                  0,
                  Math.min(1 - element.width, event.target.x() / width)
                ),
                y: Math.max(
                  0,
                  Math.min(1 - element.height, event.target.y() / height)
                ),
              })
      }
      onTransformEnd={
        readOnly
          ? undefined
          : () => {
              const node = ref.current
              if (!node) return
              const w = Math.max(
                0.03,
                Math.min(1, (node.width() * node.scaleX()) / width)
              )
              const h = Math.max(
                0.03,
                Math.min(1, (node.height() * node.scaleY()) / height)
              )
              const x = Math.max(0, Math.min(1 - w, node.x() / width))
              const y = Math.max(0, Math.min(1 - h, node.y() / height))
              onChange({
                x,
                y,
                width: w,
                height: h,
                rotation: Math.max(
                  -180,
                  Math.min(180, Math.round(node.rotation()))
                ),
              })
              node.scaleX(1)
              node.scaleY(1)
            }
      }
    />
  )
}

export function CertificateLayoutEditor({
  layout,
  onChange,
  imageSources = {},
  onUploadImage,
  readOnly = false,
  backgroundSource,
  sampleValues = {},
  logoSources = [],
  organizationName = "",
  signers = [],
}: {
  layout: CertificateVisualLayout
  onChange: (layout: CertificateVisualLayout) => void
  imageSources?: Record<string, string>
  onUploadImage?: (
    file: File
  ) => Promise<{ fileId: string; previewUrl: string }>
  readOnly?: boolean
  backgroundSource?: string
  sampleValues?: Record<string, string>
  logoSources?: string[]
  organizationName?: string
  signers?: { image_data: string; name: string; title: string }[]
}) {
  const wrapperRef = useRef<HTMLDivElement>(null)
  const stageRef = useRef<Konva.Stage>(null)
  const transformerRef = useRef<Konva.Transformer>(null)
  const [size, setSize] = useState<{ width: number; height: number }>({
    width: 842,
    height: layout.canvas_height,
  })
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [history, setHistory] = useState<CertificateVisualLayout[]>([])
  const [future, setFuture] = useState<CertificateVisualLayout[]>([])
  const [uploadError, setUploadError] = useState("")
  const [uploading, setUploading] = useState(false)
  const selected =
    layout.elements.find((element) => element.id === selectedId) ?? null

  useEffect(() => {
    const el = wrapperRef.current
    if (!el) return
    const observer = new ResizeObserver(([entry]) =>
      setSize({
        width: Math.min(842, entry.contentRect.width),
        height:
          (Math.min(842, entry.contentRect.width) * layout.canvas_height) / 842,
      })
    )
    observer.observe(el)
    return () => observer.disconnect()
  }, [layout.canvas_height])

  useEffect(() => {
    const stage = stageRef.current
    const transformer = transformerRef.current
    if (!stage || !transformer) return
    const node = selectedId ? stage.findOne(`#${selectedId}`) : null
    transformer.nodes(node ? [node] : [])
    transformer.getLayer()?.batchDraw()
  }, [selectedId, layout.elements])

  const commit = useCallback(
    (next: CertificateVisualLayout) => {
      setHistory((items) => [...items.slice(-29), layout])
      setFuture([])
      onChange(next)
    },
    [layout, onChange]
  )
  const updateElement = (
    id: string,
    patch: Partial<CertificateLayoutElement>
  ) =>
    commit({
      ...layout,
      elements: layout.elements.map((element) =>
        element.id === id ? { ...element, ...patch } : element
      ),
    })
  const addText = (type: "static_text" | "dynamic_text") => {
    const element = makeElement(type, layout.elements.length)
    commit({ ...layout, elements: [...layout.elements, element] })
    setSelectedId(element.id)
  }
  const deleteSelected = () => {
    if (!selectedId) return
    commit({
      ...layout,
      elements: layout.elements.filter((element) => element.id !== selectedId),
    })
    setSelectedId(null)
  }
  const duplicateSelected = () => {
    if (!selected) return
    const copy = {
      ...selected,
      id: `element-${crypto.randomUUID().replaceAll("-", "")}`,
      x: Math.min(1 - selected.width, selected.x + 0.025),
      y: Math.min(1 - selected.height, selected.y + 0.025),
      z_index: layout.elements.length,
    }
    commit({ ...layout, elements: [...layout.elements, copy] })
    setSelectedId(copy.id)
  }
  const resetLayout = () => {
    commit(createDefaultCertificateLayout(layout.orientation))
    setSelectedId(null)
  }
  const moveSelected = (event: KeyboardEvent<HTMLDivElement>) => {
    if (!selected || readOnly || event.altKey || event.ctrlKey || event.metaKey)
      return
    const target = event.target
    if (
      target instanceof HTMLElement &&
      target.closest(
        "input, textarea, select, [contenteditable='true'], [role='combobox']"
      )
    )
      return
    const step = (event.shiftKey ? 10 : 1) / size.width
    const verticalStep = (event.shiftKey ? 10 : 1) / stageHeight
    const delta = {
      ArrowLeft: { x: -step, y: 0 },
      ArrowRight: { x: step, y: 0 },
      ArrowUp: { x: 0, y: -verticalStep },
      ArrowDown: { x: 0, y: verticalStep },
    }[event.key]
    if (!delta) return
    event.preventDefault()
    updateElement(selected.id, {
      x: Math.max(0, Math.min(1 - selected.width, selected.x + delta.x)),
      y: Math.max(0, Math.min(1 - selected.height, selected.y + delta.y)),
    })
  }
  const undo = () => {
    const previous = history.at(-1)
    if (!previous) return
    setHistory((items) => items.slice(0, -1))
    setFuture((items) => [layout, ...items])
    onChange(previous)
  }
  const redo = () => {
    const next = future[0]
    if (!next) return
    setFuture((items) => items.slice(1))
    setHistory((items) => [...items, layout])
    onChange(next)
  }
  const stageHeight = size.height
  const fontFamily = useMemo(
    () => ({ SERIF: "Georgia", SANS: "Arial", CLASSIC: "Times New Roman" }),
    []
  )

  return (
    <section
      className={readOnly ? "min-w-0" : "space-y-4 rounded-lg border p-4"}
    >
      {!readOnly ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-medium">Visual certificate layout</h3>
              <p className="text-sm text-muted-foreground">
                Drag elements to position them. Select a field to resize it,
                adjust its style, or change its layer order.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={!history.length}
                onClick={undo}
              >
                <Undo2 />
                Undo
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={!future.length}
                onClick={redo}
              >
                <Redo2 />
                Redo
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => addText("dynamic_text")}
              >
                Add data field
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => addText("static_text")}
              >
                Add text
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={!onUploadImage || uploading}
                onClick={() =>
                  document.getElementById("certificate-layout-image")?.click()
                }
              >
                {uploading ? (
                  "Uploading…"
                ) : (
                  <>
                    <Upload />
                    Add image
                  </>
                )}
              </Button>
              <input
                id="certificate-layout-image"
                className="sr-only"
                type="file"
                accept="image/png,image/jpeg"
                onChange={(event) => {
                  const file = event.target.files?.[0]
                  event.target.value = ""
                  if (file && onUploadImage) {
                    setUploadError("")
                    setUploading(true)
                    void onUploadImage(file)
                      .then(({ fileId }) => {
                        const item = {
                          ...makeElement("image", layout.elements.length),
                          file_id: fileId,
                          text: null,
                          field: null,
                          width: 0.16,
                          height: 0.16,
                        }
                        commit({
                          ...layout,
                          elements: [...layout.elements, item],
                        })
                        setSelectedId(item.id)
                      })
                      .catch((error: unknown) =>
                        setUploadError(
                          error instanceof Error
                            ? error.message
                            : "Image upload failed. Try again."
                        )
                      )
                      .finally(() => setUploading(false))
                  }
                }}
              />
            </div>
          </div>
          {uploadError ? (
            <p role="alert" className="text-sm text-destructive">
              {uploadError}
            </p>
          ) : null}
        </>
      ) : null}
      <div className="grid min-w-0 gap-4 xl:grid-cols-[minmax(0,1fr)_18rem]">
        <div
          ref={wrapperRef}
          className="min-w-0 overflow-hidden rounded-md bg-muted/30 p-2"
          tabIndex={readOnly ? undefined : 0}
          onKeyDown={moveSelected}
          aria-label={
            readOnly
              ? "Certificate preview"
              : "Certificate canvas. Select an item and use arrow keys to move it; hold Shift to move faster."
          }
        >
          <div
            className="mx-auto max-w-full overflow-hidden rounded-sm border bg-[#fffdf9]"
            style={{ width: size.width, height: stageHeight }}
          >
            <Stage
              ref={stageRef}
              width={size.width}
              height={stageHeight}
              onMouseDown={(event) => {
                wrapperRef.current?.focus()
                if (event.target === event.target.getStage())
                  setSelectedId(null)
              }}
              onTouchStart={(event) => {
                wrapperRef.current?.focus()
                if (event.target === event.target.getStage())
                  setSelectedId(null)
              }}
            >
              <Layer>
                <Rect
                  width={size.width}
                  height={stageHeight}
                  fill="#fffdf9"
                  listening={false}
                />
                <CanvasBackground
                  source={backgroundSource}
                  width={size.width}
                  height={stageHeight}
                />
                {logoSources.map((source, index) => (
                  <CanvasBackground
                    key={`logo-${index}`}
                    source={source}
                    x={
                      size.width *
                      (logoSources.length === 1
                        ? 0.44
                        : index === 0
                          ? 0.04
                          : 0.84)
                    }
                    y={stageHeight * 0.04}
                    width={size.width * 0.12}
                    height={stageHeight * 0.1}
                  />
                ))}
                {organizationName.trim() && !logoSources[1] ? (
                  <Text
                    x={size.width * 0.68}
                    y={stageHeight * 0.04}
                    width={size.width * 0.28}
                    height={stageHeight * 0.1}
                    text={organizationName}
                    fontSize={size.width * 0.016}
                    fontStyle="bold"
                    align="center"
                    verticalAlign="middle"
                    wrap="word"
                    ellipsis
                    listening={false}
                  />
                ) : null}
                {[...layout.elements]
                  .sort((a, b) => a.z_index - b.z_index)
                  .map((element) =>
                    element.type === "image" ? (
                      <CanvasImage
                        key={element.id}
                        element={element}
                        width={size.width}
                        height={stageHeight}
                        source={imageSources[element.file_id ?? ""]}
                        readOnly={readOnly}
                        onSelect={() => {
                          wrapperRef.current?.focus()
                          setSelectedId(element.id)
                        }}
                        onChange={(patch) => updateElement(element.id, patch)}
                      />
                    ) : (
                      <Text
                        key={element.id}
                        id={element.id}
                        x={element.x * size.width}
                        y={element.y * stageHeight}
                        width={element.width * size.width}
                        height={element.height * stageHeight}
                        text={
                          element.type === "static_text"
                            ? (element.text ?? "").replace(
                                /\{\{cid\}\}|\bvolunteer_cid\b/g,
                                sampleValues.volunteer_cid ?? "CID 12345678"
                              )
                            : (sampleValues[element.field ?? ""] ??
                              samples[element.field ?? ""] ??
                              "Volunteer name")
                        }
                        fontSize={(element.font_size * size.width) / 842}
                        fontFamily={fontFamily[element.font_family]}
                        fontStyle={element.font_weight}
                        fill={element.color}
                        align={element.alignment}
                        verticalAlign="middle"
                        wrap="word"
                        ellipsis
                        draggable={!readOnly}
                        rotation={element.rotation}
                        onClick={
                          readOnly
                            ? undefined
                            : () => {
                                wrapperRef.current?.focus()
                                setSelectedId(element.id)
                              }
                        }
                        onTap={
                          readOnly
                            ? undefined
                            : () => {
                                wrapperRef.current?.focus()
                                setSelectedId(element.id)
                              }
                        }
                        onDragEnd={
                          readOnly
                            ? undefined
                            : (event) =>
                                updateElement(element.id, {
                                  x: Math.max(
                                    0,
                                    Math.min(
                                      1 - element.width,
                                      event.target.x() / size.width
                                    )
                                  ),
                                  y: Math.max(
                                    0,
                                    Math.min(
                                      1 - element.height,
                                      event.target.y() / stageHeight
                                    )
                                  ),
                                })
                        }
                        onTransformEnd={
                          readOnly
                            ? undefined
                            : (event) => {
                                const node = event.target
                                const width = Math.max(
                                  0.04,
                                  Math.min(
                                    1,
                                    (node.width() * node.scaleX()) / size.width
                                  )
                                )
                                const height = Math.max(
                                  0.03,
                                  Math.min(
                                    1,
                                    (node.height() * node.scaleY()) /
                                      stageHeight
                                  )
                                )
                                updateElement(element.id, {
                                  x: Math.max(
                                    0,
                                    Math.min(1 - width, node.x() / size.width)
                                  ),
                                  y: Math.max(
                                    0,
                                    Math.min(1 - height, node.y() / stageHeight)
                                  ),
                                  width,
                                  height,
                                  rotation: Math.max(
                                    -180,
                                    Math.min(180, Math.round(node.rotation()))
                                  ),
                                })
                                node.scaleX(1)
                                node.scaleY(1)
                              }
                        }
                      />
                    )
                  )}
                {signers.map((signer, index) => {
                  const cell = 0.84 / Math.max(1, signers.length)
                  const left = 0.08 + index * cell
                  return (
                    <Fragment key={`signer-${index}`}>
                      {signer.image_data ? (
                        <CanvasBackground
                          source={signer.image_data}
                          x={size.width * (left + cell * 0.25)}
                          y={stageHeight * 0.86}
                          width={size.width * cell * 0.5}
                          height={stageHeight * 0.04}
                        />
                      ) : null}
                      <Text
                        x={size.width * left}
                        y={stageHeight * 0.9}
                        width={size.width * cell}
                        height={stageHeight * 0.07}
                        text={`${signer.name}\n${signer.title}`}
                        fontSize={Math.max(8, size.width * 0.016)}
                        align="center"
                        verticalAlign="middle"
                        fill="#c2410c"
                        listening={false}
                      />
                    </Fragment>
                  )
                })}
                {!readOnly ? (
                  <Transformer
                    ref={transformerRef}
                    rotateEnabled
                    keepRatio={false}
                    anchorSize={8}
                    borderStroke="#c2410c"
                    anchorStroke="#c2410c"
                    anchorFill="#fff"
                  />
                ) : null}
              </Layer>
            </Stage>
          </div>
          <p className="pt-2 text-xs text-muted-foreground">
            A4 {layout.orientation.toLowerCase()} · sample values shown ·
            printed size is fixed to A4
          </p>
        </div>
        {!readOnly ? (
          <div className="min-w-0 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-muted-foreground">
                Arrow keys move the selected item; Shift moves it farther.
              </p>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={resetLayout}
              >
                <RotateCcw />
                Reset layout
              </Button>
            </div>
            {selected ? (
              <>
                <div className="flex items-center justify-between">
                  <h4 className="font-medium">Selected element</h4>
                  <div className="flex gap-1">
                    <Button
                      type="button"
                      size="icon-sm"
                      variant="ghost"
                      aria-label="Duplicate selected element"
                      onClick={duplicateSelected}
                    >
                      <Copy />
                    </Button>
                    <Button
                      type="button"
                      size="icon-sm"
                      variant="ghost"
                      aria-label="Delete selected element"
                      onClick={deleteSelected}
                    >
                      <Trash2 />
                    </Button>
                  </div>
                </div>
                {selected.type === "dynamic_text" ? (
                  <div className="space-y-2">
                    <Label>Data field</Label>
                    <Select
                      value={selected.field ?? "participant_name"}
                      onValueChange={(value) =>
                        value && updateElement(selected.id, { field: value })
                      }
                    >
                      <SelectTrigger className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {fields.map(([value, label]) => (
                          <SelectItem key={value} value={value}>
                            {label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                ) : null}
                {selected.type === "static_text" ? (
                  <div className="space-y-2">
                    <Label>Text</Label>
                    <Textarea
                      value={selected.text ?? ""}
                      maxLength={500}
                      onChange={(event) =>
                        updateElement(selected.id, { text: event.target.value })
                      }
                      rows={3}
                    />
                  </div>
                ) : selected.type === "image" ? (
                  <p className="text-sm text-muted-foreground">
                    Uploaded private image. Drag its handles to position and
                    resize.
                  </p>
                ) : null}
                {selected.type !== "image" ? (
                  <>
                    <div className="space-y-2">
                      <Label>Font size</Label>
                      <Input
                        type="number"
                        min={8}
                        max={120}
                        value={selected.font_size}
                        onChange={(event) =>
                          updateElement(selected.id, {
                            font_size: Math.max(
                              8,
                              Math.min(120, Number(event.target.value) || 8)
                            ),
                          })
                        }
                      />
                    </div>
                    <div className="space-y-2">
                      <Label>Text color</Label>
                      <Input
                        type="color"
                        value={selected.color}
                        onChange={(event) =>
                          updateElement(selected.id, {
                            color: event.target.value,
                          })
                        }
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <div className="space-y-2">
                        <Label>Typeface</Label>
                        <Select
                          value={selected.font_family}
                          onValueChange={(value) =>
                            value &&
                            updateElement(selected.id, {
                              font_family:
                                value as CertificateLayoutElement["font_family"],
                            })
                          }
                        >
                          <SelectTrigger className="w-full">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="SERIF">Serif</SelectItem>
                            <SelectItem value="SANS">Sans serif</SelectItem>
                            <SelectItem value="CLASSIC">
                              Classic serif
                            </SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <div className="space-y-2">
                        <Label>Alignment</Label>
                        <Select
                          value={selected.alignment}
                          onValueChange={(value) =>
                            value &&
                            updateElement(selected.id, {
                              alignment:
                                value as CertificateLayoutElement["alignment"],
                            })
                          }
                        >
                          <SelectTrigger className="w-full">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="left">Left</SelectItem>
                            <SelectItem value="center">Center</SelectItem>
                            <SelectItem value="right">Right</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                    </div>
                  </>
                ) : null}
                <div className="flex gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      updateElement(selected.id, {
                        z_index:
                          Math.max(
                            0,
                            ...layout.elements.map((element) => element.z_index)
                          ) + 1,
                      })
                    }
                  >
                    Bring forward
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      updateElement(selected.id, {
                        z_index: Math.max(
                          0,
                          Math.min(
                            ...layout.elements.map((element) => element.z_index)
                          ) - 1
                        ),
                      })
                    }
                  >
                    Send backward
                  </Button>
                </div>
              </>
            ) : (
              <p className="rounded-md border p-3 text-sm text-muted-foreground">
                Select an element on the page to edit it. Data fields are
                populated from the verified certificate record when issued.
              </p>
            )}
          </div>
        ) : null}
      </div>
    </section>
  )
}
