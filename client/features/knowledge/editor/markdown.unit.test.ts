import { describe, expect, it } from "vitest"
import { fromMarkdown, isFaithful, toMarkdown } from "./markdown"

const through = (text: string) => toMarkdown(fromMarkdown(text))

describe("Knowledge Base text in the editor", () => {
  it.each([
    ["headings and lines", "# Loans\n\nFirst line\nSecond line\n\n## Tools"],
    ["lists", "- one\n- two\n  - inner\n\n3. three\n4. four"],
    [
      "tables",
      "| Item | Nu. |\n| --- | --- |\n| Rope \\| cord | 250 |\n|  | 3 |",
    ],
    ["pages", "<!-- page 2 -->\n\n# A\n\n<!-- pages 3-5 -->\n\nText."],
    ["marks", "**Due** on *Friday*, see [the form](https://ydf.test/a_b)."],
    ["code in bold text and links", "**How `for` works** and [`a|b`](x.md)"],
    ["plain addresses", "Write to office@ydf.test or https://ydf.test/a_b."],
    [
      "numbered headings and cells",
      "## 1. Travel\n\n| 2. Stay | 3) Food |\n| --- | --- |\n| 1. a | b |",
    ],
    ["escaped underlines", "Total\n\\=\n\\-"],
    ["code", "```sh\n# not a heading\n```"],
  ])("keeps %s exactly", (_name, text) => {
    expect(through(text)).toBe(text)
    expect(isFaithful(text)).toBe(true)
  })

  it.each([
    ["numbers that are not counted up", "1. one\n\n4. four\n\n2. two", "4"],
    ["numbers in brackets", "1) one\n2) two", "2"],
    ["a zero before a number", "01. one\n02. two", "01"],
    ["a year at the start of a line", "2026. was dry", "2026"],
  ])("does not count again: %s", (_name, text, number) => {
    const written = through(text)
    expect(written).toContain(number)
    expect(written.replaceAll("\\", "")).toBe(text)
    expect(through(written)).toBe(written)
    expect(isFaithful(text)).toBe(true)
  })

  it("keeps signs that only look like Markdown", () => {
    for (const text of [
      "5 * 3 * 2, a_b_c and [2]",
      "~5,000 to ~6,000 people",
      "Name ______ Date ______",
      "Fewer than <10 or >3 and <b>not bold</b> &amp; &nbsp;",
      "Path C:\\temp\\\nnext line",
      "a | b\n--- | --- | ---",
      "www.ydf.test and <https://ydf.test>",
    ]) {
      expect(isFaithful(text), text).toBe(true)
      expect(fromMarkdown(text).textContent.replace(/\s/g, "")).toBe(
        text.replace(/\n/g, "").replace(/\s/g, "")
      )
    }
  })

  it("asks for Markdown when the editor would lose something", () => {
    for (const text of [
      "| a | b |\n| --- | --- |\n| 1 | 2 | lost |",
      "Text with a <!-- private note -->.",
      "---\ntitle: hidden\n---\n\nText",
    ])
      expect(isFaithful(text), text).toBe(false)
  })

  it("never turns a link into something that runs", () => {
    const text = "[open](javascript:alert(1)) <img src=x onerror=alert(1)>"
    const links: unknown[] = []
    fromMarkdown(text).descendants((node) => {
      links.push(...node.marks)
    })
    expect(links).toEqual([])
    expect(fromMarkdown(text).textContent).toBe(text)
  })
})
