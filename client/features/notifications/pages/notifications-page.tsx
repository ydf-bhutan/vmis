"use client"
import { useState } from "react"
import Link from "next/link"
import { Bell, Check, CheckCheck, Mail, Settings2, Trash2 } from "lucide-react"
import { useMutation } from "@tanstack/react-query"
import { toast } from "sonner"
import { EmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { formatDate } from "@/features/management/lib/workflow"
import {
  dismiss,
  markRead,
  readAll,
  safeActionPath,
  setPreference,
  type Preference,
} from "../api/notifications-api"
import {
  useInbox,
  useNotificationPreferences,
  useNotificationRefresh,
  useUnreadCount,
} from "../hooks/use-notifications"

export function NotificationsPage() {
  const [unread, setUnread] = useState(false),
    [settings, setSettings] = useState(false)
  const inbox = useInbox(unread),
    preferences = useNotificationPreferences(settings),
    count = useUnreadCount(),
    refresh = useNotificationRefresh()
  const refreshPreferences = useNotificationRefresh(true)
  const action = useMutation({
    mutationFn: (data: {
      action: "read" | "unread" | "dismiss" | "all"
      id?: string
    }) =>
      data.action === "all"
        ? readAll()
        : data.action === "dismiss"
          ? dismiss(data.id!)
          : markRead(data.id!, data.action === "read"),
    onSuccess: refresh,
    onError: (error) => toast.error(error.message),
  })
  const preference = useMutation({
    mutationFn: setPreference,
    onSuccess: async () => {
      toast.success("Notification preferences updated.")
      await refreshPreferences()
    },
    onError: (error) => toast.error(error.message),
  })
  const items = inbox.data?.pages.flatMap((page) => page.data) ?? []
  return (
    <main className="mx-auto w-full max-w-[1000px] min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <PageTitle icon={Bell}>Notifications</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            Keep track of your VMIS updates and review requests.
          </p>
        </div>
        <Badge variant="secondary">{count.data ?? 0} unread</Badge>
      </div>
      <ListToolbar
        className="my-6"
        actions={
          <>
            <Button
              variant="outline"
              disabled={!count.data || action.isPending}
              onClick={() => action.mutate({ action: "all" })}
            >
              <CheckCheck className="size-4" />
              Mark all read
            </Button>
            <Button
              variant="outline"
              onClick={() => setSettings(!settings)}
              aria-expanded={settings}
            >
              <Settings2 className="size-4" />
              Preferences
            </Button>
          </>
        }
      >
        <Button
          variant={!unread ? "default" : "outline"}
          onClick={() => setUnread(false)}
        >
          All
        </Button>
        <Button
          variant={unread ? "default" : "outline"}
          onClick={() => setUnread(true)}
        >
          Unread
        </Button>
      </ListToolbar>
      {settings && (
        <Card className="mb-6">
          <CardContent className="space-y-4">
            <h2 className="font-semibold">Notification preferences</h2>
            <p className="text-sm text-muted-foreground">
              Choose how you receive updates. Essential system and account
              messages stay enabled.
            </p>
            {preferences.isPending ? (
              <Skeleton className="h-24 w-full" />
            ) : preferences.isError ? (
              <div role="alert">
                Preferences could not be loaded.
                <Button
                  variant="ghost"
                  onClick={() => void preferences.refetch()}
                >
                  Retry
                </Button>
              </div>
            ) : (
              preferences.data.map((row: Preference) => (
                <div
                  key={row.category}
                  className="flex flex-col gap-3 border-t pt-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <span className="text-sm font-medium">
                    {
                      {
                        WORKFLOW: "Applications and reviews",
                        EVENT: "Events",
                        RECOGNITION: "Badges and milestones",
                      }[row.category]
                    }
                  </span>
                  <div className="flex gap-5">
                    <div className="flex items-center gap-2">
                      <Label htmlFor={`inapp-${row.category}`}>
                        <Bell className="size-3.5" />
                        In-app
                        <span className="sr-only">
                          {` notifications for ${{ WORKFLOW: "Applications and reviews", EVENT: "Events", RECOGNITION: "Badges and milestones" }[row.category]}`}
                        </span>
                      </Label>
                      <Switch
                        id={`inapp-${row.category}`}
                        aria-label={`In-app notifications for ${{ WORKFLOW: "Applications and reviews", EVENT: "Events", RECOGNITION: "Badges and milestones" }[row.category]}`}
                        checked={row.in_app}
                        disabled={preference.isPending}
                        onCheckedChange={(value) =>
                          preference.mutate({ ...row, in_app: value })
                        }
                      />
                    </div>
                    <div className="flex items-center gap-2">
                      <Label htmlFor={`email-${row.category}`}>
                        <Mail className="size-3.5" />
                        Email
                        <span className="sr-only">
                          {` notifications for ${{ WORKFLOW: "Applications and reviews", EVENT: "Events", RECOGNITION: "Badges and milestones" }[row.category]}`}
                        </span>
                      </Label>
                      <Switch
                        id={`email-${row.category}`}
                        aria-label={`Email notifications for ${{ WORKFLOW: "Applications and reviews", EVENT: "Events", RECOGNITION: "Badges and milestones" }[row.category]}`}
                        checked={row.email}
                        disabled={preference.isPending}
                        onCheckedChange={(value) =>
                          preference.mutate({ ...row, email: value })
                        }
                      />
                    </div>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}
      {inbox.isPending ? (
        <div role="status" className="space-y-4">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
      ) : inbox.isError ? (
        <Card>
          <CardContent role="alert">
            <p>{inbox.error.message}</p>
            <Button
              variant="outline"
              onClick={() => void inbox.refetch()}
              className="mt-3"
            >
              Retry
            </Button>
          </CardContent>
        </Card>
      ) : !items.length ? (
        <EmptyState
          icon={Bell}
          title="You're all caught up"
          description={
            unread
              ? "You have no unread notifications."
              : "New updates will appear here."
          }
          action={
            unread ? (
              <Button variant="outline" onClick={() => setUnread(false)}>
                View all notifications
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <Card
              key={item.id}
              className={item.read_at ? "" : "border-primary/25 bg-accent/20"}
            >
              <CardContent>
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0">
                    <div className="flex items-start gap-2">
                      {!item.read_at && (
                        <span className="mt-2 size-2 shrink-0 rounded-full bg-primary" />
                      )}
                      <h2 className="font-medium wrap-anywhere">
                        {item.title}
                      </h2>
                    </div>
                    <p className="mt-2 text-sm wrap-anywhere whitespace-pre-wrap text-muted-foreground">
                      {item.body}
                    </p>
                    <p className="mt-3 text-xs text-muted-foreground">
                      {formatDate(item.created_at)}
                    </p>
                    {safeActionPath(item.action_path) && (
                      <Button
                        variant="ghost"
                        size="sm"
                        nativeButton={false}
                        render={
                          <Link
                            href={safeActionPath(item.action_path)!}
                            onClick={() => {
                              if (!item.read_at)
                                action.mutate({ action: "read", id: item.id })
                            }}
                          />
                        }
                        className="mt-3"
                      >
                        View details
                      </Button>
                    )}
                  </div>
                  <div className="flex shrink-0 gap-1">
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      disabled={action.isPending}
                      aria-label={`${item.read_at ? "Mark unread" : "Mark read"}: ${item.title}`}
                      onClick={() =>
                        action.mutate({
                          action: item.read_at ? "unread" : "read",
                          id: item.id,
                        })
                      }
                    >
                      <Check className="size-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      disabled={action.isPending}
                      aria-label={`Dismiss: ${item.title}`}
                      onClick={() =>
                        action.mutate({ action: "dismiss", id: item.id })
                      }
                    >
                      <Trash2 className="size-4" />
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      {inbox.hasNextPage && (
        <Button
          variant="outline"
          className="mt-5 w-full"
          disabled={inbox.isFetchingNextPage}
          onClick={() => void inbox.fetchNextPage()}
        >
          {inbox.isFetchingNextPage ? "Loading…" : "Load more"}
        </Button>
      )}
    </main>
  )
}
