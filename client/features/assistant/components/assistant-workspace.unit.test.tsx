import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, expect, it, vi } from "vitest"
import { renderWithProviders } from "@/tests/render"
import { streamChat } from "../api/chat-stream"
import { AssistantSessionProvider } from "./assistant-session"
import { AssistantWorkspace } from "./assistant-workspace"

const state = vi.hoisted(() => ({ permissions: [] as string[] }))
vi.mock("next/navigation", () => ({ usePathname: () => "/dashboard" }))
vi.mock("../api/chat-stream", () => ({ streamChat: vi.fn() }))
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
