import { getSchema } from "@tiptap/core"
import type { Node as EditorNode } from "@tiptap/pm/model"
import MarkdownIt from "markdown-it"
import { MarkdownParser, MarkdownSerializer } from "prosemirror-markdown"
import { extensions } from "./extensions"

/**
 * Markdown to the editor and back, in the form the Knowledge Base reader
 * expects (server/app/modules/knowledge/readers/markdown.py).
 *
 * The text belongs to real documents, so nothing may be lost or reworded.
 * `isFaithful` checks that; text that fails it is edited as Markdown instead.
 */

const schema = getSchema(extensions)
type Tokenizer = InstanceType<typeof MarkdownIt>
type Tokens = ReturnType<Tokenizer["parse"]>

const PAGE = /^<!-- pages? (\d{1,4})(?:-(\d{1,4}))? -->$/
const SEPARATOR = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/

const tokenizer = new MarkdownIt({ html: false, linkify: false })
  // These drop, decode or reword text that the reader keeps as it is.
  .disable([
    "code",
    "reference",
    "entity",
    "autolink",
    "image",
    "strikethrough",
    "html_block",
    "html_inline",
  ])

tokenizer.block.ruler.before(
  "paragraph",
  "page_marker",
  (state, line, _end, silent) => {
    const match = PAGE.exec(
      state.src.slice(state.bMarks[line]!, state.eMarks[line]).trim()
    )
    if (!match) return false
    if (!silent) {
      const token = state.push("page_marker", "", 0)
      const first = Number(match[1])
      token.meta = { first, last: Number(match[2] ?? first) }
      state.line = line + 1
    }
    return true
  },
  { alt: ["paragraph", "blockquote", "list", "table"] }
)

// A cell holds text directly in Markdown, and a paragraph in the editor.
tokenizer.core.ruler.push("cell_paragraphs", (state) => {
  state.tokens = state.tokens.flatMap((token, index) => {
    const before = state.tokens[index - 1]?.type
    if (
      token.type !== "inline" ||
      (before !== "th_open" && before !== "td_open")
    )
      return [token]
    return [
      new state.Token("paragraph_open", "p", 1),
      token,
      new state.Token("paragraph_close", "p", -1),
    ]
  })
})

/**
 * Lines of numbers that the editor would count again, such as "2." followed by
 * "4.", or that are written as "1)". They stay ordinary text.
 */
function literalNumbers(tokens: Tokens) {
  const lines = new Map<number, string>()
  const lists: { expected: number; items: [number, string][]; odd: boolean }[] =
    []
  for (const token of tokens) {
    if (token.type === "ordered_list_open")
      lists.push({
        expected: Number(token.attrGet("start") ?? 1),
        items: [],
        odd: token.markup !== ".",
      })
    else if (token.type === "bullet_list_open")
      lists.push({ expected: NaN, items: [], odd: false })
    else if (token.type === "list_item_open" && token.info) {
      const list = lists.at(-1)!
      // The written number, because "01." would lose its zero.
      if (token.info !== String(list.expected)) list.odd = true
      list.expected += 1
      list.items.push([token.map![0], token.info])
    } else if (/^(ordered|bullet)_list_close$/.test(token.type)) {
      const list = lists.pop()!
      if (list.odd) for (const [line, info] of list.items) lines.set(line, info)
    }
  }
  return lines
}

function tokenize(text: string): Tokens {
  // Lines to write on, such as "Name ______", are not emphasis.
  let source = text
    .replace(/\\.|_{3,}/g, (part) =>
      part.startsWith("_") ? part.replaceAll("_", "\\_") : part
    )
    // A last backslash is part of the text, not a line break.
    .replace(/\\+(?=\n)/g, (run) => (run.length % 2 ? `${run}\\` : run))
  let tokens = tokenizer.parse(source, {})
  for (let round = 0; round < 10; round += 1) {
    const literal = literalNumbers(tokens)
    if (!literal.size) break
    const lines = source.split("\n")
    for (const [line, number] of literal)
      lines[line] = lines[line]!.replace(
        new RegExp(`(^|\\s)(${number})([.)])(?=\\s|$)`),
        "$1$2\\$3"
      )
    source = lines.join("\n")
    tokens = tokenizer.parse(source, {})
  }
  return tokens
}

