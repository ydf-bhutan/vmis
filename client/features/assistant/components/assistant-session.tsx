"use client"

import { createContext, useContext, useState, type ReactNode } from "react"
import { useAssistant } from "../hooks/use-assistant"

function useSessionState() {
  const assistant = useAssistant()
  const [motionEnabled, setMotionEnabled] = useState(true)
  const [prompt, setPrompt] = useState("")
  const [resetOpen, setResetOpen] = useState(false)
  const [copiedId, setCopiedId] = useState<string | null>(null)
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
  }
}

const SessionContext = createContext<ReturnType<typeof useSessionState> | null>(
  null
)

export function AssistantSessionProvider({
  children,
}: {
  children: ReactNode
}) {
  const session = useSessionState()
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
