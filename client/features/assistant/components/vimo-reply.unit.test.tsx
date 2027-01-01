import { act, render, screen } from "@testing-library/react"
import { expect, it, vi } from "vitest"
import { VimoActivity, VimoReply } from "./vimo-reply"

it("counts elapsed time while working and shows the final response duration", () => {
  vi.useFakeTimers({
    toFake: [
      "setInterval",
      "clearInterval",
      "setTimeout",
      "clearTimeout",
      "performance",
    ],
  })
  try {
    const { rerender, unmount } = render(
      <VimoReply>
        <VimoActivity startedAt={performance.now()} />
      </VimoReply>
    )
    expect(screen.getByRole("status")).toHaveTextContent(
      "Reading your message…· 0s"
    )

    act(() => vi.advanceTimersByTime(65_000))
    expect(screen.getByRole("status")).toHaveTextContent(
      "This is taking longer than usual…· 1m 5s"
    )

    rerender(<VimoReply durationMs={65_000}>Done</VimoReply>)
    expect(screen.queryByRole("status")).not.toBeInTheDocument()
    expect(screen.getByText("Responded in 1m 5s")).toBeVisible()
    unmount()
  } finally {
    vi.useRealTimers()
  }
})

it("ticks off finished lookups and names the current one", () => {
  const steps = ["Checking your events", "Checking your service hours"]
  const { rerender } = render(<VimoActivity steps={steps} />)
  expect(screen.getAllByRole("listitem")).toHaveLength(1)
  expect(screen.getByRole("listitem")).toHaveTextContent("Checking your events")
  expect(screen.getByRole("status")).toHaveTextContent(
    "Checking your service hours…"
  )

  rerender(<VimoActivity steps={steps} composing />)
  expect(screen.getAllByRole("listitem")).toHaveLength(2)
  expect(screen.getByRole("status")).toHaveTextContent(
    "Putting your answer together…"
  )
})
