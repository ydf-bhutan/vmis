"use client"

import { useState, type ReactElement, type ReactNode } from "react"
import { Toolbar } from "@base-ui/react/toolbar"
import { useEditorState, type Editor } from "@tiptap/react"
import {
  Bold,
  ChevronDown,
  Italic,
  Link2,
  List,
  ListOrdered,
  Redo2,
  Table2,
  Undo2,
  type LucideIcon,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"

const levels = [1, 2, 3] as const

/** An address as it is saved, or nothing when it cannot be a link. */
export function linkAddress(value: string) {
  const text = value.trim()
  if (!text || /\s/.test(text)) return null
  if (/^(https?:\/\/|mailto:|tel:)./i.test(text)) return text
  if (/^[^@/]+@[^@/]+\.[^@/]+$/.test(text)) return `mailto:${text}`
  return /^[\w-]+(\.[\w-]+)+([/?#].*)?$/.test(text) ? `https://${text}` : null
}

export function EditorToolbar({
  editor,
  disabled = false,
}: {
  editor: Editor
  disabled?: boolean
}) {
  const state = useEditorState({
    editor,
    selector: ({ editor: now }) => ({
      bold: now.isActive("bold"),
      italic: now.isActive("italic"),
      bullets: now.isActive("bulletList"),
      numbers: now.isActive("orderedList"),
      link: now.isActive("link"),
      table: now.isActive("table"),
      level:
        ([1, 2, 3, 4, 5, 6] as const).find((level) =>
          now.isActive("heading", { level })
        ) ?? 0,
      undo: now.can().undo(),
      redo: now.can().redo(),
    }),
  })
  const run = () => editor.chain().focus()
  const back = () => editor.view.dom

  return (
    <Toolbar.Root
      aria-label="Formatting"
      disabled={disabled}
      className="flex flex-wrap items-center gap-0.5 border-b bg-muted/40 p-1"
    >
      <Tool
        label="Undo"
        icon={Undo2}
        disabled={!state.undo}
        onClick={() => run().undo().run()}
      />
      <Tool
        label="Redo"
        icon={Redo2}
        disabled={!state.redo}
        onClick={() => run().redo().run()}
      />
      <Divider />
      <Menu
        label="Text style"
        back={back}
        disabled={state.table}
        trigger={state.level ? `Heading ${state.level}` : "Normal text"}
      >
        <DropdownMenuItem onClick={() => run().setParagraph().run()}>
          Normal text
        </DropdownMenuItem>
        {levels.map((level) => (
          <DropdownMenuItem
            key={level}
            onClick={() => run().setHeading({ level }).run()}
            className={["text-lg", "text-base", "text-sm"][level - 1]}
          >
            <span className="font-semibold">Heading {level}</span>
          </DropdownMenuItem>
        ))}
      </Menu>
      <Divider />
      <Tool
        label="Bold"
        icon={Bold}
        pressed={state.bold}
        onClick={() => run().toggleBold().run()}
      />
      <Tool
        label="Italic"
        icon={Italic}
        pressed={state.italic}
        onClick={() => run().toggleItalic().run()}
      />
      <LinkTool editor={editor} active={state.link} disabled={disabled} />
      <Divider />
      <Tool
        label="Bulleted list"
        icon={List}
        pressed={state.bullets}
        disabled={state.table}
        onClick={() => run().toggleBulletList().run()}
      />
      <Tool
        label="Numbered list"
        icon={ListOrdered}
        pressed={state.numbers}
        disabled={state.table}
        onClick={() => run().toggleOrderedList().run()}
      />
      {state.table ? (
        <Menu
          label="Table"
          back={back}
          trigger={
            <>
              <Table2 aria-hidden="true" /> Table
            </>
          }
        >
          <DropdownMenuItem onClick={() => run().addRowBefore().run()}>
            Add row above
          </DropdownMenuItem>
          <DropdownMenuItem onClick={() => run().addRowAfter().run()}>
            Add row below
          </DropdownMenuItem>
          <DropdownMenuItem onClick={() => run().addColumnBefore().run()}>
            Add column left
          </DropdownMenuItem>
          <DropdownMenuItem onClick={() => run().addColumnAfter().run()}>
            Add column right
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem onClick={() => run().deleteRow().run()}>
            Delete row
          </DropdownMenuItem>
          <DropdownMenuItem onClick={() => run().deleteColumn().run()}>
            Delete column
          </DropdownMenuItem>
          <DropdownMenuItem
            variant="destructive"
            onClick={() => run().deleteTable().run()}
          >
            Delete table
          </DropdownMenuItem>
        </Menu>
      ) : (
        <Tool
          label="Insert table"
          icon={Table2}
          onClick={() =>
            run().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run()
          }
        />
      )}
    </Toolbar.Root>
  )
}

function Divider() {
  return <Toolbar.Separator className="mx-1 h-5 w-px bg-border" />
}

function WithTooltip({
  label,
  children,
}: {
  label: string
  children: ReactElement
}) {
  return (
    <Tooltip>
      <TooltipTrigger render={children} />
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  )
}

function Tool({
  label,
  icon: Icon,
  pressed,
  disabled,
  onClick,
}: {
  label: string
  icon: LucideIcon
  pressed?: boolean
  disabled?: boolean
  onClick: () => void
}) {
  return (
    <WithTooltip label={label}>
      <Toolbar.Button
        aria-label={label}
        aria-pressed={pressed}
        disabled={disabled}
        // The selection in the text stays while the button is pressed.
        onMouseDown={(event) => event.preventDefault()}
        onClick={onClick}
        render={
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            className="aria-pressed:bg-accent aria-pressed:text-accent-foreground data-disabled:opacity-50"
          />
        }
      >
        <Icon aria-hidden="true" />
      </Toolbar.Button>
    </WithTooltip>
  )
}

function Menu({
  label,
  trigger,
  disabled,
  back,
  children,
}: {
  label: string
  trigger: ReactNode
  disabled?: boolean
  back: () => HTMLElement
  children: ReactNode
}) {
  return (
    <DropdownMenu>
      <Toolbar.Button
        disabled={disabled}
        render={
          <DropdownMenuTrigger
            render={<Button type="button" variant="ghost" size="sm" />}
          />
        }
      >
        <span className="sr-only">{label}: </span>
        {trigger}
        <ChevronDown aria-hidden="true" />
      </Toolbar.Button>
      <DropdownMenuContent finalFocus={back}>{children}</DropdownMenuContent>
    </DropdownMenu>
  )
}

function LinkTool({
  editor,
  active,
  disabled,
}: {
  editor: Editor
  active: boolean
  disabled: boolean
}) {
  const [open, setOpen] = useState(false)
  const [address, setAddress] = useState("")
  const [error, setError] = useState("")

  function change(next: boolean) {
    if (next) {
      const href = editor.getAttributes("link").href as string | undefined
      setAddress((href ?? "").replace(/^mailto:/, ""))
      setError("")
    }
    setOpen(next)
  }

  function save() {
    const href = linkAddress(address)
    if (!href) {
      setError("Enter a web address or an email address.")
      return
    }
    const chain = editor.chain().focus().extendMarkRange("link")
    if (editor.state.selection.empty && !editor.isActive("link"))
      chain
        .insertContent({
          type: "text",
          text: address.trim(),
          marks: [{ type: "link", attrs: { href } }],
        })
        .run()
    else chain.setLink({ href }).run()
    setOpen(false)
  }

  return (
    <Popover open={open} onOpenChange={change}>
      <Toolbar.Button
        aria-label="Link"
        disabled={disabled}
        render={
          <PopoverTrigger
            render={
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                className={active ? "bg-accent text-accent-foreground" : ""}
              />
            }
          />
        }
      >
        <Link2 aria-hidden="true" />
      </Toolbar.Button>
      <PopoverContent align="start" finalFocus={() => editor.view.dom}>
        <div className="grid gap-2">
          <Label htmlFor="editor-link">Web or email address</Label>
          <Input
            id="editor-link"
            value={address}
            autoComplete="off"
            placeholder="https://"
            aria-invalid={Boolean(error)}
            aria-describedby={error ? "editor-link-error" : undefined}
            onChange={(event) => {
              setAddress(event.target.value)
              setError("")
            }}
            onKeyDown={(event) => {
              if (event.key !== "Enter" || event.nativeEvent.isComposing) return
              // The editor can be inside a form.
              event.preventDefault()
              save()
            }}
          />
          {error && <FieldError id="editor-link-error">{error}</FieldError>}
        </div>
        <div className="flex justify-end gap-2">
          {active && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                editor.chain().focus().extendMarkRange("link").unsetLink().run()
                setOpen(false)
              }}
            >
              Remove link
            </Button>
          )}
          <Button type="button" size="sm" onClick={save}>
            Save link
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  )
}
