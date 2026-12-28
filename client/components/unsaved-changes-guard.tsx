"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"

import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { registerLeaveGuard } from "@/lib/leave-guard"

/**
 * Asks before unsaved work is lost by following a link, closing the tab, or any
 * action run through `confirmLeave`. It cannot see the browser's Back button.
 */
export function UnsavedChangesGuard({ when }: { when: boolean }) {
  const router = useRouter()
  const [pending, setPending] = useState<{ leave: () => void } | null>(null)

  useEffect(() => {
    if (!when) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    const intercept = (event: MouseEvent) => {
      if (
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey
      )
        return
      const link =
        event.target instanceof Element
          ? event.target.closest<HTMLAnchorElement>("a[href]")
          : null
      if (!link || (link.target && link.target !== "_self") || link.download)
        return
      const url = new URL(link.href)
      // Other sites unload the page, which the browser already warns about.
      if (url.origin !== window.location.origin) return
      const path = url.pathname + url.search
      if (path === window.location.pathname + window.location.search) return
      event.preventDefault()
      // One warning is enough when several forms on the page are unsaved.
      event.stopImmediatePropagation()
      setPending({ leave: () => router.push(path + url.hash) })
    }
    window.addEventListener("beforeunload", warn)
    // Capture on window runs before the router's own link handler.
    window.addEventListener("click", intercept, true)
    const unregister = registerLeaveGuard((leave) => setPending({ leave }))
    return () => {
      unregister()
      window.removeEventListener("beforeunload", warn)
      window.removeEventListener("click", intercept, true)
    }
  }, [when, router])

  return (
    <AlertDialog
      open={pending !== null}
      onOpenChange={(open) => {
        if (!open) setPending(null)
      }}
    >
      <AlertDialogPortal>
        <AlertDialogBackdrop />
        <AlertDialogPopup>
          <div className="space-y-2">
            <AlertDialogTitle>Leave without saving?</AlertDialogTitle>
            <AlertDialogDescription>
              Your changes on this page will be lost.
            </AlertDialogDescription>
          </div>
          <div className="flex justify-end gap-2">
            <AlertDialogCancel
              render={<Button type="button" variant="outline" />}
            >
              Keep editing
            </AlertDialogCancel>
            <Button
              type="button"
              variant="destructive"
              onClick={() => {
                setPending(null)
                pending?.leave()
              }}
            >
              Leave without saving
            </Button>
          </div>
        </AlertDialogPopup>
      </AlertDialogPortal>
    </AlertDialog>
  )
}
