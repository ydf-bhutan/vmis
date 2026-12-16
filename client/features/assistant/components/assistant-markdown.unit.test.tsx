import { render, screen, within } from "@testing-library/react"
import { describe, expect, it } from "vitest"
import { AssistantMarkdown } from "./assistant-markdown"

describe("assistant Markdown", () => {
  it("renders common Markdown and GFM using accessible elements", () => {
    render(
      <AssistantMarkdown
        content={
          "### What I can do\n\n- **Explain** the process\n- Review `code`\n\n| Provider | **Status** |\n| --- | --- |\n| Gemini | Ready |\n\n```js\nconst x = 1\n```\n\n[Documentation](https://example.org/docs)"
        }
      />
    )
    expect(
      screen.getByRole("heading", { name: "What I can do", level: 3 })
    ).toBeVisible()
    expect(screen.getByText("Explain").tagName).toBe("STRONG")
    expect(screen.getAllByRole("listitem")).toHaveLength(2)
    expect(within(screen.getByRole("table")).getByText("Gemini")).toBeVisible()
    const status = screen.getByRole("cell", { name: "Ready" })
    expect(within(status).getByText("Status")).toHaveAttribute(
      "aria-hidden",
      "true"
    )
    expect(screen.getByText("const x = 1").closest("pre")).not.toBeNull()
    expect(screen.getByRole("link", { name: "Documentation" })).toHaveAttribute(
      "rel",
      "noopener noreferrer"
    )
  })

  it("does not execute raw HTML, unsafe links or load model-provided images", () => {
    const { container } = render(
      <AssistantMarkdown
        content={
          '<img src=x onerror="alert(1)">\n\n[bad](javascript:alert%281%29)\n\n![tracking image](https://example.org/track.png)\n\n<script>alert(1)</script>'
        }
      />
    )
    expect(container.querySelector("script, img")).toBeNull()
    expect(container.querySelector('a[href^="javascript:"]')).toBeNull()
    expect(screen.getByText("[Image: tracking image]")).toBeVisible()
  })

  it("shows guide links and older quoted dashboard paths as navigation buttons", () => {
    render(
      <AssistantMarkdown
        content={
          "[Create an event](/dashboard/events/new)\n\nOpen `/dashboard/volunteers?tab=shortlists`."
        }
      />
    )
    const event = screen.getByRole("button", { name: "Create an event" })
    expect(event).toHaveAttribute("href", "/dashboard/events/new")
    expect(event).toHaveAttribute("data-slot", "button")
    expect(event).not.toHaveAttribute("target")
    const shortlist = screen.getByRole("button", { name: "Open page" })
    expect(shortlist).toHaveAttribute(
      "href",
      "/dashboard/volunteers?tab=shortlists"
    )
    expect(shortlist).toHaveAttribute("data-slot", "button")
  })

  it("preserves fenced examples and leaves non-page paths as code", () => {
    render(
      <AssistantMarkdown
        content={
          "```\n/dashboard/events/new\n```\n\n`/dashboard/../api` `/api/v1/events` `//example.org/dashboard/events/new`"
        }
      />
    )
    expect(
      screen.getByText("/dashboard/events/new").closest("pre")
    ).not.toBeNull()
    expect(screen.getByText("/dashboard/../api").tagName).toBe("CODE")
    expect(screen.getByText("/api/v1/events").tagName).toBe("CODE")
    expect(screen.queryByRole("link")).toBeNull()
    expect(screen.queryByRole("button")).toBeNull()
  })

  it("updates partial streamed syntax as it becomes complete", () => {
    const { rerender } = render(
      <AssistantMarkdown content="Answer: **not finished" />
    )
    expect(screen.getByText("Answer: **not finished")).toBeVisible()
    rerender(<AssistantMarkdown content="Answer: **not finished**" />)
    expect(screen.getByText("not finished").tagName).toBe("STRONG")
  })

  it("preserves Markdown table alignment", () => {
    render(
      <AssistantMarkdown
        content={"| Center | Right |\n| :---: | ---: |\n| A | B |"}
      />
    )
    expect(screen.getByRole("columnheader", { name: "Center" })).toHaveClass(
      "text-center"
    )
    expect(screen.getByRole("cell", { name: "B" })).toHaveClass("text-right")
  })
})