const parser = new MarkdownParser(
  schema,
  { parse: tokenize } as unknown as ConstructorParameters<
    typeof MarkdownParser
  >[1],
  {
    paragraph: { block: "paragraph" },
    heading: {
      block: "heading",
      getAttrs: (token) => ({ level: Number(token.tag.slice(1)) }),
    },
    blockquote: { block: "blockquote" },
    bullet_list: { block: "bulletList" },
    ordered_list: {
      block: "orderedList",
      getAttrs: (token) => ({ start: Number(token.attrGet("start") ?? 1) }),
    },
    list_item: { block: "listItem" },
    fence: {
      block: "codeBlock",
      getAttrs: (token) => ({ language: token.info.trim() || null }),
    },
    hr: { node: "horizontalRule" },
    page_marker: { node: "pageMarker", getAttrs: (token) => token.meta },
    hardbreak: { node: "hardBreak" },
    // The reader keeps lines, so the editor shows them.
    softbreak: { node: "hardBreak" },
    table: { block: "table" },
    thead: { ignore: true },
    tbody: { ignore: true },
    tr: { block: "tableRow" },
    th: { block: "tableHeader" },
    td: { block: "tableCell" },
    em: { mark: "italic" },
    strong: { mark: "bold" },
    code_inline: { mark: "code" },
    link: {
      mark: "link",
      getAttrs: (token) => ({
        href: token.attrGet("href"),
        title: token.attrGet("title"),
      }),
    },
  }
)

function isPlainLink(mark: EditorNode["marks"][number], parent: EditorNode) {
  const href = mark.attrs.href as string
  let text = ""
  parent.forEach((node) => {
    if (mark.isInSet(node.marks)) text += node.text ?? ""
  })
  return (
    !mark.attrs.title &&
    /^(https?|mailto|tel):/.test(href) &&
    [text, `mailto:${text}`].includes(href)
  )
}

const inline = new MarkdownSerializer(
  {
    paragraph: (state, node) => state.renderInline(node),
    text: (state, node) => state.text(node.text ?? ""),
    hardBreak: (state) => state.write("\n"),
  },
  {
    bold: {
      open: "**",
      close: "**",
      mixable: true,
      expelEnclosingWhitespace: true,
    },
    italic: {
      open: "*",
      close: "*",
      mixable: true,
      expelEnclosingWhitespace: true,
    },
    code: {
      open: (_state, _mark, parent, index) => ticks(parent, index, "before"),
      close: (_state, _mark, parent, index) =>
        ticks(parent, index - 1, "after"),
      escape: false,
    },
    link: {
      open: (_state, mark, parent) => (isPlainLink(mark, parent) ? "" : "["),
      close: (_state, mark, parent) => {
        if (isPlainLink(mark, parent)) return ""
        const title = mark.attrs.title as string | null
        return `](${(mark.attrs.href as string).replace(
          /[()"\s]/g,
          (character) => (/\s/.test(character) ? "%20" : `\\${character}`)
        )}${title ? ` "${title.replace(/["\\]/g, "\\$&")}"` : ""})`
      },
      mixable: true,
    },
  },
  { hardBreakNodeName: "hardBreak" }
)

