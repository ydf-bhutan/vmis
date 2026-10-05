"use client"

import { useEffect, useRef, useState } from "react"
import {
  Bold,
  Italic,
  Underline,
  Strikethrough,
  List,
  ListOrdered,
  Subscript,
  Superscript,
  Undo2,
  Redo2,
} from "lucide-react"
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui/select"
import { Button } from "@/components/ui/button"
import { cleanDescription } from "@/features/organization-types/lib/description"

const tools = [
  { label: "Bold", command: "bold", icon: Bold },
  { label: "Italic", command: "italic", icon: Italic },
  { label: "Underline", command: "underline", icon: Underline },
  { label: "Strikethrough", command: "strikeThrough", icon: Strikethrough },
  { label: "Bullet list", command: "insertUnorderedList", icon: List },
  { label: "Numbered list", command: "insertOrderedList", icon: ListOrdered },
  { label: "Subscript", command: "subscript", icon: Subscript },
  { label: "Superscript", command: "superscript", icon: Superscript },
  { label: "Undo", command: "undo", icon: Undo2 },
  { label: "Redo", command: "redo", icon: Redo2 },
]

export function DescriptionEditor({
  initialHtml,
  onChange,
  invalid,
}: {
  initialHtml: string
  onChange: (html: string) => void
  invalid: boolean
}) {
  const editor = useRef<HTMLDivElement>(null)
  const selection = useRef<Range | null>(null)
  const [empty, setEmpty] = useState(true)
  useEffect(() => {
    if (!editor.current) return
    const clean = cleanDescription(initialHtml)
    editor.current.innerHTML = clean.html
    setEmpty(!clean.text)
  }, [initialHtml])

  function publish() {
    if (!editor.current) return
    onChange(editor.current.innerHTML)
    setEmpty(!editor.current.textContent?.trim())
  }
  function rememberSelection() {
    const current = window.getSelection()
    if (current?.rangeCount && editor.current?.contains(current.anchorNode))
      selection.current = current.getRangeAt(0).cloneRange()
  }
  function format(command: string, value?: string) {
    editor.current?.focus()
    const current = window.getSelection()
    if (selection.current && current) {
      current.removeAllRanges()
      current.addRange(selection.current)
    }
    // Native commands preserve browser selection and undo history without a new dependency.
    document.execCommand(command, false, value)
    rememberSelection()
    publish()
  }

  return (
    <div
      className={`overflow-hidden rounded-lg border bg-card ${invalid ? "border-destructive" : "border-border"}`}
    >
      <div
        role="toolbar"
        aria-label="Description formatting"
        className="flex flex-wrap items-center gap-0.5 border-b border-border bg-muted px-2 py-1.5"
      >
        <Select
          defaultValue="p"
          items={{ p: "Normal", h2: "Heading", h3: "Subheading" }}
          onValueChange={(value) => {
            if (value) format("formatBlock", value)
          }}
        >
          <SelectTrigger
            aria-label="Paragraph style"
            className="mr-2 h-7 w-28 border-0 bg-transparent text-xs"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent searchable className="">
            <SelectItem value="p">Normal</SelectItem>
            <SelectItem value="h2">Heading</SelectItem>
            <SelectItem value="h3">Subheading</SelectItem>
          </SelectContent>
        </Select>
        {tools.map((tool) => (
          <Button
            key={tool.command}
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={tool.label}
            title={tool.label}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => format(tool.command)}
            className="size-7"
          >
            <tool.icon className="size-3.5" />
          </Button>
        ))}
      </div>
      <div className="relative">
        {empty ? (
          <p
            aria-hidden
            className="pointer-events-none absolute top-3 right-3 left-3 text-sm text-muted-foreground"
          >
            Describe the organization type and its contribution to Gross
            National Happiness.
          </p>
        ) : null}
        <div
          ref={editor}
          id="organization-type-description"
          role="textbox"
          aria-labelledby="organization-type-description-label"
          aria-multiline="true"
          aria-required="true"
          aria-invalid={invalid}
          aria-describedby={
            invalid ? "organization-type-form-error" : undefined
          }
          contentEditable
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
          className="min-h-28 p-3 text-sm leading-relaxed outline-none focus:ring-2 focus:ring-ring/50 focus:ring-inset [&_h2]:text-lg [&_h2]:font-semibold [&_h3]:font-semibold [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
        />
      </div>
    </div>
  )
}
