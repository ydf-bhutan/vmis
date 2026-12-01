import { act, render, screen } from "@testing-library/react"
import { expect, it, vi } from "vitest"
import { VimoReply, VimoThinking } from "./vimo-reply"

it("counts elapsed time while thinking and shows the final response duration", () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "performance"] })
  try {
    const { rerender, unmount } = render(
      <VimoReply>
        <VimoThinking startedAt={performance.now()} />
      </VimoReply>
    )
    expect(screen.getByRole("status")).toHaveTextContent("0s")

    act(() => vi.advanceTimersByTime(65_000))
    expect(screen.getByRole("status")).toHaveTextContent("1m 5s")

    rerender(<VimoReply durationMs={65_000}>Done</VimoReply>)
    expect(screen.queryByRole("status")).not.toBeInTheDocument()
    expect(screen.getByText("Responded in 1m 5s")).toBeVisible()
    unmount()
  } finally {
    vi.useRealTimers()
  }
})
