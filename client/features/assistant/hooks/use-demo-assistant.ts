"use client"

import { useEffect, useRef, useState } from "react"
import { createDemoResult } from "../data/demo-data"
import type { AssistantMessage, DemoRequest } from "../types/assistant"

export function useDemoAssistant() {
  const [messages, setMessages] = useState<AssistantMessage[]>([])
  const [step, setStep] = useState<number | null>(null)
  const [notice, setNotice] = useState("")
  const timers = useRef<ReturnType<typeof setTimeout>[]>([])
  const running = useRef(false)

  function clearTimers() {
    timers.current.forEach(clearTimeout)
    timers.current = []
    running.current = false
  }

  useEffect(() => () => clearTimers(), [])

  function send(request: DemoRequest) {
    if (running.current || !request.text.trim()) return false
    if (messages.length >= 40) {
      setNotice(
        "This preview has reached its conversation limit. Download your drafts, then start a new conversation."
      )
      return false
    }
    running.current = true
    setNotice("")
    setMessages((previous) => [
      ...previous,
      {
        id: crypto.randomUUID(),
        role: "user",
        text: request.text.trim(),
        attachments: request.attachments,
      },
    ])
    setStep(0)
    timers.current = [
      setTimeout(() => setStep(1), 550),
      setTimeout(() => setStep(2), 1100),
      setTimeout(() => {
        setMessages((previous) => [
          ...previous,
          {
            id: crypto.randomUUID(),
            role: "assistant",
            result: createDemoResult(request),
          },
        ])
        setStep(null)
        clearTimers()
      }, 1700),
    ]
    return true
  }

  function stop() {
    clearTimers()
    setStep(null)
    setNotice("Response stopped. You can send a new message when you're ready.")
  }

  function reset() {
    clearTimers()
    setStep(null)
    setMessages([])
    setNotice("")
  }

  return { messages, step, notice, busy: step !== null, send, stop, reset }
}
