"use client"

import { useEffect, useRef, useState } from "react"
import { Slice } from "@tiptap/pm/model"
import { Selection } from "@tiptap/pm/state"
import { EditorContent, useEditor, type Editor } from "@tiptap/react"
import { cn } from "cn"
import { EditorToolbar } from "./editor-toolbar"
import { extensions } from "./extensions"
import { fromMarkdown, toMarkdown } from "./markdown"
import { splitMergedCells } from "./paste"

/** Scrolls to a heading and puts the cursor behind it. */
function showHeading(editor: Editor, wanted: number) {
  let position = -1
  let count = -1
  editor.state.doc.descendants((node, at) => {
    if (node.type.name === "heading" && (count += 1) === wanted)
      position = at + node.nodeSize - 1
    return position < 0
  })
  if (position < 0) return
  editor.commands.focus(position, { scrollIntoView: false })
  const { node } = editor.view.domAtPos(position)
  const element = node instanceof Element ? node : node.parentElement
  element?.scrollIntoView?.({ block: "center" })
}

/**
 * Starts in the first text. The editor would select a page marker that comes
 * first, and typing would then replace it.
 */
function startInText({ state, view }: Editor) {
  const start = Selection.findFrom(state.doc.resolve(0), 1, true)
  if (start) view.dispatch(state.tr.setSelection(start))
}

/** One text in one editor. Mount it again to show another text. */
export function RichText({
  id,
  label,
  text,
  heading = -1,
  invalid = false,
  disabled = false,
  describedBy,
  onChange,
}: {
  id: string
  label: string
  text: string
  /** Opens at this heading, counted from 0. */
  heading?: number
  invalid?: boolean
  disabled?: boolean
  describedBy?: string
  onChange: (text: string) => void
}) {
  const [opened] = useState(() => {
    const doc = fromMarkdown(text)
    return { text, content: doc.toJSON(), written: toMarkdown(doc) }
  })
  const change = useRef(onChange)
  useEffect(() => {
    change.current = onChange
  })

  const editor = useEditor({
    extensions,
    content: opened.content,
    editable: !disabled,
    immediatelyRender: false,
    shouldRerenderOnTransaction: false,
    editorProps: {
      transformPastedHTML: splitMergedCells,
      // Pasted Markdown becomes headings and tables, as Vimo would read it.
      clipboardTextParser: (value, _context, plain, view) => {
        const doc = plain
          ? view.state.schema.node(
              "doc",
              null,
              value
                .split(/\n+/)
                .map((line) =>
                  view.state.schema.node(
                    "paragraph",
                    null,
                    line ? [view.state.schema.text(line)] : []
                  )
                )
            )
          : view.state.schema.nodeFromJSON(fromMarkdown(value).toJSON())
        return Slice.maxOpen(doc.content)
      },
    },
    onUpdate: ({ editor: now }) => {
      const written = toMarkdown(now.state.doc)
      // Without a real change the text stays exactly as it was.
      change.current(written === opened.written ? opened.text : written)
    },
  })

  useEffect(() => {
    if (!editor) return
    startInText(editor)
    if (heading >= 0) showHeading(editor, heading)
  }, [editor, heading])
  useEffect(() => {
    editor?.setEditable(!disabled, false)
  }, [editor, disabled])
  useEffect(() => {
    editor?.setOptions({
      editorProps: {
        ...editor.options.editorProps,
        attributes: {
          id,
          role: "textbox",
          "aria-multiline": "true",
          "aria-label": label,
          "aria-required": "true",
          "aria-invalid": String(invalid),
          ...(describedBy ? { "aria-describedby": describedBy } : {}),
        },
      },
    })
  }, [editor, id, label, invalid, describedBy])

  return (
    <div
      className={cn(
        "rounded-lg border border-input bg-card focus-within:border-ring",
        invalid && "border-destructive ring-3 ring-destructive/20",
        disabled && "opacity-60"
      )}
    >
      {editor && (
        <div className="sticky top-14 z-10 overflow-clip rounded-t-lg bg-card">
          <EditorToolbar editor={editor} disabled={disabled} />
        </div>
      )}
      <EditorContent
        editor={editor}
        className={cn(
          "min-h-72 min-w-0 text-sm leading-6 [overflow-wrap:anywhere]",
          "[&_.tiptap]:min-h-72 [&_.tiptap]:space-y-3 [&_.tiptap]:px-4 [&_.tiptap]:py-4 [&_.tiptap]:outline-none sm:[&_.tiptap]:px-6",
          "[&_h1]:pt-2 [&_h1]:text-lg [&_h1]:font-semibold [&_h2]:pt-1 [&_h2]:text-base [&_h2]:font-semibold [&_h3]:font-semibold [&_h4]:font-semibold [&_h5]:font-semibold [&_h6]:font-semibold",
          "[&_a]:text-primary-text [&_a]:underline [&_a]:underline-offset-2",
          "[&_li+li]:mt-1 [&_ol]:list-decimal [&_ol]:pl-6 [&_ul]:list-disc [&_ul]:pl-6",
          "[&_blockquote]:border-l-2 [&_blockquote]:pl-3 [&_blockquote]:text-muted-foreground",
          "[&_code]:font-mono [&_code]:text-[0.9em] [&_pre]:overflow-x-auto [&_pre]:rounded-md [&_pre]:bg-muted [&_pre]:p-3",
          "[&_.tableWrapper]:overflow-x-auto [&_table]:w-full [&_table]:min-w-max [&_table]:border-collapse",
          "[&_td]:max-w-96 [&_td]:min-w-20 [&_td]:border [&_td]:px-2.5 [&_td]:py-1.5 [&_td]:align-top [&_th]:max-w-96 [&_th]:min-w-20 [&_th]:border [&_th]:bg-muted/60 [&_th]:px-2.5 [&_th]:py-1.5 [&_th]:text-left [&_th]:align-top [&_th]:font-medium",
          "[&_.selectedCell]:bg-accent",
          "[&_[data-page-marker]]:flex [&_[data-page-marker]]:items-center [&_[data-page-marker]]:gap-3 [&_[data-page-marker]]:pt-2 [&_[data-page-marker]]:text-xs [&_[data-page-marker]]:text-muted-foreground [&_[data-page-marker]]:select-none",
          "[&_[data-page-marker]]:after:h-px [&_[data-page-marker]]:after:flex-1 [&_[data-page-marker]]:after:bg-border",
          "[&_[data-page-marker].ProseMirror-selectednode]:text-foreground [&_[data-page-marker].ProseMirror-selectednode]:after:bg-ring"
        )}
      />
    </div>
  )
}
