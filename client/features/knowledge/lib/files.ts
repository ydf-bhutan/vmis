const types: Record<string, string> = {
  pdf: "application/pdf",
  docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  md: "text/markdown",
  markdown: "text/markdown",
  txt: "text/markdown",
}

export const acceptedFiles = Object.keys(types)
  .map((extension) => `.${extension}`)
  .join(",")

/** Browsers often report no type for Markdown, so the name decides. */
export function fileType(file: File) {
  const extension = file.name.split(".").at(-1)?.toLowerCase() ?? ""
  return types[extension] ?? file.type
}

/** "Field guide 2027.docx" becomes a first suggestion for the title. */
export function titleFromFile(file: File) {
  return file.name
    .replace(/\.[^.]+$/, "")
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 200)
}

export function fileSize(bytes: number) {
  return bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / 1024 / 1024).toFixed(1)} MB`
}
