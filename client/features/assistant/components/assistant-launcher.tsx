"use client"

import { useEffect, useState } from "react"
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
import { VimoShortlistSearch } from "@/features/volunteer-shortlisting/components/find-with-vimo"

export function AssistantLauncher() {
  const [open, setOpen] = useState(false)
  const pathname = usePathname()
  const mobile = useIsMobile()
  const { shortlistSearch, setShortlistSearch, motionEnabled } =
    useAssistantSession()
  const shortlist =
    shortlistSearch?.pathname === pathname ? shortlistSearch : null
  useEffect(
    () => () => setShortlistSearch(null),
    [pathname, setShortlistSearch]
  )
  if (pathname.replace(/\/+$/, "") === "/dashboard/assistant") return null

  return (
    <Sheet
      open={open || Boolean(shortlist)}
      onOpenChange={(next) => {
        setOpen(next)
        if (!next) setShortlistSearch(null)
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
        {shortlist ? (
          <VimoShortlistSearch
            key={shortlist.id}
            {...shortlist}
            motionEnabled={motionEnabled}
            onChat={() => {
              setOpen(true)
              setShortlistSearch(null)
            }}
            onClose={() => {
              setOpen(false)
              setShortlistSearch(null)
            }}
          />
        ) : (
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
                  onClick={() => setOpen(false)}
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
        )}
      </SheetContent>
    </Sheet>
  )
}
