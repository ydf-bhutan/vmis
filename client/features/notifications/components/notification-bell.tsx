"use client"
import { useState } from "react"
import Link from "next/link"
import { Bell, CheckCheck } from "lucide-react"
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
  const mutation = useMutation({
    mutationFn: (id?: string) => (id ? markRead(id) : readAll()),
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
            className="absolute -top-0.5 -right-0.5 rounded-full bg-primary px-1.5 text-[10px] leading-4 text-primary-foreground"
          >
            {count.data! > 99 ? "99+" : count.data}
          </span>
        )}
      </PopoverTrigger>
      <PopoverContent
        align="end"
        className="w-[360px] max-w-[calc(100vw-2rem)] p-0"
      >
        <div className="flex items-center justify-between border-b px-4 py-3">
          <PopoverTitle>Notifications</PopoverTitle>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label="Mark all notifications read"
            disabled={mutation.isPending || !count.data}
            onClick={() => mutation.mutate(undefined)}
          >
            <CheckCheck className="size-4" />
          </Button>
        </div>
        <div className="max-h-80 overflow-y-auto">
          {query.isPending ? (
            <div className="space-y-3 p-4">
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
            </div>
          ) : query.isError ? (
            <div role="alert" className="p-4 text-sm">
              Notifications could not be loaded.
              <Button variant="link" onClick={() => void query.refetch()}>
                Retry
              </Button>
            </div>
          ) : query.data.pages.flatMap((page) => page.data).length === 0 ? (
            <p className="p-6 text-center text-sm text-muted-foreground">
              You’re all caught up.
            </p>
          ) : (
            query.data.pages
              .flatMap((page) => page.data)
              .map((item) => (
                <div
                  key={item.id}
                  className={`border-b px-4 py-3 ${item.read_at ? "" : "bg-accent/40"}`}
                >
                  <div className="flex items-start gap-2">
                    {!item.read_at && (
                      <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-primary" />
                    )}
                    <div className="min-w-0">
                      <p className="text-sm font-medium wrap-anywhere">
                        {item.title}
                      </p>
                      <p className="mt-1 text-xs wrap-anywhere text-muted-foreground">
                        {item.body}
                      </p>
                      <Button
                        variant="link"
                        size="sm"
                        nativeButton={false}
                        className="mt-2 h-auto p-0"
                        render={
                          <Link
                            href={
                              safeActionPath(item.action_path) ??
                              "/dashboard/notifications"
                            }
                            onClick={() => {
                              if (!item.read_at) mutation.mutate(item.id)
                              setOpen(false)
                            }}
                          />
                        }
                      >
                        View details
                      </Button>
                    </div>
                  </div>
                </div>
              ))
          )}
        </div>
        <Button
          variant="link"
          nativeButton={false}
          className="h-11 w-full"
          render={
            <Link
              href="/dashboard/notifications"
              onClick={() => setOpen(false)}
            />
          }
        >
          View all notifications
        </Button>
      </PopoverContent>
    </Popover>
  )
}
