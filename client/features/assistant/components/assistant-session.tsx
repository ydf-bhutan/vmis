"use client"

import { createContext, useContext, useState, type ReactNode } from "react"
import { demoEvents } from "../data/demo-data"
import { useDemoAssistant } from "../hooks/use-demo-assistant"
import type {
  AssistantResult,
  AssistantTask,
  Attachment,
} from "../types/assistant"

export type AssistantOutput = {
  id: string
  result: AssistantResult
  kind: "draft" | "sources"
}

function useSessionState() {
  const assistant = useDemoAssistant()
  const [motionEnabled, setMotionEnabled] = useState(true)
  const [task, setTask] = useState<AssistantTask>("report")
  const [eventId, setEventId] = useState(demoEvents[0].id)
  const [prompt, setPrompt] = useState("")
  const [notes, setNotes] = useState("")
  const [attachments, setAttachments] = useState<Attachment[]>([])
  const [attachmentError, setAttachmentError] = useState("")
  const [contextOpen, setContextOpen] = useState(false)
  const [resetOpen, setResetOpen] = useState(false)
  const [output, setOutput] = useState<AssistantOutput | null>(null)
  const [draft, setDraft] = useState("")
  const [savedDrafts, setSavedDrafts] = useState<Record<string, string>>({})
  const [copiedId, setCopiedId] = useState<string | null>(null)
  return {
    assistant,
    motionEnabled,
    setMotionEnabled,
    task,
    setTask,
    eventId,
    setEventId,
    prompt,
    setPrompt,
    notes,
    setNotes,
    attachments,
    setAttachments,
    attachmentError,
    setAttachmentError,
    contextOpen,
    setContextOpen,
    resetOpen,
    setResetOpen,
    output,
    setOutput,
    draft,
    setDraft,
    savedDrafts,
    setSavedDrafts,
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
