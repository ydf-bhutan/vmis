"use client"
import { useState } from "react"
import Link from "next/link"
import { Bell, CheckCheck, ChevronRight } from "lucide-react"
import { cn } from "cn"
import { useMutation } from "@tanstack/react-query"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import {
  Popover,
  PopoverContent,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover"
import { Skeleton } from "@/components/ui/skeleton"
import { markRead, readAll, safeActionPath } from "../api/notifications-api"
import {
  useInbox,
  useInboxFollowsCount,
  useNotificationRefresh,
  useNotificationStream,
  useUnreadCount,
} from "../hooks/use-notifications"

export function NotificationBell() {
  const [open, setOpen] = useState(false)
  const count = useUnreadCount(),
    query = useInbox(false, open, 5),
    refresh = useNotificationRefresh()
  useNotificationStream()
  useInboxFollowsCount()
  const newest = query.data?.pages[0]?.data[0]?.created_at
  const mutation = useMutation({
    mutationFn: (data: { id: string } | { upTo: string }) =>
      "id" in data ? markRead(data.id) : readAll(data.upTo),
    onSuccess: refresh,
    onError: (error) => toast.error(error.message),
  })
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        render={
          <Button
            variant="ghost"
            size="icon"
            className="relative"
            aria-label={`Notifications${count.data ? `, ${count.data} unread` : ""}`}
          />
        }
      >
        <Bell className="size-4" />
        {Boolean(count.data) && (
          <span
            aria-hidden="true"
            className="absolute -top-0.5 -right-0.5 rounded-full bg-primary px-1.5 text-[0.625rem] leading-4 text-primary-foreground"
          >
            {count.data! > 99 ? "99+" : count.data}
          </span>
        )}
      </PopoverTrigger>
      <PopoverContent
        align="end"
        className="w-[360px] gap-0 overflow-hidden p-0"
      >
        <div className="flex shrink-0 items-center justify-between border-b px-4 py-2.5">
          <PopoverTitle>Notifications</PopoverTitle>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label="Mark all notifications read"
            disabled={mutation.isPending || !count.data || !newest}
            onClick={() => newest && mutation.mutate({ upTo: newest })}
          >
            <CheckCheck className="size-4" />
          </Button>
        </div>
        <div className="max-h-80 min-h-0 [scrollbar-width:thin] overflow-y-auto overscroll-contain">
          {query.isPending ? (
            <div className="space-y-3 p-4">
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
            </div>
          ) : query.isError ? (
            <div role="alert" className="p-4 text-sm">
              Notifications could not be loaded.
              <Button variant="ghost" onClick={() => void query.refetch()}>
                Retry
              </Button>
            </div>
          ) : query.data.pages.flatMap((page) => page.data).length === 0 ? (
            <p className="p-6 text-center text-sm text-muted-foreground">
              You’re all caught up.
            </p>
          ) : (
            <ul className="divide-y">
              {query.data.pages
                .flatMap((page) => page.data)
                .map((item) => (
                  <li key={item.id}>
                    <Link
                      href={
                        safeActionPath(item.action_path) ??
                        "/dashboard/notifications"
                      }
                      onClick={() => {
                        if (!item.read_at) mutation.mutate({ id: item.id })
                        setOpen(false)
                      }}
                      className="group flex items-start gap-2.5 px-4 py-2.5 hover:bg-muted/60 hover:no-underline focus-visible:bg-muted/60 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
                    >
                      <span
                        aria-hidden="true"
                        className={cn(
                          "mt-1.5 size-1.5 shrink-0 rounded-full",
                          !item.read_at && "bg-primary"
                        )}
                      />
                      <div className="min-w-0 flex-1">
                        <p
                          className={cn(
                            "text-sm leading-5 wrap-anywhere",
                            !item.read_at && "font-semibold"
                          )}
                        >
                          {!item.read_at && (
                            <span className="sr-only">Unread: </span>
                          )}
                          {item.title.replace(/^VMIS:\s+/i, "")}
                        </p>
                        <p className="mt-0.5 line-clamp-2 text-xs leading-relaxed wrap-anywhere text-muted-foreground">
                          {item.body}
                        </p>
                      </div>
                      <ChevronRight
                        aria-hidden="true"
                        className="mt-0.5 size-4 shrink-0 text-muted-foreground group-hover:text-foreground"
                      />
                    </Link>
                  </li>
                ))}
            </ul>
          )}
        </div>
        <div className="shrink-0 border-t px-2 pt-1.5 pb-2">
          <Button
            variant="ghost"
            nativeButton={false}
            className="w-full"
            render={
              <Link
                href="/dashboard/notifications"
                onClick={() => setOpen(false)}
              />
            }
          >
            View all notifications
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  )
}
