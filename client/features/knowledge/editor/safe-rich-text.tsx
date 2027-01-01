"use client"

import { useState, type ComponentProps } from "react"
import { Info } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { isFaithful } from "./markdown"
import { MarkdownField } from "./markdown-field"
import { RichText } from "./rich-text"

/** The editor, or plain Markdown for text the editor would change by itself. */
export function SafeRichText({
  heading,
  ...props
}: ComponentProps<typeof RichText>) {
  const [safe] = useState(() => {
    try {
      return isFaithful(props.text)
    } catch {
      return false
    }
  })
  if (safe) return <RichText heading={heading} {...props} />
  return (
    <div className="grid gap-2">
      <Alert role="status">
        <Info aria-hidden="true" />
        <AlertDescription>
          This text has parts that the formatted view cannot keep, such as
          hidden comments or a table row with too many cells. Edit it as
          Markdown here, so that nothing is lost.
        </AlertDescription>
      </Alert>
      <MarkdownField {...props} />
    </div>
  )
}
