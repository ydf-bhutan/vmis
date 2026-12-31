import { describe, expect, it } from "vitest"
import { fileSize, fileType, titleFromFile } from "./files"
import { pagesLabel, problemOf, warningText } from "./wording"

const file = (name: string, type = "") => new File(["text"], name, { type })

describe("knowledge files", () => {
  it("knows Markdown and text files the browser does not recognize", () => {
    expect(fileType(file("Guide.MD"))).toBe("text/markdown")
    expect(fileType(file("notes.txt", "text/plain"))).toBe("text/markdown")
    expect(fileType(file("picture.png", "image/png"))).toBe("image/png")
    expect(fileType(file("unknown"))).toBe("")
  })

  it("suggests a readable title and size", () => {
    expect(titleFromFile(file("field_guide-2027 v1.2.docx"))).toBe(
      "field guide 2027 v1.2"
    )
    expect(fileSize(300)).toBe("1 KB")
    expect(fileSize(3 * 1024 * 1024)).toBe("3.0 MB")
  })
})

describe("knowledge wording", () => {
  it("names pages, and shortens long lists of them", () => {
    expect(pagesLabel(null, null)).toBe("")
    expect(pagesLabel(2, 2)).toBe("Page 2")
    expect(pagesLabel(2, 5)).toBe("Pages 2 to 5")
    const pages = Array.from({ length: 10 }, (_, index) => index + 1)
    expect(warningText({ code: "NEW_CODE", pages })).toMatch(
      /^Pages 1, 2, 3, 4, 5, 6, 7, 8 and 2 more: Some content/
    )
  })

  it("still helps when the server sends an unknown failure", () => {
    expect(problemOf("SOMETHING_NEW")).toMatchObject({ retry: true })
  })
})
