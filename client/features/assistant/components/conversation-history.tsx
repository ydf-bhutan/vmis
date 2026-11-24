"use client"

import { useState } from "react"
import {
  useInfiniteQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query"
import { Ellipsis, MessageSquare, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"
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
  type Conversation,
} from "../api/conversations"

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
  const [selected, setSelected] = useState<Conversation | null>(null)
  const queryKey = conversationKeys.list(ownerId)
  const history = useInfiniteQuery({
    queryKey,
    enabled: Boolean(ownerId && open),
    queryFn: ({ pageParam, signal }) => listConversations(pageParam, signal),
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
      client.setQueryData<typeof history.data>(
        queryKey,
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
      void client.invalidateQueries({ queryKey })
    },
  })
  return (
    <nav
      aria-label="Past conversations"
      className="min-h-0 flex-1 overflow-y-auto px-2 pb-3"
    >
      {history.isPending && (
        <p role="status" className="px-2 py-3 text-sm text-muted-foreground">
          Loading conversations…
        </p>
      )}
      {history.isSuccess && !items.length && (
        <p className="px-2 py-3 text-sm text-muted-foreground">
          Your conversations will appear here.
        </p>
      )}
      {items.length > 0 && (
        <div className="space-y-1">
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
              <DropdownMenu>
                <DropdownMenuTrigger
                  render={<Button size="icon-sm" variant="ghost" />}
                  aria-label={`Actions for ${item.title}`}
                  disabled={busy || deletion.isPending}
                >
                  <Ellipsis />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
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
      {history.isError && (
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
      {history.hasNextPage && !history.isError && (
        <Button
          variant="ghost"
          className="mt-2 w-full"
          disabled={history.isFetching}
          onClick={() => void history.fetchNextPage()}
        >
          {history.isFetchingNextPage ? "Loading…" : "Load more conversations"}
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
  )
}
