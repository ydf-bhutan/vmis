"use client"

import { useEffect, useRef, useState } from "react"
import { cn } from "cn"
import { Skeleton } from "@/components/ui/skeleton"

// Certificates are rendered by the API at A4 landscape, 1123 × 794 CSS pixels.
const PAGE_WIDTH = 1123
const PAGE_HEIGHT = 794

/**
 * Shows server-rendered certificate HTML scaled to the available width.
 * The frame is sandboxed with no permissions: no scripts, forms or navigation.
 */
export function CertificateFrame({
  html,
  loading = false,
  title = "Certificate preview",
  className,
}: {
  html: string | undefined
  loading?: boolean
  title?: string
  className?: string
}) {
  const box = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(0)

  useEffect(() => {
    const element = box.current
    if (!element) return
    const observer = new ResizeObserver(([entry]) =>
      setScale(entry.contentRect.width / PAGE_WIDTH)
    )
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  return (
    <div
      ref={box}
      className={cn(
        "light relative w-full overflow-hidden rounded-md border bg-white shadow-sm",
        className
      )}
      style={{ aspectRatio: `${PAGE_WIDTH} / ${PAGE_HEIGHT}` }}
    >
      {html && scale > 0 ? (
        <iframe
          title={title}
          srcDoc={html}
          sandbox=""
          tabIndex={-1}
          className="pointer-events-none absolute top-0 left-0 origin-top-left border-0"
          style={{
            width: PAGE_WIDTH,
            height: PAGE_HEIGHT,
            transform: `scale(${scale})`,
          }}
        />
      ) : (
        <Skeleton className="absolute inset-0 rounded-none" />
      )}
      {loading && html && (
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-white/40 motion-safe:animate-pulse"
        />
      )}
    </div>
  )
}
