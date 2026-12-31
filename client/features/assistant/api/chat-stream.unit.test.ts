import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import {
  getAccessToken,
  setAccessToken,
} from "@/features/auth/lib/access-token"
import { streamChat } from "./chat-stream"

function responseFrom(parts: Uint8Array[]) {
  return new Response(
    new ReadableStream({
      start(controller) {
        for (const part of parts) controller.enqueue(part)
        controller.close()
      },
    }),
    { status: 200, headers: { "Content-Type": "text/event-stream" } }
  )
}

beforeEach(() => setAccessToken("synthetic-token"))
afterEach(() => vi.unstubAllGlobals())

describe("Vimo streaming transport", () => {
  it("delivers thinking separately from response text", async () => {
    const wire =
      'event: thinking\ndata: {"text":"Plan"}\n\nevent: delta\ndata: {"text":"Answer"}\n\nevent: done\ndata: {}\n\n'
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(responseFrom([new TextEncoder().encode(wire)]))
    )
    const answers: string[] = []
    const thoughts: string[] = []
    await streamChat(
      [{ role: "user", content: "hello" }],
      new AbortController().signal,
      {
        onText: (chunk) => answers.push(chunk),
        onThinking: (chunk) => thoughts.push(chunk),
      }
    )
    expect(answers).toEqual(["Answer"])
    expect(thoughts).toEqual(["Plan"])
  })
  it("delivers lookup progress separately from response text", async () => {
    const wire =
      'event: progress\ndata: {"label":"Checking your events"}\n\n' +
      'event: progress\ndata: {"label":7}\n\n' +
      'event: delta\ndata: {"text":"Answer"}\n\nevent: done\ndata: {}\n\n'
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(responseFrom([new TextEncoder().encode(wire)]))
    )
    const answers: string[] = []
    const labels: string[] = []
    await streamChat(
      [{ role: "user", content: "hello" }],
      new AbortController().signal,
      {
        onText: (chunk) => answers.push(chunk),
        onProgress: (label) => labels.push(label),
      }
    )
    expect(labels).toEqual(["Checking your events"])
    expect(answers).toEqual(["Answer"])
  })
  it("delivers proposed actions and ignores malformed ones", async () => {
    const action = {
      id: "a1",
      kind: "event.save",
      title: "Save Beach clean-up",
      summary: "Adds it to your saved events.",
      confirm_label: "Save event",
      details: [],
      status: "pending",
      expires_at: "2026-12-18T12:15:00+06:00",
      result: null,
    }
    const wire =
      `event: action\ndata: ${JSON.stringify(action)}\n\n` +
      'event: action\ndata: {"id":"broken"}\n\n' +
      'event: delta\ndata: {"text":"Confirm the card."}\n\nevent: done\ndata: {}\n\n'
    const fetcher = vi
      .fn()
      .mockResolvedValue(responseFrom([new TextEncoder().encode(wire)]))
    vi.stubGlobal("fetch", fetcher)
    const actions: unknown[] = []
    await streamChat(
      {
        conversation_id: "c1",
        turn_id: "t1",
        content: "Save it",
        create: true,
        page_path: "/dashboard/volunteer-events",
      },
      new AbortController().signal,
      { onText: () => {}, onAction: (item) => actions.push(item) }
    )
    expect(actions).toEqual([action])
    expect(JSON.parse(fetcher.mock.calls[0][1].body).page_path).toBe(
      "/dashboard/volunteer-events"
    )
  })

  it("decodes split UTF-8 SSE frames and delivers incremental text", async () => {
    const bytes = new TextEncoder().encode(
      'event: delta\r\ndata: {"text":"Hi བ"}\r\n\r\nevent: delta\ndata: {"text":"!"}\n\nevent: done\ndata: {}\n\n'
    )
    const tibetan = bytes.findIndex((value) => value >= 0xe0)
    const fetcher = vi
      .fn()
      .mockResolvedValue(
        responseFrom([
          bytes.slice(0, tibetan + 1),
          bytes.slice(tibetan + 1, tibetan + 2),
          bytes.slice(tibetan + 2),
        ])
      )
    vi.stubGlobal("fetch", fetcher)
    const chunks: string[] = []
    await streamChat(
      [{ role: "user", content: "hello" }],
      new AbortController().signal,
      { onText: (chunk) => chunks.push(chunk) }
    )
    expect(chunks).toEqual(["Hi བ", "!"])
    expect(fetcher.mock.calls[0][1].credentials).toBe("omit")
    expect(fetcher.mock.calls[0][1].headers.Authorization).toBe(
      "Bearer synthetic-token"
    )
  })

  it("sends the conversation identifier for trace grouping", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValue(
        responseFrom([new TextEncoder().encode("event: done\ndata: {}\n\n")])
      )
    vi.stubGlobal("fetch", fetcher)
    const sessionId = "3b745ecd-cb89-4161-a9fa-8d7b85456677"
    await streamChat(
      [{ role: "user", content: "hello" }],
      new AbortController().signal,
      { onText: () => {} },
      sessionId
    )
    expect(JSON.parse(fetcher.mock.calls[0][1].body)).toEqual({
      messages: [{ role: "user", content: "hello" }],
      session_id: sessionId,
      request_id: expect.stringMatching(/^[\da-f-]{36}$/),
    })
  })

  it("recognizes daily quota errors from the stream", async () => {
    const wire =
      'event: error\ndata: {"code":"vimo_daily_quota","message":"Vimo resets at midnight Bhutan time.","resets_at":"2026-12-01T00:00:00+06:00"}\n\n'
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(responseFrom([new TextEncoder().encode(wire)]))
    )
    await expect(
      streamChat(
        [{ role: "user", content: "hello" }],
        new AbortController().signal,
        { onText: vi.fn() }
      )
    ).rejects.toMatchObject({
      status: 429,
      code: "vimo_daily_quota",
      message: "Vimo resets at midnight Bhutan time.",
    })
  })

  it("surfaces provider failures after partial text", async () => {
    const wire =
      'event: delta\ndata: {"text":"partial"}\n\nevent: error\ndata: {"message":"Please retry"}\n\n'
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(responseFrom([new TextEncoder().encode(wire)]))
    )
    const chunks: string[] = []
    await expect(
      streamChat(
        [{ role: "user", content: "hello" }],
        new AbortController().signal,
        { onText: (chunk) => chunks.push(chunk) }
      )
    ).rejects.toThrow("Please retry")
    expect(chunks).toEqual(["partial"])
  })

  it("does not treat an interrupted stream as a completed answer", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          responseFrom([
            new TextEncoder().encode(
              'event: delta\ndata: {"text":"partial"}\n\n'
            ),
          ])
        )
    )
    await expect(
      streamChat(
        [{ role: "user", content: "hello" }],
        new AbortController().signal,
        { onText: () => undefined }
      )
    ).rejects.toThrow("interrupted")
  })

  it("does not clear a newer session when an old request returns 401", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async () => {
        setAccessToken("newer-session")
        return new Response(null, { status: 401 })
      })
    )
    await expect(
      streamChat(
        [{ role: "user", content: "hello" }],
        new AbortController().signal,
        { onText: () => undefined }
      )
    ).rejects.toThrow("session changed")
    expect(getAccessToken()).toBe("newer-session")
  })
})
