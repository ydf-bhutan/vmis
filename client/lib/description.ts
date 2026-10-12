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
  for (const block of plain.querySelectorAll("p, div, li, h2, h3, br"))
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
