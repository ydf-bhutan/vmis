"use client"

import { useRef } from "react"
import { Heading, List, Table2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { FieldError } from "@/components/ui/field"
import { Label } from "@/components/ui/label"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { AssistantMarkdown } from "@/features/assistant/components/assistant-markdown"

const inserts = [
  { label: "Heading", icon: Heading, text: "## Heading" },
  { label: "List", icon: List, text: "- First item\n- Second item" },
  {
    label: "Table",
    icon: Table2,
    text: "| Item | Details |\n| --- | --- |\n| First | Details here |",
  },
]

/** Plain text with simple marks, because Vimo reads headings and table columns. */
export function ArticleEditor({
  value,
  onChange,
  error,
  disabled,
}: {
  value: string
  onChange: (value: string) => void
  error?: string
  disabled?: boolean
}) {
  const input = useRef<HTMLTextAreaElement>(null)

  function insert(text: string) {
    const at = input.current?.selectionEnd ?? value.length
    const before = value.slice(0, at).trimEnd()
    const start = before ? `${before}\n\n` : ""
    const after = value.slice(at).trimStart()
    onChange(`${start}${text}${after ? `\n\n${after}` : "\n"}`)
    window.requestAnimationFrame(() => {
      input.current?.focus()
      input.current?.setSelectionRange(start.length, start.length + text.length)
    })
  }

  return (
    <Tabs defaultValue="write" className="gap-2">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <Label htmlFor="knowledge-article">Text *</Label>
        <TabsList aria-label="Article view">
          <TabsTrigger value="write">Write</TabsTrigger>
          <TabsTrigger value="preview">Preview</TabsTrigger>
        </TabsList>
      </div>
      <TabsContent value="write" className="space-y-2">
        <div className="flex flex-wrap gap-2">
          {inserts.map(({ label, icon: Icon, text }) => (
            <Button
              key={label}
              type="button"
              variant="outline"
              size="sm"
              disabled={disabled}
              onClick={() => insert(text)}
            >
              <Icon aria-hidden="true" /> {label}
            </Button>
          ))}
        </div>
        <Textarea
          ref={input}
          id="knowledge-article"
          value={value}
          rows={16}
          maxLength={200000}
          disabled={disabled}
          aria-required="true"
          aria-invalid={Boolean(error)}
          aria-describedby={
            error ? "knowledge-article-error" : "knowledge-article-help"
          }
          placeholder={
            "## Borrowing equipment\n\nProjectors can be borrowed for two days."
          }
          onChange={(event) => onChange(event.target.value)}
          className="min-h-72 resize-y bg-card"
        />
        {error ? (
          <FieldError id="knowledge-article-error">{error}</FieldError>
        ) : (
          <p
            id="knowledge-article-help"
            className="text-xs text-muted-foreground"
          >
            Give each topic its own heading. Vimo finds answers by heading.
          </p>
        )}
      </TabsContent>
      <TabsContent
        value="preview"
        className="min-h-40 rounded-lg border bg-card p-4 sm:p-5"
      >
        {value.trim() ? (
          <AssistantMarkdown content={value} />
        ) : (
          <p className="text-muted-foreground">Nothing to preview yet.</p>
        )}
      </TabsContent>
    </Tabs>
  )
}
