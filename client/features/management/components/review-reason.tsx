"use client"

import { useMemo, useState, useSyncExternalStore } from "react"
import { DescriptionEditor } from "@/components/description-editor"
import { cleanDescription } from "@/lib/description"

export const REVIEW_TEXT_LIMIT = 2000
export const REVIEW_HTML_LIMIT = 12000
const subscribe = () => () => {}
const clientSnapshot = () => true
const serverSnapshot = () => false

export function validateReviewReason(value: string, required: boolean) {
  if (value.length > REVIEW_HTML_LIMIT)
    return {
      html: "",
      text: "",
      count: 0,
      error: "Use no more than 2,000 characters and 12,000 HTML characters.",
    }
  let depth = 0
  for (const [tag] of value.matchAll(/<\/?[a-z][^>]*>/gi)) {
    if (/^<\//.test(tag)) depth = Math.max(0, depth - 1)
    else if (!/^<(br|hr|img|input|meta|link)\b/i.test(tag) && !/\/>$/.test(tag))
      depth++
    if (depth > 32)
      return {
        html: "",
        text: "",
        count: 0,
        error: "Use simpler formatting; at most 32 nested levels are allowed.",
      }
  }
  const clean = cleanDescription(value)
  const visible = clean.text.replace(/\p{Cf}/gu, "").trim()
  const count = Array.from(clean.text).length
  return {
    ...clean,
    count,
    error:
      required && !visible
        ? "Enter a reason so the applicant knows what to do next."
        : count > REVIEW_TEXT_LIMIT ||
            value.length > REVIEW_HTML_LIMIT ||
            clean.html.length > REVIEW_HTML_LIMIT
          ? "Use no more than 2,000 characters and 12,000 HTML characters."
          : "",
  }
}

export function ReviewReasonEditor({
  value,
  onChange,
  id,
  errorId,
  invalid,
  required,
  disabled,
  placeholder = "Explain the decision and any next steps…",
}: {
  value: string
  onChange: (value: string) => void
  id: string
  errorId: string
  invalid: boolean
  required: boolean
  disabled: boolean
  placeholder?: string
}) {
  const [count, setCount] = useState(
    () => validateReviewReason(value, false).count
  )
  return (
    <fieldset
      disabled={disabled}
      className="min-w-0 space-y-2 disabled:opacity-60"
    >
      <DescriptionEditor
        initialHtml={value}
        onChange={(html) => {
          setCount(validateReviewReason(html, false).count)
          onChange(html)
        }}
        invalid={invalid}
        id={id}
        labelId={`${id}-label`}
        errorId={errorId}
        placeholder={placeholder}
        required={required}
        disabled={disabled}
        editorClassName="min-h-48 sm:min-h-56"
      />
      <p
        className={`text-right text-xs ${count > REVIEW_TEXT_LIMIT ? "text-destructive" : "text-muted-foreground"}`}
      >
        {count.toLocaleString()} / 2,000 characters
      </p>
    </fieldset>
  )
}

export function ReviewContent({
  html,
  text,
}: {
  html?: string | null
  text?: string | null
}) {
  const mounted = useSyncExternalStore(
    subscribe,
    clientSnapshot,
    serverSnapshot
  )
  const clean = useMemo(
    () => (mounted && html ? cleanDescription(html).html : null),
    [mounted, html]
  )
  return clean !== null ? (
    <div
      className="text-sm [overflow-wrap:anywhere] [&_a]:underline [&_li]:ml-5 [&_ol]:list-decimal [&_p]:mb-2 [&_ul]:list-disc"
      dangerouslySetInnerHTML={{ __html: clean }}
    />
  ) : (
    <p className="text-sm [overflow-wrap:anywhere] whitespace-pre-wrap">
      {text || "No review feedback recorded."}
    </p>
  )
}
