// Preserve basic editor formatting while discarding attributes and unsafe tags.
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
    if (destination !== parent) parent.appendChild(destination)
    for (const child of node.childNodes) copy(child, destination)
  }
  for (const node of source.body.childNodes) copy(node, output)
  // Keep block boundaries readable in list rows and keyword searches.
  const plain = output.cloneNode(true) as HTMLElement
  for (const block of plain.querySelectorAll("p, div, li, h2, h3, br"))
    block.appendChild(document.createTextNode(" "))
  return {
    html: output.innerHTML,
    text: (plain.textContent ?? "").replace(/\s+/g, " ").trim(),
  }
}
