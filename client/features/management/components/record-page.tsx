"use client"

import { useEffect, useRef, type ReactNode } from "react"
import { ArrowLeft } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"

// Page composition uses the installed shadcn primitives. There is no overlay.
export function RecordPage({
  title,
  description,
  onClose,
  children,
  pending = false,
}: {
  title: string
  description: string
  onClose: () => void
  children: ReactNode
  pending?: boolean
}) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    heading.current?.focus({ preventScroll: true })
  }, [])
  return (
    <section className="min-w-0 space-y-6" aria-label={title}>
      <div className="space-y-4">
        <Button variant="ghost" onClick={onClose} disabled={pending}>
          <ArrowLeft /> Back
        </Button>
        <div>
          <h1
            ref={heading}
            tabIndex={-1}
            className="text-xl font-semibold tracking-tight [overflow-wrap:anywhere] outline-none sm:text-2xl"
          >
            {title}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        </div>
      </div>
      <Card>
        <CardContent className="min-w-0">{children}</CardContent>
      </Card>
    </section>
  )
}
