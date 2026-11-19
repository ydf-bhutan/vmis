import { act, renderHook, waitFor } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { streamChat } from "../api/chat-stream"
import { useAssistant } from "./use-assistant"

vi.mock("../api/chat-stream", () => ({ streamChat: vi.fn() }))
const stream = vi.mocked(streamChat)

beforeEach(() => {
  stream.mockReset()
})

describe("Vimo conversation", () => {
  it("keeps conversations separate when starting and revisiting chats", async () => {
    stream.mockImplementation(async (_messages, _signal, onText) =>
      onText("A response")
    )
    const { result } = renderHook(() => useAssistant())
    act(() => {
      result.current.send("First conversation")
    })
    await waitFor(() => expect(result.current.busy).toBe(false))
    const firstId = result.current.conversationId
    expect(stream.mock.calls[0][5]).toBe(firstId)
    act(() => result.current.reset())
    expect(result.current.messages).toHaveLength(0)
    act(() => {
      result.current.send("Second conversation")
    })
    await waitFor(() => expect(result.current.busy).toBe(false))
    expect(result.current.history.map((item) => item.title)).toEqual([
      "Second conversation",
      "First conversation",
    ])
    act(() => result.current.selectConversation(firstId))
    expect(result.current.messages[0].content).toBe("First conversation")
    act(() => {
      result.current.send("Follow-up")
    })
    await waitFor(() => expect(stream).toHaveBeenCalledTimes(3))
    expect(stream.mock.calls[2][5]).toBe(firstId)
    expect(stream.mock.calls[2][0]).toEqual([
      { role: "user", content: "First conversation" },
      { role: "assistant", content: "A response" },
      { role: "user", content: "Follow-up" },
    ])
  })

  it("adds a confirmed action to the conversation and future history once", async () => {
    const proposal = {
      proposal_id: "1",
      username: "tashi",
      current_name: "Old",
      proposed_name: "New",
      expires_at: "2030-01-01T00:00:00Z",
    }
    stream
      .mockImplementationOnce(
        async (_messages, _signal, onText, _onThinking, onProposal) => {
          onText("Please confirm.")
          onProposal?.(proposal)
        }
      )
      .mockResolvedValueOnce(undefined)
    const { result } = renderHook(() => useAssistant())
    act(() => {
      result.current.send("Change the name")
    })
    await waitFor(() => expect(result.current.busy).toBe(false))
    const messageId = result.current.messages[1].id
    act(() => {
      result.current.recordProposalDecision(messageId, "applied")
      result.current.recordProposalDecision(messageId, "applied")
    })
    expect(result.current.messages.at(-1)?.content).toBe(
      "The name for @tashi has been updated to New."
    )
    expect(result.current.messages).toHaveLength(3)
    expect(result.current.messages[1].proposalStatus).toBe("applied")
    act(() => {
      result.current.send("What happened?")
    })
    await waitFor(() => expect(stream).toHaveBeenCalledTimes(2))
    expect(stream.mock.calls[1][0]).toContainEqual({
      role: "assistant",
      content: "The name for @tashi has been updated to New.",
    })
  })

  it("shows deltas as they arrive and retains completed turns for the next request", async () => {
    let finish!: () => void
    stream
      .mockImplementationOnce(async (_messages, _signal, onText) => {
        onText("First")
        await new Promise<void>((resolve) => {
          finish = resolve
        })
        onText(" response")
      })
      .mockResolvedValueOnce(undefined)
    const { result } = renderHook(() => useAssistant())
    act(() => {
      expect(result.current.send("Hello")).toBe(true)
    })
    await waitFor(() =>
      expect(result.current.messages.at(-1)?.content).toBe("First")
    )
    expect(result.current.busy).toBe(true)
    await act(async () => finish())
    await waitFor(() => expect(result.current.busy).toBe(false))
    expect(result.current.messages.at(-1)?.content).toBe("First response")
    act(() => {
      result.current.send("Next")
    })
    await waitFor(() => expect(stream).toHaveBeenCalledTimes(2))
    expect(stream.mock.calls[1][0]).toEqual([
      { role: "user", content: "Hello" },
      { role: "assistant", content: "First response" },
      { role: "user", content: "Next" },
    ])
  })

  it("stops an active stream and excludes the incomplete turn from future history", async () => {
    stream
      .mockImplementationOnce(
        (_messages, signal, onText) =>
          new Promise((_resolve, reject) => {
            onText("partial")
            signal.addEventListener("abort", () =>
              reject(new DOMException("Aborted", "AbortError"))
            )
          })
      )
      .mockResolvedValueOnce(undefined)
    const { result } = renderHook(() => useAssistant())
    act(() => {
      result.current.send("First")
    })
    await waitFor(() =>
      expect(result.current.messages.at(-1)?.content).toBe("partial")
    )
    act(() => result.current.stop())
    await waitFor(() => expect(result.current.notice).toBe("Response stopped."))
    act(() => {
      result.current.send("Second")
    })
    await waitFor(() => expect(stream).toHaveBeenCalledTimes(2))
    expect(stream.mock.calls[1][0]).toEqual([
      { role: "user", content: "Second" },
    ])
  })

  it("discards a late response after the conversation is reset", async () => {
    let complete!: () => void
    stream.mockImplementationOnce(async (_messages, _signal, onText) => {
      await new Promise<void>((resolve) => {
        complete = resolve
      })
      onText("late")
    })
    const { result } = renderHook(() => useAssistant())
    act(() => {
      result.current.send("Hello")
    })
    act(() => result.current.reset())
    await act(async () => complete())
    expect(result.current.messages).toEqual([])
    expect(result.current.busy).toBe(false)
  })
})
