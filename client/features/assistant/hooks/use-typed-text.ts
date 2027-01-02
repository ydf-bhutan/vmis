"use client"

import { useEffect, useState } from "react"
import { useReducedMotionPreference } from "@/hooks/use-reduced-motion-preference"

// Waiting text appears within about this time, however much of it arrived at once.
const CATCH_UP_MS = 350
const SLOWEST_PER_MS = 0.08
// Redrawing more often than this costs work without looking smoother.
const REDRAW_MS = 30

/** Move a cut so that it does not split a link, bold text, a table row or an emoji. */
export function typedEnd(text: string, end: number) {
  if (end >= text.length) return text.length
  const lineStart = text.lastIndexOf("\n", end - 1) + 1
  const nextLine = text.indexOf("\n", end)
  const lineEnd = nextLine < 0 ? text.length : nextLine
  const line = text.slice(lineStart, lineEnd)
  if (line.trimStart().startsWith("|")) return lineEnd
  for (const whole of line.matchAll(/\[[^\]]*\]\([^)]*\)|\*\*[^*]+\*\*/g)) {
    const from = lineStart + whole.index
    if (from < end && end < from + whole[0].length)
      return from + whole[0].length
  }
  const code = text.charCodeAt(end - 1)
  return code >= 0xd800 && code <= 0xdbff ? end + 1 : end
}

/**
 * Reveal a reply at a steady pace while it arrives in sentence-sized pieces.
 *
 * Text that was there before the reply went live appears at once, as does all text when
 * the user prefers reduced motion.
 */
export function useTypedText(text: string, live: boolean) {
  const reducedMotion = useReducedMotionPreference()
  const [length, setLength] = useState(live ? text.length : Infinity)
  // A retry starts the same reply again.
  if (live && length > text.length) setLength(text.length)
  const typing = !reducedMotion && length < text.length

  useEffect(() => {
    if (!typing) return
    let last = performance.now()
    let frame = requestAnimationFrame(function draw(now) {
      const elapsed = now - last
      if (elapsed >= REDRAW_MS) {
        last = now
        setLength((current) => {
          const pace = Math.max(
            SLOWEST_PER_MS,
            (text.length - current) / CATCH_UP_MS
          )
          return typedEnd(text, current + Math.ceil(elapsed * pace))
        })
      }
      frame = requestAnimationFrame(draw)
    })
    return () => cancelAnimationFrame(frame)
  }, [text, typing])

  return { text: typing ? text.slice(0, length) : text, typing }
}
