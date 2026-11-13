"use client"

import { MessageSquare } from "lucide-react"
import { Button } from "@/components/ui/button"

type Conversation = { id: string; title: string }

export function ConversationHistory({
  conversations,
  currentId,
  busy,
  onSelect,
}: {
  conversations: Conversation[]
  currentId: string
  busy: boolean
  onSelect: (id: string) => void
}) {
  return (
    <nav
      aria-label="Past conversations"
      className="min-h-0 flex-1 overflow-y-auto px-2 pb-3"
    >
      {conversations.length ? (
        <div className="space-y-1">
          {conversations.map((item) => (
            <Button
              key={item.id}
              variant={item.id === currentId ? "secondary" : "ghost"}
              className="w-full justify-start font-normal"
              aria-current={item.id === currentId ? "true" : undefined}
              disabled={busy}
              onClick={() => onSelect(item.id)}
            >
              <MessageSquare className="size-4 shrink-0 text-muted-foreground" />
              <span className="truncate">{item.title}</span>
            </Button>
          ))}
        </div>
      ) : (
        <p className="px-2 py-3 text-sm text-muted-foreground">
          Your conversations will appear here.
        </p>
      )}
    </nav>
  )
}
