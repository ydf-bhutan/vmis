function safeColor(value: string | null | undefined): string | null {
  const color = value?.trim().toLowerCase()
  if (!color) return null
  if (/^#[0-9a-f]{3}(?:[0-9a-f]{3})?$/.test(color)) return color
  const rgb = /^rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/.exec(
    color
  )
  if (!rgb) return null
  const channels = rgb.slice(1).map(Number)
  if (channels.some((channel) => channel > 255)) return null
  return `#${channels.map((channel) => channel.toString(16).padStart(2, "0")).join("")}`
}

// Keep basic editor formatting while dropping attributes and unsafe elements.
export function cleanDescription(html: string): { html: string; text: string } {
  const source = new DOMParser().parseFromString(html, "text/html")
  const output = document.createElement("div")
  const allowed = new Set([
    "P",
    "DIV",
    "BR",
    "B",
    "STRONG",
    "I",
    "EM",
    "U",
    "S",
    "STRIKE",
    "UL",
    "OL",
    "LI",
    "H2",
    "H3",
    "BLOCKQUOTE",
    "SPAN",
    "FONT",
    "A",
    "SUB",
    "SUP",
  ])
  function copy(node: Node, parent: HTMLElement) {
    if (node.nodeType === Node.TEXT_NODE) {
      parent.appendChild(document.createTextNode(node.textContent ?? ""))
      return
    }
    if (
      !(node instanceof Element) ||
      ["SCRIPT", "STYLE", "IFRAME", "OBJECT", "SVG", "MATH"].includes(
        node.tagName
      )
    )
      return
    const destination = allowed.has(node.tagName)
      ? document.createElement(node.tagName.toLowerCase())
      : parent
    if (destination !== parent && node.tagName === "A") {
      const href = node.getAttribute("href")?.trim()
      if (href && /^(https?:|mailto:)/i.test(href)) {
        destination.setAttribute("href", href)
        destination.setAttribute("target", "_blank")
        destination.setAttribute("rel", "noopener noreferrer")
      }
    }
    if (destination !== parent && node.tagName === "FONT") {
      const color = safeColor(node.getAttribute("color"))
      if (color) destination.setAttribute("color", color)
    }
    if (destination !== parent && node.tagName === "SPAN") {
      const color = safeColor((node as HTMLElement).style.color)
      const highlight = safeColor((node as HTMLElement).style.backgroundColor)
      if (color) destination.style.color = color
      if (highlight) destination.style.backgroundColor = highlight
    }
    if (
      destination !== parent &&
      ["P", "DIV", "H2", "H3"].includes(node.tagName) &&
      ["left", "center", "right", "justify"].includes(
        (node as HTMLElement).style.textAlign
      )
    )
      destination.style.textAlign = (node as HTMLElement).style.textAlign
    if (destination !== parent) parent.appendChild(destination)
    for (const child of node.childNodes) copy(child, destination)
  }
  for (const node of source.body.childNodes) copy(node, output)
  const plain = output.cloneNode(true) as HTMLElement
  for (const block of plain.querySelectorAll(
    "p, div, li, h2, h3, blockquote, br"
  ))
    block.appendChild(document.createTextNode(" "))
  return {
    html: output.innerHTML,
    text: (plain.textContent ?? "").replace(/\s+/g, " ").trim(),
  }
}

export function plainTextToDescriptionHtml(value: string): string {
  const paragraph = document.createElement("p")
  paragraph.textContent = value
  return paragraph.innerHTML
}

export function richTextToPlainText(value: string): string {
  return value
    .replace(
      /&(#x[0-9a-f]+|#\d+|amp|lt|gt|quot|apos|nbsp);/gi,
      (entity, code: string) => {
        const named: Record<string, string> = {
          amp: "&",
          lt: "<",
          gt: ">",
          quot: '"',
          apos: "'",
          nbsp: " ",
        }
        const lower = code.toLowerCase()
        if (lower in named) return named[lower]
        const numeric = lower.startsWith("#x")
          ? Number.parseInt(lower.slice(2), 16)
          : Number.parseInt(lower.slice(1), 10)
        return Number.isFinite(numeric) && numeric <= 0x10ffff
          ? String.fromCodePoint(numeric)
          : entity
      }
    )
    .replace(/<\/?(?:p|div|li|h[1-6]|ul|ol|blockquote|br)\b[^>]*>/gi, " ")
    .replace(/<[^>]*>/g, "")
    .replace(/\s+/g, " ")
    .trim()
}

export function countWords(value: string): number {
  const text = value.trim()
  return text ? text.split(/\s+/u).length : 0
}
