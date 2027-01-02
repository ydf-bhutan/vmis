import { mergeAttributes, Node } from "@tiptap/core"
import { Code } from "@tiptap/extension-code"
import {
  Table,
  TableCell,
  TableHeader,
  TableRow,
} from "@tiptap/extension-table"
import StarterKit from "@tiptap/starter-kit"

export function pageLabel(first: number, last: number) {
  return first === last ? `Page ${first}` : `Pages ${first} to ${last}`
}

/** Shows where the text below it is in the original file. */
const PageMarker = Node.create({
  name: "pageMarker",
  group: "block",
  atom: true,
  selectable: true,
  addAttributes: () => ({
    first: {
      default: 1,
      parseHTML: (element) => Number(element.dataset.pageFirst) || 1,
      renderHTML: ({ first }) => ({ "data-page-first": first }),
    },
    last: {
      default: 1,
      parseHTML: (element) => Number(element.dataset.pageLast) || 1,
      renderHTML: ({ last }) => ({ "data-page-last": last }),
    },
  }),
  parseHTML: () => [{ tag: "div[data-page-first]" }],
  renderHTML: ({ node, HTMLAttributes }) => [
    "div",
    mergeAttributes(HTMLAttributes, { "data-page-marker": "" }),
    pageLabel(node.attrs.first as number, node.attrs.last as number),
  ],
})

/**
 * Only what Vimo's reader understands. Links are never made from plain
 * addresses, because that would change the text.
 */
export const extensions = [
  StarterKit.configure({
    code: false,
    strike: false,
    underline: false,
    link: {
      autolink: false,
      linkOnPaste: true,
      openOnClick: false,
      protocols: ["mailto", "tel"],
      HTMLAttributes: { rel: "noopener noreferrer", target: null },
    },
  }),
  // Bold text and links may hold code, as in Markdown. Code stays innermost.
  Code.extend({ excludes: "", priority: 1 }),
  Table.configure({ resizable: false, allowTableNodeSelection: false }),
  TableRow,
  // Markdown has one line per cell, so lists and headings do not fit in it.
  TableHeader.extend({ content: "paragraph+" }),
  TableCell.extend({ content: "paragraph+" }),
  PageMarker,
]
