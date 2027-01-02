import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, renderHook, waitFor } from "@testing-library/react"
import type { ReactNode } from "react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { streamChat, type ChatInput } from "../api/chat-stream"
import { readTurns, type SavedTurn } from "../api/conversations"
import type { AssistantAction } from "../api/actions"
import { useAssistant } from "./use-assistant"

vi.mock("../api/chat-stream", () => ({ streamChat: vi.fn() }))
vi.mock("../api/conversations", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/conversations")>()),
  readTurns: vi.fn(),
}))
const stream = vi.mocked(streamChat)
const read = vi.mocked(readTurns)
const transcripts = new Map<string, SavedTurn[]>()

function renderAssistant() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return renderHook(() => useAssistant("test-owner"), {
    wrapper: ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    ),
  })
}

function store(input: ChatInput, answer: string | null) {
  transcripts.set(input.conversation_id, [
    ...(transcripts.get(input.conversation_id) ?? []),
    {
      id: input.turn_id,
      prompt: input.content,
      answer,
      status: answer === null ? "interrupted" : "complete",
    },
  ])
}

beforeEach(() => {
  transcripts.clear()
  stream.mockReset()
  read.mockReset()
  read.mockImplementation(async (id) => ({
    items: transcripts.get(id) ?? [],
    next_before: null,
  }))
})

