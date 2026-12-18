import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import type { ReactNode } from "react"
import { beforeEach, expect, it, vi } from "vitest"
import {
  cancelAction,
  confirmAction,
  type AssistantAction,
} from "../api/actions"
import { ActionCard } from "./action-card"

vi.mock("../api/actions", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/actions")>()),
  confirmAction: vi.fn(),
  cancelAction: vi.fn(),
}))
vi.mock("sonner", () => ({ toast: { success: vi.fn() } }))

const action: AssistantAction = {
  id: "action-1",
  kind: "event.save",
  title: "Save Beach clean-up",
  summary: "Adds it to your saved events.",
  confirm_label: "Save event",
  details: [{ label: "Event", value: "Beach clean-up" }],
  status: "pending",
  expires_at: new Date(Date.now() + 60_000).toISOString(),
  result: null,
}

function renderCard(item: AssistantAction, onChange = vi.fn()) {
  const client = new QueryClient({
    defaultOptions: { mutations: { retry: false } },
  })
  const invalidate = vi.spyOn(client, "invalidateQueries")
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  render(<ActionCard action={item} onChange={onChange} />, { wrapper })
  return { onChange, invalidate }
}

beforeEach(() => {
  vi.mocked(confirmAction).mockReset()
  vi.mocked(cancelAction).mockReset()
})

it("runs a change only after the user confirms it", async () => {
  const done: AssistantAction = {
    ...action,
    status: "completed",
    result: {
      message: "Saved Beach clean-up.",
      href: "/dashboard/volunteer-events",
      link_label: "Event opportunities",
    },
  }
  vi.mocked(confirmAction).mockResolvedValue(done)
  const { onChange, invalidate } = renderCard(action)
  expect(screen.getByText("Awaiting your confirmation")).toBeTruthy()
  expect(screen.getByText("Beach clean-up")).toBeTruthy()
  expect(confirmAction).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole("button", { name: "Save event" }))
  await waitFor(() => expect(onChange).toHaveBeenCalledWith(done))
  expect(confirmAction).toHaveBeenCalledWith("action-1")
  expect(invalidate).toHaveBeenCalledTimes(1)
})

it("cancels without running the change", async () => {
  vi.mocked(cancelAction).mockResolvedValue({ ...action, status: "cancelled" })
  const { onChange, invalidate } = renderCard(action)
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }))
  await waitFor(() =>
    expect(onChange).toHaveBeenCalledWith(
      expect.objectContaining({ status: "cancelled" })
    )
  )
  expect(confirmAction).not.toHaveBeenCalled()
  expect(invalidate).not.toHaveBeenCalled()
})

it("keeps the offer and shows the reason when confirmation is refused", async () => {
  vi.mocked(confirmAction).mockRejectedValue(
    new Error("This change is no longer available for your account.")
  )
  const { onChange } = renderCard(action)
  fireEvent.click(screen.getByRole("button", { name: "Save event" }))
  expect(
    await screen.findByText(
      "This change is no longer available for your account."
    )
  ).toBeTruthy()
  expect(onChange).not.toHaveBeenCalled()
  expect(screen.getByRole("button", { name: "Save event" })).toBeTruthy()
})

it("offers no buttons once an offer expired", () => {
  renderCard({
    ...action,
    expires_at: new Date(Date.now() - 1000).toISOString(),
  })
  expect(screen.getByText("Expired")).toBeTruthy()
  expect(screen.queryByRole("button")).toBeNull()
})

it("hides result links that leave the dashboard", () => {
  renderCard({
    ...action,
    status: "completed",
    result: {
      message: "Done.",
      href: "https://example.test/phish",
      link_label: "Open",
    },
  })
  expect(screen.getByText("Done.")).toBeTruthy()
  expect(screen.queryByRole("link")).toBeNull()
})