/** Enough backticks for code that holds some itself. */
function ticks(parent: EditorNode, index: number, side: "before" | "after") {
  const text = parent.child(index).text ?? ""
  const longest = Math.max(
    0,
    ...(text.match(/`+/g) ?? []).map((run) => run.length)
  )
  const marks = "`".repeat(longest + 1)
  if (!longest) return marks
  return side === "before" ? `${marks} ` : ` ${marks}`
}

/** The lines of a paragraph, heading or cell, with their marks. */
function lines(node: EditorNode): string[] {
  const { doc, paragraph } = node.type.schema.nodes
  return inline
    .serialize(doc!.create(null, paragraph!.create(null, node.content)))
    .replaceAll("<!--", "\\<!--")
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
}

/** Keeps an ordinary line from being read as a heading, list or border. */
function plainLine(line: string) {
  if (
    /^([-+>]|#{1,6})(\s|$)/.test(line) ||
    /^(>|=+$|-+$)/.test(line) ||
    (line.includes("|") && SEPARATOR.test(line))
  )
    return `\\${line}`
  return line.replace(/^(\d+)([.)])(?=\s|$)/, "$1\\$2")
}

/** "1. Travel" starts no list inside a heading or a cell. */
function plainNumber(line: string) {
  return line.replace(/^(\d+)\\([.)])(?=\s|$)/, "$1$2")
}

function row(node: EditorNode, width: number) {
  const cells: string[] = []
  node.forEach((cell) => {
    const parts: string[] = []
    cell.forEach((paragraph) =>
      parts.push(...lines(paragraph).map(plainNumber))
    )
    cells.push(
      parts
        .join(" ")
        .replace(/\\.|\|/g, (part) => (part === "|" ? "\\|" : part))
    )
    for (let extra = 1; extra < (cell.attrs.colspan as number); extra += 1)
      cells.push("")
  })
  while (cells.length < width) cells.push("")
  return `| ${cells.join(" | ")} |`
}

const serializer = new MarkdownSerializer(
  {
    paragraph(state, node, parent) {
      const content = lines(node).map(plainLine).join("\n")
      // Empty lines between paragraphs say nothing, but an empty item is one.
      if (!content && parent.type.name !== "listItem") return
      state.text(content, false)
      state.closeBlock(node)
    },
    heading(state, node) {
      const content = plainNumber(lines(node).join(" "))
      if (!content) return
      const level = "#".repeat(node.attrs.level as number)
      state.write(`${level} ${content.replace(/(\s)(#+)$/, "$1\\$2")}`)
      state.closeBlock(node)
    },
    blockquote: (state, node) =>
      state.wrapBlock("> ", null, node, () => state.renderContent(node)),
    bulletList: (state, node) => state.renderList(node, "  ", () => "- "),
    orderedList(state, node) {
      const start = node.attrs.start as number
      const width = String(start + node.childCount - 1).length + 2
      state.renderList(node, " ".repeat(width), (index) => `${start + index}. `)
    },
    listItem: (state, node) => state.renderContent(node),
    codeBlock(state, node) {
      const fences = node.textContent.match(/`{3,}/g) ?? []
      const fence = "`".repeat(
        Math.max(3, ...fences.map((run) => run.length + 1))
      )
      state.write(`${fence}${node.attrs.language ?? ""}\n`)
      state.text(node.textContent, false)
      state.write("\n")
      state.write(fence)
      state.closeBlock(node)
    },
    horizontalRule(state, node) {
      state.write("---")
      state.closeBlock(node)
    },
    pageMarker(state, node) {
      const { first, last } = node.attrs as { first: number; last: number }
      state.write(
        `<!-- ${first === last ? `page ${first}` : `pages ${first}-${last}`} -->`
      )
      state.closeBlock(node)
    },
    table(state, node) {
      let width = 1
      node.forEach((item) => {
        let cells = 0
        item.forEach((cell) => (cells += cell.attrs.colspan as number))
        width = Math.max(width, cells)
      })
      const rows: string[] = []
      node.forEach((item) => rows.push(row(item, width)))
      rows.splice(1, 0, `|${" --- |".repeat(width)}`)
      state.text(rows.join("\n"), false)
      state.closeBlock(node)
    },
  },
  {},
  { hardBreakNodeName: "hardBreak" }
)

export function fromMarkdown(text: string): EditorNode {
  return parser.parse(text)
}

export function toMarkdown(doc: EditorNode): string {
  return serializer.serialize(doc, { tightLists: true }).trim()
}

/** The words, numbers and signs of a text, without what only arranges them. */
function essence(text: string) {
  return text
    .replace(
      /\[((?:https?:|tel:|[^\]\n]*@)[^\]\n]*)\]\((?:mailto:)?\1\)/g,
      "$1"
    )
    .replace(/\\([!-/:-@[-`{-~])/g, "$1")
    .replace(/[\s*_`#>|=~-]/g, "")
}

export function isFaithful(text: string) {
  // The reader leaves these out. Showing them as text would bring them back.
  if (/^---[ \t]*\n/.test(text)) return false
  if (
    text
      .split("\n")
      .some(
        (line) =>
          line.replaceAll("\\<!--", "").includes("<!--") &&
          !PAGE.test(line.trim())
      )
  )
    return false
  const written = toMarkdown(fromMarkdown(text))
  return (
    essence(written) === essence(text) &&
    // Saving again and again changes nothing more.
    toMarkdown(fromMarkdown(written)) === written
  )
}
