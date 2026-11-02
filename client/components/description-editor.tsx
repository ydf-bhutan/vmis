"use client"

import { useEffect, useRef, useState } from "react"
import {
  Bold,
  Italic,
  Underline,
  Strikethrough,
  Baseline,
  Highlighter,
  List,
  ListOrdered,
  Subscript,
  Superscript,
  Undo2,
  Redo2,
  AlignLeft,
  AlignCenter,
  AlignRight,
  IndentDecrease,
  IndentIncrease,
  Link as LinkIcon,
} from "lucide-react"
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui/select"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { cleanDescription } from "@/lib/description"

const tools = [
  { label: "Bold", command: "bold", icon: Bold },
  { label: "Italic", command: "italic", icon: Italic },
  { label: "Underline", command: "underline", icon: Underline },
  { label: "Strikethrough", command: "strikeThrough", icon: Strikethrough },
  { label: "Bullet list", command: "insertUnorderedList", icon: List },
  { label: "Numbered list", command: "insertOrderedList", icon: ListOrdered },
  { label: "Decrease indent", command: "outdent", icon: IndentDecrease },
  { label: "Increase indent", command: "indent", icon: IndentIncrease },
  { label: "Subscript", command: "subscript", icon: Subscript },
  { label: "Superscript", command: "superscript", icon: Superscript },
  { label: "Undo", command: "undo", icon: Undo2 },
  { label: "Redo", command: "redo", icon: Redo2 },
  { label: "Align left", command: "justifyLeft", icon: AlignLeft },
  { label: "Align center", command: "justifyCenter", icon: AlignCenter },
  { label: "Align right", command: "justifyRight", icon: AlignRight },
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
}: {
  initialHtml: string
  onChange: (html: string) => void
  invalid: boolean
  id: string
  labelId: string
  errorId: string
  placeholder: string
  required?: boolean
}) {
  const editor = useRef<HTMLDivElement>(null)
  const textColorInput = useRef<HTMLInputElement>(null)
  const highlightInput = useRef<HTMLInputElement>(null)
  const selection = useRef<Range | null>(null)
  const lastLocalHtml = useRef<string | null>(null)
  const [empty, setEmpty] = useState(true)
  const [focused, setFocused] = useState(false)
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
    setEmpty(!clean.text)
  }, [initialHtml])
  function publish() {
    if (!editor.current) return
    lastLocalHtml.current = editor.current.innerHTML
    onChange(lastLocalHtml.current)
    setEmpty(!editor.current.textContent?.trim())
  }
  function rememberSelection() {
    const current = window.getSelection()
    if (current?.rangeCount && editor.current?.contains(current.anchorNode))
      selection.current = current.getRangeAt(0).cloneRange()
  }
  function format(command: string) {
    editor.current?.focus()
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
      className={`rounded-lg border bg-card transition-[border-color,box-shadow] focus-within:ring-3 ${invalid ? "border-destructive focus-within:border-destructive focus-within:ring-destructive/20" : "border-border focus-within:border-ring focus-within:ring-ring/50"}`}
    >
      <div
        role="toolbar"
        aria-label="Rich text formatting"
        className="flex flex-wrap items-center gap-0.5 rounded-t-lg border-b border-border bg-muted px-2 py-1.5"
      >
        <Select
          defaultValue="p"
          items={{ p: "Normal", h2: "Heading", h3: "Subheading" }}
          onValueChange={(value) => {
            if (value) format(`formatBlock:${value}`)
          }}
        >
          <SelectTrigger
            aria-label="Paragraph style"
            size="sm"
            className="mr-2 w-28 border-0 bg-transparent text-xs"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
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
          >
            <tool.icon className="size-3.5" />
          </Button>
        ))}
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label="Text color"
          title="Text color"
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => textColorInput.current?.click()}
        >
          <Baseline className="size-3.5" />
        </Button>
        <Input
          ref={textColorInput}
          type="color"
          defaultValue="#000000"
          aria-label="Choose text color"
          className="sr-only"
          onChange={(event) => format(`foreColor:${event.target.value}`)}
        />
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label="Highlight color"
          title="Highlight color"
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => highlightInput.current?.click()}
        >
          <Highlighter className="size-3.5" />
        </Button>
        <Input
          ref={highlightInput}
          type="color"
          defaultValue="#ffff00"
          aria-label="Choose highlight color"
          className="sr-only"
          onChange={(event) => format(`hiliteColor:${event.target.value}`)}
        />
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label="Add link"
          title="Add link"
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => setLinkOpen((open) => !open)}
        >
          <LinkIcon className="size-3.5" />
        </Button>
        {linkOpen ? (
          <div className="flex min-w-56 flex-1 items-center gap-1 pl-1">
            <Input
              value={linkValue}
              onChange={(event) => setLinkValue(event.target.value)}
              placeholder="https://example.org"
              aria-label="Link URL"
              className="min-w-36 bg-background text-xs"
            />
            <Button
              type="button"
              size="sm"

              disabled={!/^(https?:|mailto:)/i.test(linkValue.trim())}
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
        {empty && !focused ? (
          <p
            aria-hidden
            className="pointer-events-none absolute top-3 right-3 left-3 text-sm text-muted-foreground"
          >
            {placeholder}
          </p>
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
          contentEditable
          suppressContentEditableWarning
          onInput={publish}
          onFocus={() => setFocused(true)}
          onKeyUp={rememberSelection}
          onMouseUp={rememberSelection}
          onBlur={() => {
            setFocused(false)
            rememberSelection()
          }}
          onPaste={(event) => {
            event.preventDefault()
            document.execCommand(
              "insertText",
              false,
              event.clipboardData.getData("text/plain")
            )
            publish()
          }}
          className="min-h-28 rounded-b-lg p-3 text-sm leading-relaxed whitespace-pre-wrap outline-none [&_blockquote]:ml-6 [&_h2]:text-lg [&_h2]:font-semibold [&_h3]:font-semibold [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
        />
      </div>
    </div>
  )
}
