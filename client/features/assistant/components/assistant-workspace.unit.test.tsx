import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, expect, it, vi } from "vitest"
import { renderWithProviders } from "@/tests/render"
import { streamChat } from "../api/chat-stream"
import {
  clearConversationContext,
  compactConversation,
  type CompactionResult,
} from "../api/conversations"
import { AssistantSessionProvider } from "./assistant-session"
import { AssistantWorkspace } from "./assistant-workspace"

const state = vi.hoisted(() => ({ permissions: [] as string[] }))
vi.mock("next/navigation", () => ({ usePathname: () => "/dashboard" }))
vi.mock("../api/chat-stream", () => ({ streamChat: vi.fn() }))
vi.mock("../api/conversations", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/conversations")>()),
  readTurns: vi.fn(async () => ({
    items: [
      { id: "t1", prompt: "First question", answer: "Hi.", status: "complete" },
    ],
    next_before: null,
  })),
  compactConversation: vi.fn(),
  clearConversationContext: vi.fn(),
}))
vi.mock("@/features/permissions/hooks/use-permissions", () => ({
  usePermissions: () => ({
    can: (needs: string | readonly string[]) =>
      [needs].flat().every((code) => state.permissions.includes(code)),
  }),
}))
const stream = vi.mocked(streamChat)

function open() {
  return renderWithProviders(
    <AssistantSessionProvider ownerId="owner">
      <AssistantWorkspace />
    </AssistantSessionProvider>
  )
}

beforeEach(() => {
  // cmdk measures its list, which jsdom cannot do.
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: () => {},
    removeEventListener: () => {},
  }))
  Element.prototype.scrollIntoView = vi.fn()
  stream.mockReset()
  state.permissions = ["assistant.personal.use"]
})

it("asks a suggested question and names the lookup in progress", async () => {
  stream.mockImplementation((_input, _signal, { onProgress }) => {
    onProgress?.("Checking what needs your attention")
    return new Promise(() => {})
  })
  open()
  await userEvent.click(
    screen.getByRole("button", { name: "What needs my attention today?" })
  )
  expect(
    await screen.findByText(/Checking what needs your attention…/)
  ).toBeVisible()
  expect(screen.queryByRole("list", { name: "Suggested questions" })).toBeNull()
})

it("keeps the next question while a reply is still arriving", async () => {
  stream.mockImplementation(() => new Promise(() => {}))
  open()
  const composer = screen.getByRole("textbox", { name: "Your message" })
  await userEvent.type(composer, "First question{Enter}")
  expect(composer).toHaveValue("")
  await userEvent.type(composer, "Second question{Enter}")
  expect(composer).toHaveValue("Second question")
  expect(stream).toHaveBeenCalledTimes(1)
})

it("shows no suggestions when the account cannot ask them", () => {
  state.permissions = []
  open()
  expect(screen.queryByRole("list", { name: "Suggested questions" })).toBeNull()
})

it("runs a slash command from the keyboard without sending it", async () => {
  stream.mockImplementation(async (_input, _signal, { onText }) =>
    onText("Hi.")
  )
  vi.mocked(clearConversationContext).mockResolvedValue(undefined)
  open()
  const composer = screen.getByRole("textbox", { name: "Your message" })
  await userEvent.type(composer, "/")
  expect(screen.getByRole("option", { name: /^\/clear/ })).toHaveAttribute(
    "aria-disabled",
    "true"
  )
  await userEvent.clear(composer)
  await userEvent.type(composer, "First question{Enter}")
  await screen.findByRole("button", { name: "Copy assistant response" })
  expect(composer).toHaveFocus()

  await userEvent.type(composer, "/c")
  const options = screen.getAllByRole("option")
  expect(options).toHaveLength(3)
  expect(composer).toHaveAttribute("aria-activedescendant", options[0].id)
  await userEvent.keyboard("{ArrowDown}{Enter}")
  expect(composer).toHaveValue("")
  expect(await screen.findByText("Vimo starts fresh from here")).toBeVisible()
  expect(clearConversationContext).toHaveBeenCalledOnce()
  expect(stream).toHaveBeenCalledTimes(1)
})

