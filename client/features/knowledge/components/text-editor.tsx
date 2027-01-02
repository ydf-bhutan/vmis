"use client"

import { useId, useState } from "react"
import dynamic from "next/dynamic"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { Button } from "@/components/ui/button"
import { FieldError } from "@/components/ui/field"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Choice } from "@/features/locations/components/management-controls"
import {
  findSection,
  joinText,
  partTitle,
  splitText,
  type Place,
  type TextPart,
} from "../editor/parts"
import { MarkdownField } from "../editor/markdown-field"

const RichText = dynamic(
  () =>
    import("../editor/safe-rich-text").then((module) => module.SafeRichText),
  {
    ssr: false,
    loading: () => (
      <div role="status" aria-label="Loading editor">
        <Skeleton className="h-80 w-full" />
      </div>
    ),
  }
)

type View = "formatted" | "markdown"

function open(value: string, headings?: string[]) {
  const parts = splitText(value)
  const place: Place = (headings && findSection(parts, headings)) || {
    part: 0,
    heading: -1,
  }
  return { value, parts, place }
}

/**
 * Edits headings, lists, links and tables as they look, or as Markdown. Vimo
 * finds answers by heading and reads tables by their column names.
 */
export function TextEditor({
  label,
  value,
  onChange,
  section,
  help,
  error,
  disabled,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  /** Opens at the section below these headings. */
  section?: string[]
  help?: string
  error?: string
  disabled?: boolean
}) {
  const id = useId()
  const [view, setView] = useState<View>("formatted")
  const [session, setSession] = useState(() => ({
    ...open(value, section),
    number: 0,
  }))
  // A value from outside, such as discarded changes, starts again.
  if (value !== session.value)
    setSession({
      ...session,
      ...open(value),
      place: { ...session.place, heading: -1 },
      number: session.number + 1,
    })
  const { parts, number } = session
  const index = Math.min(session.place.part, parts.length - 1)
  const part = parts[index]!

  function change(text: string) {
    const next: TextPart[] = parts.with(index, { ...part, text })
    const joined = joinText(next)
    setSession({ ...session, parts: next, value: joined })
    onChange(joined)
  }

  function show(next: number) {
    setSession({ ...session, place: { part: next, heading: -1 } })
  }

  const describedBy = error ? `${id}-error` : help ? `${id}-help` : undefined
  const field = {
    id,
    label: `${label} *`,
    text: part.text,
    invalid: Boolean(error),
    disabled,
    describedBy,
    onChange: change,
  }
  return (
    <div className="grid min-w-0 grid-cols-1 gap-2">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <Label htmlFor={id}>{label} *</Label>
        <Tabs
          value={view}
          onValueChange={(next) => {
            setView(next as View)
            // The place asked for was shown already.
            show(index)
          }}
        >
          <TabsList aria-label="How to edit">
            <TabsTrigger value="formatted">Formatted</TabsTrigger>
            <TabsTrigger value="markdown">Markdown</TabsTrigger>
          </TabsList>
        </Tabs>
      </div>
      {parts.length > 1 && (
        <div className="flex items-center gap-2">
          <div className="min-w-0 flex-1 sm:max-w-sm">
            <Choice
              toolbar
              label="Part of the document"
              value={String(index)}
              onChange={(next) => next && show(Number(next))}
              options={parts.map((item, position) => ({
                value: String(position),
                label: [
                  `Part ${position + 1} of ${parts.length}`,
                  partTitle(item),
                ]
                  .filter(Boolean)
                  .join(": "),
              }))}
            />
          </div>
          <Button
            type="button"
            variant="outline"
            size="icon"
            aria-label="Previous part"
            disabled={index === 0}
            onClick={() => show(index - 1)}
          >
            <ChevronLeft aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="outline"
            size="icon"
            aria-label="Next part"
            disabled={index === parts.length - 1}
            onClick={() => show(index + 1)}
          >
            <ChevronRight aria-hidden="true" />
          </Button>
        </div>
      )}
      {view === "formatted" ? (
        <RichText
          key={`${number}-${index}`}
          {...field}
          heading={session.place.heading}
        />
      ) : (
        <MarkdownField {...field} />
      )}
      {error ? (
        <FieldError id={`${id}-error`}>{error}</FieldError>
      ) : (
        help && (
          <p id={`${id}-help`} className="text-xs text-muted-foreground">
            {help}
          </p>
        )
      )}
    </div>
  )
}