describe("Vimo conversation", () => {
  it("passes report page filters and keeps earlier messages in the same conversation", async () => {
    stream.mockImplementation(async (input, _signal, { onText }) => {
      const answer = "Report response"
      onText(answer)
      store(input as ChatInput, answer)
    })
    const { result } = renderAssistant()
    act(() => {
      expect(result.current.send("How do I review an event report?")).toBe(true)
    })
    await waitFor(() => expect(result.current.busy).toBe(false))
    const context = {
      dataset: "upshift" as const,
      date_from: "2026-01-01",
      date_to: "2026-01-31",
      organization_id: "21416f42-4a6c-4286-8c8d-0d421ddba52f",
    }
    act(() => {
      expect(
        result.current.send("What evidence is missing?", {
          reportContext: context,
        })
      ).toBe(true)
    })
    await waitFor(() => expect(result.current.busy).toBe(false))
    expect(stream.mock.calls[1][0]).toMatchObject({
      conversation_id: result.current.conversationId,
      content: "What evidence is missing?",
      create: false,
      report_context: context,
    })
    await waitFor(() =>
      expect(result.current.messages.map((message) => message.content)).toEqual(
        [
          "How do I review an event report?",
          "Report response",
          "What evidence is missing?",
          "Report response",
        ]
      )
    )
  })

  it("shows when older messages are summarized, without holding the next question", async () => {
    let change: SavedTurn["context_change"] = "compacting"
    stream.mockImplementation(async (input, _signal, { onText }) => {
      onText("Hi.")
      store(input as ChatInput, "Hi.")
    })
    read.mockImplementation(async (id) => ({
      items: (transcripts.get(id) ?? []).map((turn, index) =>
        index === 0 ? { ...turn, context_change: change } : turn
      ),
      next_before: null,
    }))
    const { result } = renderAssistant()
    act(() => void result.current.send("First"))
    await waitFor(() =>
      expect(result.current.contextMarks).toMatchObject([
        { kind: "compact", status: "running" },
      ])
    )
    const after = result.current.messages[1].id
    expect(result.current.contextMarks[0].after).toBe(after)
    expect(result.current.updatingContext).toBe(false)
    act(() => {
      expect(result.current.send("Second")).toBe(true)
    })
    change = "compacted"
    await waitFor(
      () =>
        expect(result.current.contextMarks).toEqual([
          { after, kind: "compact", status: "done" },
        ]),
      { timeout: 4000 }
    )
    // A summary that could not be made leaves no line behind.
    change = null
    act(() => void result.current.reload())
    await waitFor(() => expect(result.current.contextMarks).toEqual([]))
  })

  it("lists the lookups until the answer continues", async () => {
    let finish = () => {}
    let answer = () => {}
    stream.mockImplementationOnce(
      (input, _signal, { onText, onProgress, onComposing }) =>
        new Promise<void>((resolve) => {
          onProgress?.("Checking your events")
          onProgress?.("Checking your service hours")
          onProgress?.("Checking your events")
          onText("\n\n")
          onComposing?.()
          answer = () => onText("Two events.")
          finish = () => {
            store(input as ChatInput, "Two events.")
            resolve()
          }
        })
    )
    const { result } = renderAssistant()
    act(() => void result.current.send("What is on this week?"))
    expect(result.current.messages.at(-1)).toMatchObject({
      steps: ["Checking your service hours", "Checking your events"],
      composing: true,
    })
    act(() => answer())
    expect(result.current.messages.at(-1)).toMatchObject({
      content: "\n\nTwo events.",
      steps: undefined,
      composing: false,
    })
    act(() => finish())
    await waitFor(() => expect(result.current.busy).toBe(false))
  })

  it("attaches proposed actions to the reply and reconciles a decision", async () => {
    const action: AssistantAction = {
      id: "action-1",
      kind: "event.save",
      title: "Save Beach clean-up",
      summary: "Adds it to your saved events.",
      confirm_label: "Save event",
      details: [],
      status: "pending",
      expires_at: "2026-12-18T12:15:00+06:00",
      result: null,
    }
    stream.mockImplementationOnce(
      async (input, _signal, { onText, onAction }) => {
        onAction?.(action)
        onText("Confirm the card to save it.")
        store(input as ChatInput, "Confirm the card to save it.")
        const turns = transcripts.get((input as ChatInput).conversation_id)!
        turns[turns.length - 1].actions = [action]
      }
    )
    const { result } = renderAssistant()
    act(() => {
      expect(
        result.current.send("Save the beach clean-up", {
          pagePath: "/dashboard/volunteer-events",
        })
      ).toBe(true)
    })
    expect(stream.mock.calls[0][0]).toMatchObject({
      page_path: "/dashboard/volunteer-events",
    })
    await waitFor(() =>
      expect(result.current.messages.at(-1)?.actions).toEqual([action])
    )
    await waitFor(() => expect(result.current.busy).toBe(false))
    const done = {
      ...action,
      status: "completed" as const,
      result: { message: "Saved.", href: null, link_label: null },
    }
    act(() => result.current.updateAction(done))
    await waitFor(() =>
      expect(result.current.messages.at(-1)?.actions).toEqual([done])
    )
  })

  it("reopens transcripts after remount and sends only the new prompt", async () => {
    stream.mockImplementation(async (input, _signal, { onText }) => {
      onText("A response")
      store(input as ChatInput, "A response")
    })
    const original = renderAssistant()
    act(() => {
      expect(original.result.current.send("First conversation")).toBe(true)
    })
    await waitFor(() => expect(original.result.current.busy).toBe(false))
    const firstId = original.result.current.conversationId
    expect(stream.mock.calls[0][0]).toMatchObject({
      conversation_id: firstId,
      create: true,
    })
    original.unmount()

    const { result } = renderAssistant()
    act(() => result.current.selectConversation(firstId))
    await waitFor(() =>
      expect(result.current.messages[0]?.content).toBe("First conversation")
    )
    act(() => {
      expect(result.current.send("Follow-up")).toBe(true)
    })
    await waitFor(() => expect(result.current.busy).toBe(false))
    expect(stream.mock.calls[1][0]).toEqual({
      conversation_id: firstId,
      turn_id: expect.any(String),
      content: "Follow-up",
      create: false,
    })
    act(() => result.current.reset())
    expect(result.current.messages).toHaveLength(0)
    expect(result.current.conversationId).not.toBe(firstId)
  })

  it("shows deltas while the response is in flight", async () => {
    let finish!: () => void
    stream.mockImplementationOnce(async (input, _signal, { onText }) => {
      onText("First")
      await new Promise<void>((resolve) => {
        finish = resolve
      })
      onText(" response")
      store(input as ChatInput, "First response")
    })
    const { result } = renderAssistant()
    act(() => {
      result.current.send("Hello")
    })
    await waitFor(() =>
      expect(result.current.messages.at(-1)?.content).toBe("First")
    )
    expect(result.current.busy).toBe(true)
    await act(async () => finish())
    await waitFor(() =>
      expect(result.current.messages.at(-1)).toMatchObject({
        content: "First response",
        status: "complete",
      })
    )
  })

  it("reconciles a saved reply when the connection drops before done", async () => {
    stream.mockImplementationOnce(async (input) => {
      store(input as ChatInput, "Saved after disconnect")
      throw new Error("The response was interrupted.")
    })
    const { result } = renderAssistant()
    act(() => {
      result.current.send("Hello")
    })
    await waitFor(() =>
      expect(result.current.messages.at(-1)?.content).toBe(
        "Saved after disconnect"
      )
    )
    expect(result.current.notice).toBe("")
    expect(result.current.canRetry).toBe(false)
  })

  it("keeps the saved prompt when a stream is stopped", async () => {
    stream.mockImplementationOnce(
      (input, signal, { onText }) =>
        new Promise((_resolve, reject) => {
          onText("partial")
          signal.addEventListener("abort", () => {
            store(input as ChatInput, null)
            reject(new DOMException("Aborted", "AbortError"))
          })
        })
    )
    const { result } = renderAssistant()
    act(() => {
      result.current.send("First")
    })
    await waitFor(() =>
      expect(result.current.messages.at(-1)?.content).toBe("partial")
    )
    act(() => result.current.stop())
    await waitFor(() => expect(result.current.busy).toBe(false))
    expect(result.current.notice).toBe("Response stopped.")
    expect(result.current.messages[0]?.content).toBe("First")
    expect(result.current.canRetry).toBe(false)
  })

  it("offers a fresh turn ID only after confirming the previous turn was interrupted", async () => {
    stream
      .mockImplementationOnce(async (input) => {
        store(input as ChatInput, null)
        throw new Error("Provider unavailable")
      })
      .mockImplementationOnce(async (input, _signal, { onText }) => {
        onText("Recovered")
        store(input as ChatInput, "Recovered")
      })
    const { result } = renderAssistant()
    act(() => {
      result.current.send("Hello")
    })
    await waitFor(() => expect(result.current.canRetry).toBe(true))
    act(() => {
      expect(result.current.retry()).toBe(true)
    })
    await waitFor(() =>
      expect(result.current.messages.at(-1)?.content).toBe("Recovered")
    )
    const first = stream.mock.calls[0][0] as ChatInput
    const retry = stream.mock.calls[1][0] as ChatInput
    expect(retry).toMatchObject({
      content: first.content,
      conversation_id: first.conversation_id,
      create: false,
    })
    expect(retry.turn_id).not.toBe(first.turn_id)
  })
})
