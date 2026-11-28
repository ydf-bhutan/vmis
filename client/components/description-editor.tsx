"use client"

import { useEffect, useRef, useState } from "react"
import {
  Bold,
  Italic,
  Underline,
  List,
  ListOrdered,
  Undo2,
  Redo2,
  Link as LinkIcon,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { cleanDescription } from "@/lib/description"
import { cn } from "@/lib/utils"

function showsPlaceholder(element: HTMLDivElement) {
  // Empty lists/headings still have visible structure and their own caret position.
  return (
    !element.textContent?.trim() &&
    !element.querySelector("ul, ol, blockquote, h2, h3")
  )
}

const tools = [
  { label: "Bold", command: "bold", icon: Bold },
  { label: "Italic", command: "italic", icon: Italic },
  { label: "Underline", command: "underline", icon: Underline },
  { label: "Bullet list", command: "insertUnorderedList", icon: List },
  { label: "Numbered list", command: "insertOrderedList", icon: ListOrdered },
  { label: "Undo", command: "undo", icon: Undo2 },
  { label: "Redo", command: "redo", icon: Redo2 },
]

export function DescriptionEditor({
  initialHtml,
  onChange,
  invalid,
  id,
  labelId,
  errorId,
  placeholder,
  required = true,
  disabled = false,
  editorClassName,
}: {
  initialHtml: string
  onChange: (html: string) => void
  invalid: boolean
  id: string
  labelId: string
  errorId: string
  placeholder: string
  required?: boolean
  disabled?: boolean
  editorClassName?: string
}) {
  const editor = useRef<HTMLDivElement>(null)
  const selection = useRef<Range | null>(null)
  const lastLocalHtml = useRef<string | null>(null)
  const [empty, setEmpty] = useState(true)
  const [linkOpen, setLinkOpen] = useState(false)
  const [linkValue, setLinkValue] = useState("")
  useEffect(() => {
    if (!editor.current) return
    if (initialHtml === lastLocalHtml.current) return
    const clean = cleanDescription(initialHtml)
    // The parent echoes each edit back through `initialHtml`. Replacing the DOM
    // in that case moves the contentEditable caret to the start, which makes
    // ordinary typing appear in reverse order. Only write for a real external
    // change, such as loading a saved description into the editor.
    if (editor.current.innerHTML !== clean.html) {
      editor.current.innerHTML = clean.html
    }
    lastLocalHtml.current = clean.html
    setEmpty(showsPlaceholder(editor.current))
  }, [initialHtml])
  function publish() {
    if (!editor.current) return
    lastLocalHtml.current = editor.current.innerHTML
    onChange(lastLocalHtml.current)
    setEmpty(showsPlaceholder(editor.current))
  }
  function rememberSelection() {
    const current = window.getSelection()
    if (current?.rangeCount && editor.current?.contains(current.anchorNode))
      selection.current = current.getRangeAt(0).cloneRange()
  }
  function format(command: string) {
    if (disabled || !editor.current) return
    editor.current.focus()
    const current = window.getSelection()
    if (selection.current && current) {
      current.removeAllRanges()
      current.addRange(selection.current)
    }
    const separator = command.indexOf(":")
    const name = separator === -1 ? command : command.slice(0, separator)
    const argument = separator === -1 ? undefined : command.slice(separator + 1)
    document.execCommand(name, false, argument)
    rememberSelection()
    publish()
  }
  return (
    <div
      className={cn(
        "min-w-0 overflow-hidden rounded-lg border bg-card transition-[border-color,box-shadow] focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/50",
        invalid
          ? "border-destructive focus-within:border-destructive focus-within:ring-destructive/20"
          : "border-input",
        disabled && "opacity-60"
      )}
    >
      <div
        role="toolbar"
        aria-label="Rich text formatting"
        className="flex flex-wrap items-center gap-0.5 border-b border-border bg-muted px-2 py-1.5"
      >
        {tools.map((tool) => (
          <Button
            key={tool.command}
            type="button"
            variant="ghost"
            size="icon-sm"
            disabled={disabled}
            aria-label={tool.label}
            title={tool.label}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => format(tool.command)}
          >
            <tool.icon className="size-3.5" />
          </Button>
        ))}
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          disabled={disabled}
          aria-expanded={linkOpen}
          aria-label="Add link"
          title="Add link"
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => setLinkOpen((open) => !open)}
        >
          <LinkIcon className="size-3.5" />
        </Button>
        {linkOpen ? (
          <div className="flex min-w-0 basis-full items-center gap-1 pt-1">
            <Input
              disabled={disabled}
              value={linkValue}
              onChange={(event) => setLinkValue(event.target.value)}
              placeholder="https://example.org"
              aria-label="Link URL"
              className="min-w-0 flex-1 bg-background text-xs"
            />
            <Button
              type="button"
              size="sm"

              disabled={
                disabled || !/^(https?:|mailto:)/i.test(linkValue.trim())
              }
              onClick={() => {
                format(`createLink:${linkValue.trim()}`)
                setLinkValue("")
                setLinkOpen(false)
              }}
            >
              Apply
            </Button>
          </div>
        ) : null}
      </div>
      <div className="relative">
        {empty ? (
          <span
            aria-hidden="true"
            className="pointer-events-none absolute top-3 right-3 left-3 text-sm leading-relaxed [overflow-wrap:anywhere] whitespace-pre-wrap text-muted-foreground select-none"
          >
            {placeholder}
          </span>
        ) : null}
        <div
          ref={editor}
          id={id}
          role="textbox"
          aria-labelledby={labelId}
          aria-multiline="true"
          aria-required={required}
          aria-invalid={invalid}
          aria-describedby={invalid ? errorId : undefined}
          contentEditable={!disabled}
          suppressContentEditableWarning
          onInput={publish}
          onKeyUp={rememberSelection}
          onMouseUp={rememberSelection}
          onBlur={rememberSelection}
          onPaste={(event) => {
            event.preventDefault()
            document.execCommand(
              "insertText",
              false,
              event.clipboardData.getData("text/plain")
            )
            publish()
          }}
          className={cn(
            "min-h-28 min-w-0 p-3 text-sm leading-relaxed [overflow-wrap:anywhere] whitespace-pre-wrap outline-none [&_blockquote]:ml-6 [&_h2]:text-lg [&_h2]:font-semibold [&_h3]:font-semibold [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5",
            editorClassName
          )}
        />
      </div>
    </div>
  )
}
