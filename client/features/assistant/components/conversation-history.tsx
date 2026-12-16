"use client"

import { useEffect, useId, useState } from "react"
import {
  useInfiniteQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query"
import {
  EllipsisVertical,
  MessageSquare,
  Pencil,
  Search,
  Trash2,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { managementError } from "@/features/management/lib/workflow"
import {
  conversationKeys,
  deleteConversation,
  listConversations,
  renameConversation,
  type Conversation,
} from "../api/conversations"

const dateLabel = new Intl.DateTimeFormat(undefined, {
  month: "short",
  day: "numeric",
})
const timeLabel = new Intl.DateTimeFormat(undefined, {
  hour: "numeric",
  minute: "2-digit",
})

function HistoryTime({ value }: { value: string }) {
  const date = new Date(value)
  if (!Number.isFinite(date.getTime())) return null
  return (
    <time dateTime={value} className="shrink-0 text-xs text-muted-foreground">
      {date.toDateString() === new Date().toDateString()
        ? timeLabel.format(date)
        : dateLabel.format(date)}
    </time>
  )
}

export function ConversationHistory({
  ownerId,
  open,
  currentId,
  busy,
  onSelect,
  onDelete,
}: {
  ownerId?: string
  open: boolean
  currentId: string
  busy: boolean
  onSelect: (id: string) => void
  onDelete: (id: string) => void
}) {
  const client = useQueryClient()
  const titleId = useId()
  const [selected, setSelected] = useState<Conversation | null>(null)
  const [editing, setEditing] = useState<Conversation | null>(null)
  const [title, setTitle] = useState("")
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState("")
  useEffect(() => {
    const timer = window.setTimeout(() => setFilter(search.trim()), 250)
    return () => window.clearTimeout(timer)
  }, [search])
  const listKey = conversationKeys.list(ownerId)
  const queryKey = [...listKey, filter]
  const history = useInfiniteQuery({
    queryKey,
    enabled: Boolean(ownerId && open),
    queryFn: ({ pageParam, signal }) =>
      listConversations(pageParam, signal, filter),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next_cursor,
    retry: false,
  })
  const items = [
    ...new Map(
      history.data?.pages.flatMap((page) =>
        page.items.map((item) => [item.id, item] as const)
      )
    ).values(),
  ]
  const deletion = useMutation({
    mutationFn: deleteConversation,
    onSuccess: (_result, id) => {
      client.removeQueries({ queryKey: conversationKeys.turns(ownerId, id) })
      client.setQueriesData<typeof history.data>(
        { queryKey: listKey },
        (previous) =>
          previous && {
            ...previous,
            pages: previous.pages.map((page) => ({
              ...page,
              items: page.items.filter((item) => item.id !== id),
            })),
          }
      )
      onDelete(id)
      setSelected(null)
      void client.invalidateQueries({ queryKey: listKey })
    },
  })
  const rename = useMutation({
    mutationFn: ({ id, title }: { id: string; title: string }) =>
      renameConversation(id, title),
    onSuccess: () => {
      setEditing(null)
      void client.invalidateQueries({ queryKey: listKey })
    },
  })
  const searching = search.trim() !== filter
  return (
    <>
      <div className="relative">
        <Search
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
        />
        <Input
          type="search"
          aria-label="Search conversations"
          placeholder="Search chats…"
          className="pl-8"
          maxLength={120}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>
      <nav
        aria-label="Past conversations"
        className="min-h-0 flex-1 overflow-y-auto overscroll-contain"
      >
        {(searching || history.isPending) && (
          <p role="status" className="px-2 py-3 text-sm text-muted-foreground">
            Loading conversations…
          </p>
        )}
        {!searching && history.isSuccess && !items.length && (
          <p className="px-2 py-3 text-sm text-muted-foreground">
            {filter
              ? "No chats match your search."
              : "Your conversations will appear here."}
          </p>
        )}
        {!searching && items.length > 0 && (
          <div className="space-y-1">
            <p className="px-2 py-1 text-xs font-medium text-muted-foreground">
              {filter ? "Matching chats" : "Recent chats"}
            </p>
            {items.map((item) => (
              <div className="flex items-center gap-1" key={item.id}>
                <Button
                  variant={item.id === currentId ? "secondary" : "ghost"}
                  className="min-w-0 flex-1 justify-start font-normal"
                  aria-current={item.id === currentId ? "true" : undefined}
                  title={item.title}
                  disabled={busy || deletion.isPending}
                  onClick={() => onSelect(item.id)}
                >
                  <MessageSquare className="size-4 shrink-0 text-muted-foreground" />
                  <span className="truncate">{item.title}</span>
                </Button>
                <HistoryTime value={item.updated_at} />
                <DropdownMenu>
                  <DropdownMenuTrigger
                    render={<Button size="icon-sm" variant="ghost" />}
                    aria-label={`Actions for ${item.title}`}
                    disabled={busy || deletion.isPending}
                  >
                    <EllipsisVertical aria-hidden="true" />
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuItem
                      onClick={() => {
                        rename.reset()
                        setTitle(item.title)
                        setEditing(item)
                      }}
                    >
                      <Pencil />
                      Rename chat
                    </DropdownMenuItem>
                    <DropdownMenuItem
                      variant="destructive"
                      onClick={() => {
                        deletion.reset()
                        setSelected(item)
                      }}
                    >
                      <Trash2 />
                      Delete conversation
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </div>
            ))}
          </div>
        )}
        {!searching && history.isError && (
          <div role="status" className="space-y-2 px-2 py-3 text-sm">
            <p>Could not load conversations.</p>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void history.refetch()}
            >
              Retry
            </Button>
          </div>
        )}
        {!searching && history.hasNextPage && !history.isError && (
          <Button
            variant="ghost"
            className="mt-2 w-full"
            disabled={history.isFetching}
            onClick={() => void history.fetchNextPage()}
          >
            {history.isFetchingNextPage
              ? "Loading…"
              : "Load more conversations"}
          </Button>
        )}
        <AlertDialog
          open={Boolean(selected)}
          onOpenChange={(next) => {
            if (!next && !deletion.isPending) setSelected(null)
          }}
        >
          <AlertDialogPortal>
            <AlertDialogBackdrop />
            <AlertDialogPopup>
              <AlertDialogTitle>Delete this conversation?</AlertDialogTitle>
              <AlertDialogDescription>
                This permanently deletes the messages and saved context for this
                chat.
              </AlertDialogDescription>
              {deletion.isError && (
                <p role="alert" className="text-sm text-destructive">
                  {managementError(deletion.error)}
                </p>
              )}
              <div className="flex justify-end gap-2">
                <Button
                  variant="outline"
                  disabled={deletion.isPending}
                  onClick={() => setSelected(null)}
                >
                  Cancel
                </Button>
                <Button
                  variant="destructive"
                  disabled={busy || deletion.isPending}
                  onClick={() => selected && deletion.mutate(selected.id)}
                >
                  {deletion.isPending ? "Deleting…" : "Delete conversation"}
                </Button>
              </div>
            </AlertDialogPopup>
          </AlertDialogPortal>
        </AlertDialog>
      </nav>
      <Dialog
        open={!!editing}
        onOpenChange={(next) => {
          if (!next && !rename.isPending) setEditing(null)
        }}
      >
        <DialogContent showCloseButton={!rename.isPending}>
          <DialogHeader>
            <DialogTitle>Rename chat</DialogTitle>
          </DialogHeader>
          <form
            className="grid gap-3"
            onSubmit={(event) => {
              event.preventDefault()
              if (
                editing &&
                title.trim() &&
                title.trim() !== editing.title &&
                !rename.isPending
              )
                rename.mutate({ id: editing.id, title: title.trim() })
            }}
          >
            <Label htmlFor={titleId}>Chat name</Label>
            <Input
              id={titleId}
              maxLength={120}
              required
              value={title}
              disabled={rename.isPending}
              onChange={(event) => setTitle(event.target.value)}
            />
            {rename.isError && (
              <p role="alert" className="text-sm text-destructive">
                {managementError(rename.error)}
              </p>
            )}
            <div className="flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={rename.isPending}
                onClick={() => setEditing(null)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={
                  rename.isPending ||
                  !title.trim() ||
                  title.trim() === editing?.title
                }
              >
                Save name
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </>
  )
}
