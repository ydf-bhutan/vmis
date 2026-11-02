import type {
  CertificateLayoutElement,
  CertificateVisualLayout,
} from "@/features/events/api/certificate-templates-api"

function textElement(
  id: string,
  text: string,
  x: number,
  y: number,
  width: number,
  height: number,
  fontSize: number,
  color = "#29231f",
  bold = false
): CertificateLayoutElement {
  return {
    id,
    type: "static_text",
    field: null,
    text,
    file_id: null,
    x,
    y,
    width,
    height,
    font_family: "SERIF",
    font_size: fontSize,
    font_weight: bold ? "bold" : "normal",
    color,
    alignment: "center",
    rotation: 0,
    z_index: 0,
  }
}

function fieldElement(
  id: string,
  field: string,
  x: number,
  y: number,
  width: number,
  height: number,
  fontSize: number,
  bold = false
): CertificateLayoutElement {
  return {
    ...textElement(id, "", x, y, width, height, fontSize, "#29231f", bold),
    type: "dynamic_text",
    field,
    text: null,
  }
}

export function createDefaultCertificateLayout(
  orientation: CertificateVisualLayout["orientation"],
  content?: {
    brandLabel?: string
    certificateTitle?: string
    introText?: string
    participationText?: string
    accentColor?: string
  }
): CertificateVisualLayout {
  const landscape = orientation === "LANDSCAPE"
  const elements = [
    textElement(
      "brand-line",
      content?.brandLabel ?? "VMIS · VOLUNTEER PARTICIPATION",
      0.12,
      0.04,
      0.76,
      0.05,
      14,
      content?.accentColor ?? "#c2410c",
      true
    ),
    textElement(
      "certificate-title",
      content?.certificateTitle ?? "Certificate of Participation",
      0.15,
      0.15,
      0.7,
      0.09,
      34,
      content?.accentColor ?? "#c2410c",
      true
    ),
    textElement(
      "certificate-intro",
      content?.introText ?? "This certifies that",
      0.2,
      0.29,
      0.6,
      0.06,
      20,
      content?.accentColor ?? "#c2410c"
    ),
    fieldElement(
      "participant-name",
      "participant_name",
      0.15,
      0.37,
      0.7,
      0.1,
      36,
      true
    ),
    textElement(
      "participation-line",
      content?.participationText ?? "participated in",
      0.12,
      0.49,
      0.76,
      0.07,
      20,
      content?.accentColor ?? "#c2410c"
    ),
    fieldElement("event-name", "event_name", 0.12, 0.58, 0.76, 0.08, 28, true),
    fieldElement("event-type", "event_type", 0.2, 0.68, 0.6, 0.04, 14),
    fieldElement("event-date", "event_date", 0.15, 0.72, 0.7, 0.05, 18),
    fieldElement(
      "certificate-number",
      "certificate_number",
      0.2,
      0.79,
      0.6,
      0.05,
      15
    ),
  ]
  return {
    orientation,
    canvas_width: 842,
    canvas_height: landscape ? 595 : 1191,
    elements,
  }
}

export function syncCertificateLayout(
  layout: CertificateVisualLayout,
  content: {
    brandLabel: string
    certificateTitle: string
    introText: string
    participationText: string
    accentColor: string
    orientation: CertificateVisualLayout["orientation"]
    showEventType: boolean
    showEventDate: boolean
    showCertificateNumber: boolean
  }
): CertificateVisualLayout {
  const next = createDefaultCertificateLayout(content.orientation, content)
  const fixedFields = new Set([
    "brand-line",
    "certificate-title",
    "certificate-intro",
    "participation-line",
  ])
  const elements = layout.elements.map((element) => {
    const replacement = next.elements.find((item) => item.id === element.id)
    return replacement && fixedFields.has(element.id)
      ? { ...element, text: replacement.text, color: replacement.color }
      : element
  })
  for (const item of next.elements) {
    if (
      fixedFields.has(item.id) &&
      !elements.some((element) => element.id === item.id)
    )
      elements.push(item)
  }
  const optional = new Set([
    ...(content.showEventType ? [] : ["event-type"]),
    ...(content.showEventDate ? [] : ["event-date"]),
    ...(content.showCertificateNumber ? [] : ["certificate-number"]),
  ])
  for (const item of next.elements) {
    if (
      !optional.has(item.id) &&
      !elements.some((element) => element.id === item.id)
    )
      elements.push(item)
  }
  return {
    ...layout,
    orientation: content.orientation,
    canvas_height: content.orientation === "LANDSCAPE" ? 595 : 1191,
    elements: elements.filter((element) => !optional.has(element.id)),
  }
}
