import { render, screen, within } from "@testing-library/react"
import { describe, expect, it } from "vitest"
import { AssistantMarkdown } from "./assistant-markdown"

describe("assistant Markdown", () => {
  it("renders common Markdown and GFM using accessible elements", () => {
    render(
      <AssistantMarkdown
        content={
          "### What I can do\n\n- **Explain** the process\n- Review `code`\n\n| Provider | Status |\n| --- | --- |\n| Gemini | Ready |\n\n```js\nconst x = 1\n```\n\n[Documentation](https://example.org/docs)"
        }
      />
    )
    expect(
      screen.getByRole("heading", { name: "What I can do", level: 3 })
    ).toBeVisible()
    expect(screen.getByText("Explain").tagName).toBe("STRONG")
    expect(screen.getAllByRole("listitem")).toHaveLength(2)
    expect(within(screen.getByRole("table")).getByText("Gemini")).toBeVisible()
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
