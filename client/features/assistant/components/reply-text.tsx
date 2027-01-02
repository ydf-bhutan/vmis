"use client"

import { useLayoutEffect, type ReactNode } from "react"
import { useTypedText } from "../hooks/use-typed-text"
import { AssistantMarkdown } from "./assistant-markdown"

/** A reply that appears as if typed while it arrives. */
export function ReplyText({
  content,
  live,
  onGrow,
  children,
}: {
  content: string
  live: boolean
  // Called after each redraw, so that the chat can stay at the latest line.
  onGrow: () => void
  // Shown once the whole reply is visible.
  children?: ReactNode
}) {
  const { text, typing } = useTypedText(content, live)
  useLayoutEffect(() => {
    if (live || typing) onGrow()
  }, [live, onGrow, text, typing])
  return (
    <>
      {text.trim() ? (
        <AssistantMarkdown content={text} className="mt-2" />
      ) : null}
      {typing ? null : children}
    </>
  )
}
