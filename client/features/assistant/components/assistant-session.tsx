"use client"

import { createContext, useContext, useState, type ReactNode } from "react"
import { useAssistant } from "../hooks/use-assistant"
import type { ShortlistSearch } from "@/features/volunteer-shortlisting/components/find-with-vimo"

function useSessionState(ownerId?: string) {
  const assistant = useAssistant(ownerId)
  const [motionEnabled, setMotionEnabled] = useState(true)
  const [prompt, setPrompt] = useState("")
  const [resetOpen, setResetOpen] = useState(false)
  const [copiedId, setCopiedId] = useState<string | null>(null)
  const [shortlistSearch, setShortlistSearch] =
    useState<ShortlistSearch | null>(null)
  return {
    assistant,
    motionEnabled,
    setMotionEnabled,
    prompt,
    setPrompt,
    resetOpen,
    setResetOpen,
    copiedId,
    setCopiedId,
    shortlistSearch,
    setShortlistSearch,
  }
}

const SessionContext = createContext<ReturnType<typeof useSessionState> | null>(
  null
)

export function AssistantSessionProvider({
  children,
  ownerId,
}: {
  children: ReactNode
  ownerId?: string
}) {
  const session = useSessionState(ownerId)
  return (
    <SessionContext.Provider value={session}>
      {children}
    </SessionContext.Provider>
  )
}

export function useAssistantSession() {
  const session = useContext(SessionContext)
  if (!session) throw new Error("Vimo requires an AssistantSessionProvider")
  return session
}
