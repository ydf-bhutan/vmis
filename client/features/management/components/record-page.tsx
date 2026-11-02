"use client"

import { useEffect, useRef, type ReactNode } from "react"
import { ArrowLeft, ClipboardList, type LucideIcon } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"

// Page composition uses the installed shadcn primitives. There is no overlay.
export function RecordPage({
  title,
  description,
  onClose,
  children,
  pending = false,
  icon = ClipboardList,
}: {
  title: string
  description: string
  onClose: () => void
  children: ReactNode
  pending?: boolean
  icon?: LucideIcon
}) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    heading.current?.focus({ preventScroll: true })
  }, [])
  return (
    <section className="min-w-0 space-y-6" aria-label={title}>
      <div className="space-y-6">
        <Button
          type="button"
          variant="outline"
          onClick={onClose}
          disabled={pending}
        >
          <ArrowLeft className="size-4" /> Back
        </Button>
        <div>
          <PageTitle
            icon={icon}
            ref={heading}
            tabIndex={-1}
            className="[overflow-wrap:anywhere] outline-none"
          >
            {title}
          </PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        </div>
      </div>
      <Card>
        <CardContent className="min-w-0">{children}</CardContent>
      </Card>
    </section>
  )
}
