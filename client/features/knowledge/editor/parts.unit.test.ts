import { describe, expect, it } from "vitest"
import { linkAddress } from "./editor-toolbar"
import { findSection, joinText, partTitle, splitText } from "./parts"
import { splitMergedCells } from "./paste"

const chapter = (number: number) =>
  `<!-- page ${number} -->\n\n# Chapter ${number}\n\n${"Some words. ".repeat(40).trim()}\n\n\`\`\`\n# not a heading\n\n\`\`\`\n\n## Part \\[${number}\\]\n\n- one\n- two\n\n\n`

describe("long text in parts", () => {
  const text = [1, 2, 3, 4, 5].map(chapter).join("")

  it("puts the same text together again, cut before pages and headings", () => {
    for (const max of [300, 700, 1300, 5000]) {
      const parts = splitText(text, max)
      expect(joinText(parts)).toBe(text)
      if (max === 5000) expect(parts).toHaveLength(1)
      // Without a heading that fits, it cuts between paragraphs.
      if (max > 300)
        for (const part of parts.slice(1))
          expect(part.text).toMatch(/^(<!-- page|#)/)
    }
    expect(splitText(text, 700).map(partTitle)).toEqual([
      "Chapter 1",
      "Chapter 2",
      "Chapter 3",
      "Chapter 4",
      "Chapter 5",
    ])
  })

  it("keeps one enormous block whole, and parts apart when one is emptied", () => {
    const row = `| ${"x".repeat(50)} |\n`
    expect(splitText(row.repeat(20), 100)).toHaveLength(1)
    const parts = splitText("# A\n# B", 5)
    expect(parts).toHaveLength(2)
    expect(joinText([{ text: "", gap: "" }, parts[1]!])).toBe("\n\n# B")
  })

  it("finds the section someone wants to correct", () => {
    const parts = splitText(text, 700)
    expect(findSection(parts, ["Chapter 3"])).toEqual({ part: 2, heading: 0 })
    expect(findSection(parts, ["Chapter 4", "Part [4]"])).toEqual({
      part: 3,
      heading: 1,
    })
    expect(findSection(parts, [])).toEqual({ part: 0, heading: -1 })
    expect(findSection(parts, ["Part [4]"])).toBeNull()
  })

  it("stays quick with a million characters", () => {
    const long = Array.from({ length: 1500 }, (_, index) =>
      chapter(index)
    ).join("")
    const started = performance.now()
    const parts = splitText(long)
    expect(joinText(parts)).toBe(long)
    expect(findSection(parts, ["Chapter 1499"])).not.toBeNull()
    expect(performance.now() - started).toBeLessThan(2000)
  })
})

describe("pasting and links", () => {
  it("repeats merged cells so values keep their row and column", () => {
    const html = splitMergedCells(
      "<table><tr><td rowspan=2>A</td><td colspan=2>B</td></tr><tr><td>C</td><td>D</td></tr></table>"
    )
    const page = new DOMParser().parseFromString(html, "text/html")
    expect(
      [...page.querySelectorAll("tr")].map((row) =>
        [...row.cells].map((cell) => cell.textContent)
      )
    ).toEqual([
      ["A", "B", "B"],
      ["A", "C", "D"],
    ])
    expect(html).not.toMatch(/span/)
  })

  it("accepts web and email addresses only", () => {
    expect(linkAddress(" ydf.test/forms ")).toBe("https://ydf.test/forms")
    expect(linkAddress("office@ydf.test")).toBe("mailto:office@ydf.test")
    expect(linkAddress("http://ydf.test")).toBe("http://ydf.test")
    for (const value of ["javascript:alert(1)", "data:text/html,x", "", "a b"])
      expect(linkAddress(value)).toBeNull()
  })
})
