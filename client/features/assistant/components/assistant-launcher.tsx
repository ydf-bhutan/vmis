"use client"

import { useState } from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Maximize2, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Sheet,
  SheetClose,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet"
import { useIsMobile } from "@/hooks/use-mobile"
import { VimoAvatar } from "./vimo-companion"
import { AssistantWorkspace } from "./assistant-workspace"
import { useAssistantSession } from "./assistant-session"

export function AssistantLauncher() {
  const [open, setOpen] = useState(false)
  const pathname = usePathname()
  const mobile = useIsMobile()
  const {
    openAssistant,
    setOpenAssistant,
    setShortlistContext,
    setReportContext,
    pageReportContext,
  } = useAssistantSession()
  if (pathname.replace(/\/+$/, "") === "/dashboard/assistant") return null

  return (
    <Sheet
      open={open || openAssistant}
      onOpenChange={(next) => {
        setOpen(next)
        if (!next) {
          setOpenAssistant(false)
          setShortlistContext(null)
          setReportContext(null)
        } else if (!openAssistant) {
          setShortlistContext(null)
          setReportContext(
            pageReportContext?.pathname === pathname ? pageReportContext : null
          )
        }
      }}
      modal={mobile}
      disablePointerDismissal={!mobile}
    >
      <SheetTrigger
        render={<Button variant="ghost" size="sm" className="gap-1 px-1.5" />}
        aria-label="Ask Vimo"
        title="Ask Vimo"
      >
        <VimoAvatar className="size-7" />
        <span className="hidden text-xs sm:inline">Ask Vimo</span>
      </SheetTrigger>
      <SheetContent
        className="h-dvh! w-full! gap-0 overflow-hidden sm:max-w-[520px]!"
        showOverlay={mobile}
        showCloseButton={false}
      >
        <SheetHeader className="sr-only">
          <SheetTitle>Vimo assistant</SheetTitle>
          <SheetDescription>
            Chat with Vimo while keeping your current page open. Your
            conversation continues on the full Vimo page.
          </SheetDescription>
        </SheetHeader>
        <AssistantWorkspace
          compact
          actions={
            <>
              <Button
                variant="ghost"
                size="icon-sm"
                nativeButton={false}
                role="link"
                render={<Link href="/dashboard/assistant" />}
                onClick={() => {
                  setOpen(false)
                  setOpenAssistant(false)
                  setReportContext(null)
                }}
                aria-label="Open full Vimo page"
                title="Open full Vimo page"
              >
                <Maximize2 />
              </Button>
              <SheetClose
                render={<Button variant="ghost" size="icon-sm" />}
                aria-label="Close Vimo"
                title="Close Vimo"
              >
                <X />
              </SheetClose>
            </>
          }
        />
      </SheetContent>
    </Sheet>
  )
}
