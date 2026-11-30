import { act, render, waitFor } from "@testing-library/react"
import { useEffect } from "react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

vi.hoisted(() => {
  process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY = "test-site-key"
})
vi.mock("next/script", () => ({
  default: function MockScript({ onReady }: { onReady: () => void }) {
    useEffect(() => onReady(), [onReady])
    return null
  },
}))

import { useTurnstile, type GetTurnstileToken } from "./turnstile"

type Options = {
  action: string
  callback: (token: string) => void
  "error-callback": () => void
  "before-interactive-callback": () => void
  "after-interactive-callback": () => void
}
let options: Options[]
let getToken: GetTurnstileToken
const remove = vi.fn()

function Harness({
  action = "login",
}: {
  action?: "login" | "signup" | "email_code"
}) {
  const turnstile = useTurnstile(action)
  useEffect(() => {
    getToken = turnstile.getToken
  }, [turnstile.getToken])
  return <div data-testid="widget">{turnstile.widget}</div>
}

beforeEach(() => {
  options = []
  remove.mockReset()
  Object.assign(window, {
    turnstile: {
      render: (_target: HTMLElement, config: Options) => {
        options.push(config)
        return `widget-${options.length}`
      },
      remove,
    },
  })
})
afterEach(() => vi.restoreAllMocks())

describe("background Turnstile checks", () => {
  it.each(["login", "signup", "email_code"] as const)(
    "prepares and consumes a %s token only once",
    async (action) => {
      render(<Harness action={action} />)
      await waitFor(() => expect(options).toHaveLength(1))
      expect(options[0].action).toBe(action)
      await act(async () => options[0].callback("prepared"))
      await expect(getToken(action)).resolves.toBe("prepared")
      let next!: Promise<string | undefined>
      act(() => {
        next = getToken(action)
      })
      expect(options).toHaveLength(2)
      await act(async () => options[1].callback("fresh"))
      await expect(next).resolves.toBe("fresh")
    }
  )

  it("waits for an in-progress check and only shows interactive challenges", async () => {
    const view = render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    const container = view.getByTestId("widget").querySelector("div")!
    expect(container).toHaveClass("hidden")
    let pending!: Promise<string | undefined>
    act(() => {
      pending = getToken("login")
    })
    act(() => options[0]["before-interactive-callback"]())
    expect(container).not.toHaveClass("hidden")
    act(() => options[0]["after-interactive-callback"]())
    expect(container).toHaveClass("hidden")
    await act(async () => options[0].callback("proof"))
    await expect(pending).resolves.toBe("proof")
  })

  it("replaces an old token or a token for another action", async () => {
    const now = vi.spyOn(Date, "now").mockReturnValue(1_000)
    render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    await act(async () => options[0].callback("old"))
    now.mockReturnValue(241_000)
    let pending!: Promise<string | undefined>
    await act(async () => {
      pending = getToken("login")
      await Promise.resolve()
    })
    expect(options).toHaveLength(2)
    await act(async () => options[1].callback("new"))
    await expect(pending).resolves.toBe("new")
    act(() => {
      pending = getToken("verification_session")
    })
    expect(options[2].action).toBe("verification_session")
    await act(async () => options[2].callback("different"))
    await expect(pending).resolves.toBe("different")
  })

  it("discards an in-progress check when another action is requested", async () => {
    render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    let pending!: Promise<string | undefined>
    await act(async () => {
      pending = getToken("verification_session")
      await Promise.resolve()
    })
    await waitFor(() => expect(options).toHaveLength(2))
    expect(remove).toHaveBeenCalledWith("widget-1")
    expect(options[1].action).toBe("verification_session")
    await act(async () => options[1].callback("verification-proof"))
    await expect(pending).resolves.toBe("verification-proof")
  })

  it("retries a failed background check on submission and cancels on unmount", async () => {
    const view = render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    await act(async () => options[0]["error-callback"]())
    let pending!: Promise<string | undefined>
    act(() => {
      pending = getToken("login")
    })
    expect(options).toHaveLength(2)
    view.unmount()
    await expect(pending).rejects.toThrow("security check")
    expect(remove).toHaveBeenCalledWith("widget-2")
  })
})
