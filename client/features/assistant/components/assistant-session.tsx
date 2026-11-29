"use client"

import { createContext, useContext, useState, type ReactNode } from "react"
import { useAssistant } from "../hooks/use-assistant"
import type { ReportContext } from "../api/chat-stream"

function useSessionState(ownerId?: string) {
  const [motionEnabled, setMotionEnabled] = useState(true)
  const [prompt, setPrompt] = useState("")
  const [resetOpen, setResetOpen] = useState(false)
  const [copiedId, setCopiedId] = useState<string | null>(null)
  const [openAssistant, setOpenAssistant] = useState(false)
  const [shortlistContext, setShortlistContext] = useState<string | null>(null)
  const [reportContext, setReportContext] = useState<{
    pathname: string
    context: ReportContext
  } | null>(null)
  const [pageReportContext, setPageReportContext] =
    useState<typeof reportContext>(null)
  const assistant = useAssistant(ownerId, () => setReportContext(null))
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
    openAssistant,
    setOpenAssistant,
    shortlistContext,
    setShortlistContext,
    reportContext,
    setReportContext,
    pageReportContext,
    setPageReportContext,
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
  const session = useOptionalAssistantSession()
  if (!session) throw new Error("Vimo requires an AssistantSessionProvider")
  return session
}

export function useOptionalAssistantSession() {
  return useContext(SessionContext)
}
