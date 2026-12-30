"use client"
import { useState } from "react"
import Link from "next/link"
import {
  Bell,
  Check,
  CheckCheck,
  ChevronDown,
  ChevronRight,
  EllipsisVertical,
  Mail,
  MailOpen,
  Settings2,
  SlidersHorizontal,
  Trash2,
} from "lucide-react"
import { useMutation } from "@tanstack/react-query"
import { toast } from "sonner"
import { EmptyState } from "@/components/empty-state"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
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
    mutationFn: (
      data:
        | { action: "read" | "unread" | "dismiss"; id: string }
        | { action: "all"; upTo: string }
    ) =>
      data.action === "all"
        ? readAll(data.upTo)
        : data.action === "dismiss"
          ? dismiss(data.id)
          : markRead(data.id, data.action === "read"),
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
      <header>
        <PageTitle icon={Bell}>Notifications</PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Keep track of your VMIS updates and review requests.
        </p>
      </header>
      <Tabs
        className="mt-5 gap-4"
        value={unread ? "unread" : "all"}
        onValueChange={(value) => setUnread(value === "unread")}
      >
        <ListToolbar
          onRefresh={() => {
            void inbox.refetch()
            void count.refetch()
          }}
          refreshing={inbox.isFetching || count.isFetching}
          refreshLabel="Refresh notifications"
          primaryControl={
            <TabsList aria-label="Notification status">
              <TabsTrigger value="all">All</TabsTrigger>
              <TabsTrigger
                value="unread"
                aria-label={count.data ? `Unread (${count.data})` : undefined}
              >
                Unread
                {Boolean(count.data) && (
                  <span className="tabular-nums">{count.data}</span>
                )}
              </TabsTrigger>
            </TabsList>
          }
          actions={
            <DropdownMenu>
              <DropdownMenuTrigger
                render={<Button variant="outline" className="bg-card" />}
              >
                <SlidersHorizontal
                  aria-hidden="true"
                  className="text-muted-foreground"
                />
                Options
                <ChevronDown
                  aria-hidden="true"
                  className="size-3.5 text-muted-foreground"
                />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="min-w-44">
                <DropdownMenuItem
                  disabled={!count.data || !items.length || action.isPending}
                  onClick={() =>
                    action.mutate({ action: "all", upTo: items[0].created_at })
                  }
                >
                  <CheckCheck className="size-4" />
                  Mark all read
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => setSettings(!settings)}>
                  <Settings2 className="size-4" />
                  {settings ? "Hide preferences" : "Preferences"}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          }
        />
        {settings && (
          <Card>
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
        <TabsContent value={unread ? "unread" : "all"}>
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
            <ul className="divide-y rounded-xl border bg-card">
              {items.map((item) => {
                const href = safeActionPath(item.action_path)
                const title = item.title.replace(/^VMIS:\s+/i, "")
                return (
                  <li
                    key={item.id}
                    className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-2 px-3.5 py-3.5 sm:px-4"
                  >
                    <div className="min-w-0">
                      <h2 className="flex min-h-7 items-center gap-2 text-sm font-medium wrap-anywhere">
                        {!item.read_at && (
                          <span
                            className="size-1.5 shrink-0 rounded-full bg-primary"
                            aria-hidden="true"
                          />
                        )}
                        {href ? (
                          <Link
                            href={href}
                            className="inline-flex min-w-0 items-center gap-1 hover:text-primary-text hover:no-underline focus-visible:rounded-xs"
                            onClick={() => {
                              if (!item.read_at)
                                action.mutate({ action: "read", id: item.id })
                            }}
                          >
                            <span>{title}</span>
                            <ChevronRight
                              aria-hidden="true"
                              className="size-3.5 shrink-0 text-muted-foreground"
                            />
                          </Link>
                        ) : (
                          title
                        )}
                      </h2>
                      <p className="mt-0.5 text-sm wrap-anywhere whitespace-pre-wrap text-muted-foreground">
                        {item.body}
                      </p>
                      <time
                        dateTime={item.created_at}
                        className="mt-1.5 block text-xs text-muted-foreground"
                      >
                        {!item.read_at && (
                          <span className="sr-only">Unread. </span>
                        )}
                        {formatDate(item.created_at)}
                      </time>
                    </div>
                    <DropdownMenu>
                      <DropdownMenuTrigger
                        render={
                          <Button
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Actions for ${title}`}
                            disabled={action.isPending}
                          />
                        }
                      >
                        <EllipsisVertical aria-hidden="true" />
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end" className="min-w-40">
                        <DropdownMenuItem
                          onClick={() =>
                            action.mutate({
                              action: item.read_at ? "unread" : "read",
                              id: item.id,
                            })
                          }
                        >
                          {item.read_at ? <MailOpen /> : <Check />}
                          {item.read_at ? "Mark as unread" : "Mark as read"}
                        </DropdownMenuItem>
                        <DropdownMenuItem
                          variant="destructive"
                          onClick={() =>
                            action.mutate({ action: "dismiss", id: item.id })
                          }
                        >
                          <Trash2 /> Dismiss
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </li>
                )
              })}
            </ul>
          )}
          {inbox.hasNextPage && (
            <Button
              variant="outline"
              className="mt-5 w-full sm:mx-auto sm:flex sm:w-fit"
              disabled={inbox.isFetchingNextPage}
              onClick={() => void inbox.fetchNextPage()}
            >
              {inbox.isFetchingNextPage ? "Loading…" : "Load more"}
            </Button>
          )}
        </TabsContent>
      </Tabs>
    </main>
  )
}
