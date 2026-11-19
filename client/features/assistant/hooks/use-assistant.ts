"use client"

import { useEffect, useRef, useState, type SetStateAction } from "react"
import {
  streamChat,
  type ChatTurn,
  type NameProposal,
} from "../api/chat-stream"

export type ChatMessage = ChatTurn & {
  id: string
  status: "complete" | "streaming" | "failed" | "stopped"
  thinking?: string
  proposal?: NameProposal
  proposalStatus?: "applied" | "rejected"
}

type Conversation = { id: string; messages: ChatMessage[] }

export function useAssistant() {
  const [initialId] = useState(() => crypto.randomUUID())
  const [conversationId, setConversationId] = useState(initialId)
  const [conversations, setConversations] = useState<Conversation[]>([
    { id: initialId, messages: [] },
  ])
  const messages =
    conversations.find((item) => item.id === conversationId)?.messages ?? []
  const history = conversations
    .filter((item) => item.messages.length > 0)
    .map((item) => ({
      id: item.id,
      title:
        item.messages
          .find((message) => message.role === "user")
          ?.content.replace(/\s+/g, " ")
          .trim() || "Conversation",
    }))
    .reverse()
  function setMessages(update: SetStateAction<ChatMessage[]>) {
    setConversations((previous) =>
      previous.map((item) =>
        item.id === conversationId
          ? {
              ...item,
              messages:
                typeof update === "function" ? update(item.messages) : update,
            }
          : item
      )
    )
  }
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState("")
  const [failedText, setFailedText] = useState("")
  const active = useRef<AbortController | null>(null)
  const generation = useRef(0)
  useEffect(
    () => () => {
      generation.current++
      active.current?.abort()
    },
    []
  )

  function send(text: string): boolean {
    const content = text.trim()
    if (!content || active.current) return false
    const controller = new AbortController()
    active.current = controller
    const current = ++generation.current
    const userId = crypto.randomUUID(),
      assistantId = crypto.randomUUID()
    const history = messages
      .filter(
        (message) => message.status === "complete" && message.content.trim()
      )
      .slice(-28)
      .map(({ role, content }) => ({ role, content: content.slice(0, 12000) }))
    const turns: ChatTurn[] = [...history, { role: "user", content }]
    while (
      turns.reduce((sum, turn) => sum + turn.content.length, 0) > 48000 &&
      turns.length > 1
    )
      turns.shift()
    while (turns.length > 1 && turns[0].role !== "user") turns.shift()
    setMessages((previous) => [
      ...previous,
      { id: userId, role: "user", content, status: "streaming" },
      { id: assistantId, role: "assistant", content: "", status: "streaming" },
    ])
    setBusy(true)
    setNotice("")
    setFailedText("")
    void (async () => {
      try {
        const append = (field: "content" | "thinking", delta: string) => {
          if (generation.current !== current) return
          setMessages((previous) =>
            previous.map((message) =>
              message.id === assistantId
                ? { ...message, [field]: (message[field] ?? "") + delta }
                : message
            )
          )
        }
        await streamChat(
          turns,
          controller.signal,
          (delta) => append("content", delta),
          (delta) => append("thinking", delta),
          (proposal) => {
            if (generation.current !== current) return
            setMessages((previous) =>
              previous.map((message) =>
                message.id === assistantId ? { ...message, proposal } : message
              )
            )
          },
          conversationId
        )
        if (generation.current !== current) return
        setMessages((previous) =>
          previous.map((message) =>
            message.id === userId || message.id === assistantId
              ? { ...message, status: "complete" }
              : message
          )
        )
      } catch (error) {
        if (generation.current !== current) return
        const stopped = controller.signal.aborted
        setMessages((previous) =>
          previous.map((message) =>
            message.id === userId || message.id === assistantId
              ? { ...message, status: stopped ? "stopped" : "failed" }
              : message
          )
        )
        setNotice(
          stopped
            ? "Response stopped."
            : error instanceof Error
              ? error.message
              : "Could not get a response. Please try again."
        )
        if (!stopped) setFailedText(content)
      } finally {
        if (generation.current === current) {
          active.current = null
          setBusy(false)
        }
      }
    })()
    return true
  }

  function stop() {
    active.current?.abort()
  }
  function recordProposalDecision(
    messageId: string,
    status: "applied" | "rejected"
  ) {
    const followUpId = crypto.randomUUID()
    setMessages((previous) => {
      const message = previous.find((item) => item.id === messageId)
      if (!message?.proposal || message.proposalStatus) return previous
      const { username, proposed_name } = message.proposal
      const content =
        status === "applied"
          ? `The name for @${username} has been updated to ${proposed_name}.`
          : `The name change for @${username} was rejected. No changes were made.`
      return [
        ...previous.map((item) =>
          item.id === messageId ? { ...item, proposalStatus: status } : item
        ),
        { id: followUpId, role: "assistant", content, status: "complete" },
      ]
    })
  }
  function reset() {
    generation.current++
    active.current?.abort()
    active.current = null
    const id = crypto.randomUUID()
    setConversations((previous) => [
      ...previous
        .filter((item) => item.messages.length > 0)
        .map((item) =>
          item.id === conversationId
            ? {
                ...item,
                messages: item.messages.map((message) =>
                  message.status === "streaming"
                    ? { ...message, status: "stopped" as const }
                    : message
                ),
              }
            : item
        ),
      { id, messages: [] },
    ])
    setConversationId(id)
    setBusy(false)
    setNotice("")
    setFailedText("")
  }
  function selectConversation(id: string) {
    if (
      active.current ||
      id === conversationId ||
      !conversations.some((item) => item.id === id)
    )
      return
    setConversations((previous) =>
      previous.filter(
        (item) => item.id !== conversationId || item.messages.length > 0
      )
    )
    setConversationId(id)
    setNotice("")
    setFailedText("")
  }
  return {
    messages,
    busy,
    notice,
    failedText,
    send,
    stop,
    reset,
    recordProposalDecision,
    history,
    conversationId,
    selectConversation,
  }
}
