import { act, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { useEffect } from "react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

vi.hoisted(() => {
  process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY = "test-site-key"
})

import { useTurnstile, type GetTurnstileToken } from "./turnstile"

type Options = {
  action: string
  appearance: string
  callback: (token: string) => void
  "error-callback": (code?: string) => void
  "expired-callback": () => void
  "before-interactive-callback": () => void
}
let options: Options[]
let getToken: GetTurnstileToken
let renew: () => void
const remove = vi.fn()

function Harness({
  action = "login",
}: {
  action?: "login" | "signup" | "email_code"
}) {
  const turnstile = useTurnstile(action)
  useEffect(() => {
    getToken = turnstile.getToken
    renew = turnstile.renew
  }, [turnstile.getToken, turnstile.renew])
  return <div data-testid="widget">{turnstile.widget}</div>
}

beforeEach(() => {
  options = []
  remove.mockReset()
  vi.spyOn(console, "warn").mockImplementation(() => undefined)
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

  it("keeps the widget visible after an in-progress check succeeds", async () => {
    const view = render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    const container = view.getByTestId("widget").querySelector("div > div")!
    expect(options[0].appearance).toBe("always")
    expect(container).not.toHaveClass("hidden")
    let pending!: Promise<string | undefined>
    act(() => {
      pending = getToken("login")
    })
    await act(async () => options[0].callback("proof"))
    await expect(pending).resolves.toBe("proof")
    expect(remove).not.toHaveBeenCalled()
    expect(container).not.toHaveClass("hidden")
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

  it("accepts a check the visitor completes long after the page opened", async () => {
    const now = vi.spyOn(Date, "now").mockReturnValue(1_000)
    render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    now.mockReturnValue(1_800_000)
    await act(async () => options[0].callback("late"))
    await expect(getToken("login")).resolves.toBe("late")
    expect(options).toHaveLength(1)
  })

  it("uses the token Cloudflare issues after the first one expires", async () => {
    render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    await act(async () => options[0].callback("expired"))
    act(() => options[0]["expired-callback"]())
    await act(async () => options[0].callback("refreshed"))
    await expect(getToken("login")).resolves.toBe("refreshed")
    expect(options).toHaveLength(1)
  })

  it("survives a temporary error while a form is waiting", async () => {
    render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    let pending!: Promise<string | undefined>
    act(() => {
      pending = getToken("login")
    })
    act(() => options[0]["error-callback"]("300030"))
    await act(async () => options[0].callback("recovered"))
    await expect(pending).resolves.toBe("recovered")
    expect(options).toHaveLength(1)
  })

  it("offers another try after repeated background failures", async () => {
    render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    act(() => {
      for (let i = 0; i < 3; i++) options[0]["error-callback"]("300030")
    })
    expect(screen.getByRole("alert")).toHaveTextContent("300030")
    expect(remove).toHaveBeenCalledWith("widget-1")
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(screen.queryByRole("alert")).not.toBeInTheDocument()
    expect(options).toHaveLength(2)
  })

  it("stops at once for a setup error", async () => {
    render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    act(() => options[0]["error-callback"]("110200"))
    expect(screen.getByRole("alert")).toHaveTextContent("110200")
  })

  it("tells a waiting visitor to complete the check", async () => {
    render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    act(() => options[0]["before-interactive-callback"]())
    expect(screen.getByRole("status")).toBeEmptyDOMElement()
    let pending!: Promise<string | undefined>
    act(() => {
      pending = getToken("login")
    })
    expect(screen.getByRole("status")).toHaveTextContent("security check above")
    await act(async () => options[0].callback("proof"))
    await pending
    expect(screen.getByRole("status")).toBeEmptyDOMElement()
  })

  it("fills the widget's space while it loads, but not beside an error", async () => {
    render(<Harness />)
    expect(screen.getByText("Verifying...")).toBeVisible()
    await waitFor(() => expect(options).toHaveLength(1))
    act(() => options[0]["error-callback"]("110200"))
    expect(screen.queryByText("Verifying...")).toBeNull()
  })

  it("explains a slow check while a form is waiting", async () => {
    render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    vi.useFakeTimers()
    try {
      let pending!: Promise<string | undefined>
      act(() => {
        pending = getToken("login")
      })
      expect(screen.getByRole("status")).toBeEmptyDOMElement()
      act(() => vi.advanceTimersByTime(8_000))
      expect(screen.getByRole("status")).toHaveTextContent("Still waiting")
      await act(async () => options[0].callback("proof"))
      await expect(pending).resolves.toBe("proof")
      expect(screen.getByRole("status")).toBeEmptyDOMElement()
    } finally {
      vi.useRealTimers()
    }
  })

  it("prepares a new token only when the last one was used", async () => {
    render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    await act(async () => options[0].callback("first"))
    act(() => renew())
    expect(options).toHaveLength(1)
    await act(async () => void (await getToken("login")))
    act(() => renew())
    expect(options).toHaveLength(2)
    await act(async () => options[1].callback("second"))
    await expect(getToken("login")).resolves.toBe("second")
    expect(options).toHaveLength(2)
  })

  it("can load the script again after a failed download", async () => {
    const api = (window as Window & { turnstile?: unknown }).turnstile
    Object.assign(window, { turnstile: undefined })
    render(<Harness />)
    const script = () =>
      document.head.querySelector('script[src*="challenges.cloudflare.com"]')
    await act(async () => void fireEvent.error(script()!))
    expect(await screen.findByRole("alert")).toHaveTextContent("could not load")
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    Object.assign(window, { turnstile: api })
    await act(async () => void fireEvent.load(script()!))
    await waitFor(() => expect(options).toHaveLength(1))
  })

  it("cancels a waiting form when it unmounts", async () => {
    const view = render(<Harness />)
    await waitFor(() => expect(options).toHaveLength(1))
    let pending!: Promise<string | undefined>
    act(() => {
      pending = getToken("login")
    })
    view.unmount()
    await expect(pending).rejects.toThrow("security check")
    expect(remove).toHaveBeenCalledWith("widget-1")
  })
})
