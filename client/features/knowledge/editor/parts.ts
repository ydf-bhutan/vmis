/**
 * Long text is edited in parts, because a browser slows down with hundreds of
 * pages in one editor. Putting the parts together gives exactly the same text.
 */

export const MAX_PART = 30_000

export type TextPart = {
  text: string
  /** The empty lines after it. */
  gap: string
}

const FENCE = /^ {0,3}(`{3,}|~{3,})/
const HEADING = /^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$/
const PAGE = /^\s*<!-- pages? [\d-]+ -->\s*$/

type Line = { text: string; start: number; heading?: [number, string] }

function readLines(text: string) {
  const lines: Line[] = []
  let start = 0
  let fence = ""
  for (const line of text.split("\n")) {
    const mark = FENCE.exec(line)?.[1]
    const inside = Boolean(fence)
    if (!fence) fence = mark ?? ""
    else if (line.trimStart().startsWith(fence)) fence = ""
    const heading = inside || mark ? null : HEADING.exec(line)
    lines.push({
      text: line,
      start,
      heading: heading ? [heading[1]!.length, heading[2]!] : undefined,
    })
    start += line.length + 1
  }
  return lines
}

/** Places where the text can be cut: best before a heading, else a new page. */
function cuts(lines: Line[]) {
  const best: number[] = []
  const other: number[] = []
  let previous = ""
  let fence = false
  for (const line of lines) {
    if (FENCE.test(line.text)) fence = !fence
    if (PAGE.test(line.text)) best.push(line.start)
    else if (line.heading && !PAGE.test(previous)) best.push(line.start)
    else if (!fence && line.text.trim() && previous === "")
      other.push(line.start)
    if (line.text.trim()) previous = line.text
    else if (!PAGE.test(previous)) previous = ""
  }
  return { best, other }
}

function part(text: string): TextPart {
  const end = text.trimEnd().length
  return { text: text.slice(0, end), gap: text.slice(end) }
}

export function splitText(text: string, max = MAX_PART): TextPart[] {
  if (text.length <= max) return [part(text)]
  const { best, other } = cuts(readLines(text))
  const parts: TextPart[] = []
  let start = 0
  while (text.length - start > max) {
    const fits = (at: number) => at > start && at <= start + max
    const cut =
      best.findLast(fits) ??
      other.findLast(fits) ??
      // One enormous block: it stays whole.
      [...best, ...other].sort((a, b) => a - b).find((at) => at > start)
    if (cut === undefined) break
    parts.push(part(text.slice(start, cut)))
    start = cut
  }
  parts.push(part(text.slice(start)))
  return parts
}

export function joinText(parts: TextPart[]) {
  return parts
    .map(({ text, gap }, index) =>
      // Text that was empty before still needs a border to the next part.
      index < parts.length - 1 && !gap ? `${text}\n\n` : text + gap
    )
    .join("")
}

const words = (text: string) =>
  text
    .replace(/\\([!-/:-@[-`{-~])/g, "$1")
    .replace(/[*_`\s]/g, "")
    .toLowerCase()

/** The first heading of a part, to tell the parts apart. */
export function partTitle({ text }: TextPart) {
  const title = readLines(text).find((line) => line.heading)?.heading?.[1]
  return title?.replace(/\\([!-/:-@[-`{-~])/g, "$1").replace(/[*_`]/g, "")
}

export type Place = { part: number; heading: number }

/** Where the section below these headings starts: its part, and which heading. */
export function findSection(
  parts: TextPart[],
  headings: string[]
): Place | null {
  if (!headings.length) return { part: 0, heading: -1 }
  const wanted = headings.map(words).join("\n")
  let path: [number, string][] = []
  for (const [index, item] of parts.entries()) {
    let count = -1
    for (const { heading } of readLines(item.text)) {
      if (!heading) continue
      count += 1
      path = [
        ...path.filter(([level]) => level < heading[0]),
        [heading[0], words(heading[1])],
      ]
      if (path.map(([, text]) => text).join("\n") === wanted)
        return { part: index, heading: count }
    }
  }
  return null
}
