"use client"

import { useEffect, useRef, useSyncExternalStore, type ReactNode } from "react"
import dynamic from "next/dynamic"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Maximize2, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable"
import { cn } from "cn"
import { VimoIcon } from "./vimo-icon"
import { useAssistantSession } from "./assistant-session"

const AssistantWorkspace = dynamic(
  () =>
    import("./assistant-workspace").then((module) => module.AssistantWorkspace),
  {
    loading: () => (
      <div
        role="status"
        aria-label="Loading Vimo"
        className="w-full space-y-4 p-4"
      >
        <Skeleton className="h-9 w-32" />
        <Skeleton className="h-24 w-full" />
      </div>
    ),
  }
)

const fullPage = "/dashboard/assistant"
const launcherId = "vimo-launcher"
const dockId = "vimo-dock"
const desktopQuery = "(min-width: 64rem)"

function subscribeToDesktop(onChange: () => void) {
  const query = window.matchMedia(desktopQuery)
  query.addEventListener("change", onChange)
  return () => query.removeEventListener("change", onChange)
}

export function AssistantLauncher() {
  const pathname = usePathname()
  const {
    openAssistant,
    setOpenAssistant,
    setReportContext,
    pageReportContext,
  } = useAssistantSession()
  if (pathname.replace(/\/+$/, "") === fullPage) return null

  return (
    <Button
      id={launcherId}
      type="button"
      variant="ghost"
      className="gap-1.5 pr-2.5 pl-0.5 max-sm:w-8 max-sm:px-0 max-sm:pointer-coarse:w-9"
      aria-label="Ask Vimo"
      aria-expanded={openAssistant}
      aria-controls={dockId}
      title="Ask Vimo"
      onClick={() => {
        setReportContext(
          !openAssistant && pageReportContext?.pathname === pathname
            ? pageReportContext
            : null
        )
        setOpenAssistant(!openAssistant)
      }}
    >
      <VimoIcon className="size-7" />
      <span className="hidden text-xs sm:inline">Ask Vimo</span>
    </Button>
  )
}

export function AssistantDockLayout({ children }: { children: ReactNode }) {
  const pathname = usePathname()
  const {
    openAssistant,
    hasOpenedAssistant,
    setOpenAssistant,
    setReportContext,
  } = useAssistantSession()
  const onFullPage = pathname.replace(/\/+$/, "") === fullPage
  const visible = openAssistant && !onFullPage
  const desktop = useSyncExternalStore(
    subscribeToDesktop,
    () => window.matchMedia(desktopQuery).matches,
    () => false
  )
  const dock = useRef<HTMLElement>(null)
  const wasVisible = useRef(false)

  useEffect(() => {
    if (visible) {
      dock.current?.focus({ preventScroll: true })
    } else if (wasVisible.current && !onFullPage) {
      document.getElementById(launcherId)?.focus({ preventScroll: true })
    }
    wasVisible.current = visible
  }, [visible, onFullPage])

  function close() {
    setOpenAssistant(false)
    setReportContext(null)
  }

  return (
    <ResizablePanelGroup
      orientation="horizontal"
      style={{ height: "auto", overflow: "clip" }}
      className={cn(
        "min-w-0 flex-1",
        visible
          ? "max-lg:[&>#vimo-chat-panel]:flex-1! max-lg:[&>#vimo-page-panel]:hidden!"
          : "[&>#vimo-chat-panel]:hidden! [&>#vimo-page-panel]:flex-1!"
      )}
    >
      <ResizablePanel
        id="vimo-page-panel"
        defaultSize="70%"
        minSize="44%"
        style={{ overflow: "visible" }}
      >
        {/* The full Vimo page fills what the header and any announcement leave. */}
        <div
          data-slot="dashboard-content"
          // Pages then use their own width for `sm:`, `lg:` and so on.
          data-beside-vimo={(visible && desktop) || undefined}
          className={cn(
            "min-w-0",
            onFullPage && "flex h-[calc(100dvh-3.5rem)] min-h-[420px] flex-col"
          )}
        >
          {children}
        </div>
      </ResizablePanel>
      {visible && desktop && (
        <ResizableHandle
          withHandle
          aria-label="Resize Vimo panel"
          className="sticky top-14 z-32 h-[calc(100dvh-3.5rem)] shrink-0 self-start"
        />
      )}
      <ResizablePanel
        id="vimo-chat-panel"
        defaultSize="30%"
        minSize={300}
        maxSize="56%"
        style={{ overflow: "visible" }}
      >
        <aside
          ref={dock}
          id={dockId}
          aria-label="Vimo assistant"
          tabIndex={-1}
          className={cn(
            // Above the seasonal effects, so nothing falls or rests on the chat.
            "sticky top-14 z-31 h-[calc(100dvh-3.5rem)] w-full min-w-0 bg-card outline-none",
            visible ? "flex" : "hidden"
          )}
          onKeyDown={(event) => {
            if (
              event.key === "Escape" &&
              !event.defaultPrevented &&
              event.currentTarget.contains(event.target as Node)
            ) {
              event.preventDefault()
              close()
            }
          }}
        >
          {!onFullPage && hasOpenedAssistant && (
            <AssistantWorkspace
              compact
              visible={visible}
              actions={
                <>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    nativeButton={false}
                    render={<Link href={fullPage} />}
                    onClick={close}
                    aria-label="Open full Vimo page"
                    title="Open full Vimo page"
                  >
                    <Maximize2 />
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-sm"
                    onClick={close}
                    aria-label="Close Vimo"
                    title="Close Vimo"
                  >
                    <X />
                  </Button>
                </>
              }
            />
          )}
        </aside>
      </ResizablePanel>
    </ResizablePanelGroup>
  )
}
