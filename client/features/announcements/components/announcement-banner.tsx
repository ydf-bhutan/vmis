"use client"

import { useState } from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Megaphone, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  useAnnouncementFeed,
  useMarkAnnouncementRead,
} from "../hooks/use-announcements"

/**
 * The newest unread announcement, shown across the dashboard until the reader
 * opens or dismisses it. Dismissing marks it as read, so the next one appears.
 */
export function AnnouncementBanner() {
  const pathname = usePathname()
  const onAnnouncements = pathname.startsWith("/dashboard/announcements")
  const feed = useAnnouncementFeed(!onAnnouncements)
  const markRead = useMarkAnnouncementRead()
  const [dismissed, setDismissed] = useState<string[]>([])
  const latest = feed.data?.latest_unread
  if (onAnnouncements || !latest || dismissed.includes(latest.id)) return null

  const others = (feed.data?.unread_count ?? 1) - 1
  const href = `/dashboard/announcements/${latest.id}`

  return (
    <section aria-label="New announcement" className="border-b bg-card">
      <div className="mx-auto flex w-full max-w-[1500px] items-center gap-3 px-5 py-3 sm:px-7 lg:px-8">
        <span
          aria-hidden="true"
          className="hidden size-9 shrink-0 items-center justify-center rounded-lg border bg-muted/50 text-muted-foreground sm:flex"
        >
          <Megaphone className="size-4" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="flex flex-wrap items-center gap-x-2 text-xs text-muted-foreground">
            <span>
              {latest.is_pinned ? "Pinned announcement" : "New announcement"}
            </span>
            {others > 0 && (
              <>
                <span aria-hidden="true">·</span>
                <Link
                  href="/dashboard/announcements"
                  className="underline-offset-4 hover:text-foreground hover:underline"
                >
                  {others} more unread
                </Link>
              </>
            )}
          </p>
          <p className="mt-0.5 truncate text-sm">
            <Link
              href={href}
              className="font-medium underline-offset-4 hover:underline"
            >
              {latest.title}
            </Link>
            {latest.excerpt && (
              <span className="text-muted-foreground max-md:hidden">
                {" "}
                — {latest.excerpt}
              </span>
            )}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Button
            variant="outline"
            size="sm"
            nativeButton={false}
            render={<Link href={href} />}
          >
            Read
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Dismiss “${latest.title}”`}
            title="Dismiss"
            onClick={() => {
              setDismissed((current) => [...current, latest.id])
              markRead.mutate(latest.id)
            }}
          >
            <X aria-hidden="true" />
          </Button>
        </div>
      </div>
    </section>
  )
}