it("holds the next message while older ones are summarized", async () => {
  stream.mockImplementation(async (_input, _signal, { onText }) =>
    onText("Hi.")
  )
  let finish: (result: CompactionResult) => void = () => {}
  vi.mocked(compactConversation).mockImplementation(
    () => new Promise((resolve) => (finish = resolve))
  )
  open()
  const composer = screen.getByRole("textbox", { name: "Your message" })
  await userEvent.type(composer, "First question{Enter}")
  await screen.findByRole("button", { name: "Copy assistant response" })
  await userEvent.type(composer, "/compact{Enter}Next{Enter}")
  expect(composer).toHaveValue("Next")
  expect(stream).toHaveBeenCalledTimes(1)
  expect(screen.getByText("Summarizing older messages…")).toBeVisible()
  expect(screen.getByRole("button", { name: "Stop" })).toBeEnabled()
  finish({ compacted: true, remaining: false })
  expect(await screen.findByText("Older messages summarized")).toBeVisible()
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Send" })).toBeEnabled()
  )
})

it("says when only part of the chat was summarized", async () => {
  stream.mockImplementation(async (_input, _signal, { onText }) =>
    onText("Hi.")
  )
  vi.mocked(compactConversation).mockResolvedValue({
    compacted: true,
    remaining: true,
  })
  open()
  const composer = screen.getByRole("textbox", { name: "Your message" })
  await userEvent.type(composer, "First question{Enter}")
  await screen.findByRole("button", { name: "Copy assistant response" })
  await userEvent.type(composer, "/compact{Enter}")
  expect(
    await screen.findByText(/^Some older messages summarized/)
  ).toBeVisible()
})

it("stops summarizing and lets the chat continue", async () => {
  stream.mockImplementation(async (_input, _signal, { onText }) =>
    onText("Hi.")
  )
  let signal: AbortSignal | undefined
  vi.mocked(compactConversation).mockImplementation(
    (_id, given) =>
      new Promise((_resolve, reject) => {
        signal = given
        given.addEventListener("abort", () => reject(given.reason))
      })
  )
  open()
  const composer = screen.getByRole("textbox", { name: "Your message" })
  await userEvent.type(composer, "First question{Enter}")
  await screen.findByRole("button", { name: "Copy assistant response" })
  await userEvent.type(composer, "/compact{Enter}")
  await userEvent.click(screen.getByRole("button", { name: "Stop" }))
  expect(signal?.aborted).toBe(true)
  expect(await screen.findByText("Summarizing stopped")).toBeVisible()
  await userEvent.type(composer, "Next{Enter}")
  await waitFor(() => expect(stream).toHaveBeenCalledTimes(2))
})

it("asks a question command and closes the menu with Escape", async () => {
  stream.mockImplementation(() => new Promise(() => {}))
  open()
  const composer = screen.getByRole("textbox", { name: "Your message" })
  await userEvent.click(screen.getByRole("button", { name: "Show commands" }))
  expect(screen.getAllByRole("option").length).toBeGreaterThan(5)
  await userEvent.keyboard("{Escape}")
  expect(screen.queryByRole("option")).toBeNull()
  await userEvent.type(composer, "brief{Enter}")
  expect(stream.mock.calls[0][0]).toMatchObject({
    content: "What needs my attention today?",
  })
})

it("shows in the chat why older messages could not be summarized", async () => {
  stream.mockImplementation(async (_input, _signal, { onText }) =>
    onText("Hi.")
  )
  vi.mocked(compactConversation).mockRejectedValue(
    new Error("Vimo could not summarize this chat. Nothing was changed.")
  )
  open()
  const composer = screen.getByRole("textbox", { name: "Your message" })
  await userEvent.type(composer, "First question{Enter}")
  await screen.findByRole("button", { name: "Copy assistant response" })
  await userEvent.type(composer, "/compact{Enter}")
  expect(
    await screen.findByText(/Vimo could not summarize this chat/)
  ).toBeVisible()
  expect(screen.queryByText("Summarizing older messages…")).toBeNull()
})
