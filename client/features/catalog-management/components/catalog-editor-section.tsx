"use client"

import { useEffect, useRef, type ReactNode } from "react"
import { ArrowLeft, MapPinned, type LucideIcon } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { confirmLeave } from "@/lib/leave-guard"

// Flat editor composition matching the Skills / GNH catalog pages.
export function CatalogEditorSection({
  title,
  description,
  onClose,
  children,
  pending = false,
  icon: Icon = MapPinned,
  wide = false,
}: {
  title: string
  description: string
  onClose: () => void
  children: ReactNode
  pending?: boolean
  icon?: LucideIcon
  wide?: boolean
}) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    heading.current?.focus({ preventScroll: true })
  }, [])
  return (
    <section
      aria-label={title}
      className={`mx-auto w-full min-w-0 ${wide ? "max-w-[1500px]" : "max-w-[900px]"}`}
    >
      <Button
        variant="outline"
        onClick={() => confirmLeave(onClose)}
        disabled={pending}
      >
        <ArrowLeft className="size-4" />
        Back
      </Button>
      <PageTitle
        icon={Icon}
        ref={heading}
        tabIndex={-1}
        className="mt-6 outline-none"
      >
        {title}
      </PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">{description}</p>
      <div className="mt-8">{children}</div>
    </section>
  )
}
