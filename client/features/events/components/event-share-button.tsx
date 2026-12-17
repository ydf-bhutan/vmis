"use client"

import { Share2 } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"

export function EventShareButton({
  path,
  title,
  size,
  className,
}: {
  path: string
  title: string
  size?: "sm"
  className?: string
}) {
  async function share() {
    const url = new URL(path, window.location.origin).href
    try {
      if (navigator.share) {
        await navigator.share({ title, url })
      } else {
        await navigator.clipboard.writeText(url)
        toast.success("Event link copied.")
      }
    } catch (error) {
      if (error instanceof Error && error.name === "AbortError") return
      toast.error("Could not share the event link.")
    }
  }

  return (
    <Button
      type="button"
      variant="outline"
      size={size}
      onClick={() => void share()}
      className={className}
    >
      <Share2 data-icon="inline-start" aria-hidden="true" />
      Share event
    </Button>
  )
}
