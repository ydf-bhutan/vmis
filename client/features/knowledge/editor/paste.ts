const MAX_SPAN = 50

/**
 * Markdown tables have no merged cells. As when Vimo reads a Word file, the text
 * of a merged cell is repeated, so every value keeps its row and column.
 */
export function splitMergedCells(html: string) {
  if (!/(col|row)span/i.test(html)) return html
  // A document made this way loads nothing and runs no scripts.
  const page = new DOMParser().parseFromString(html, "text/html")
  for (const table of page.querySelectorAll("table")) {
    const grid: HTMLTableCellElement[][] = []
    const rows = [...table.rows]
    for (const [y, row] of rows.entries()) {
      grid[y] ??= []
      let x = 0
      for (const cell of [...row.cells]) {
        while (grid[y][x]) x += 1
        const width = Math.min(cell.colSpan || 1, MAX_SPAN)
        const height = Math.min(
          cell.rowSpan || rows.length,
          MAX_SPAN,
          rows.length - y
        )
        cell.removeAttribute("colspan")
        cell.removeAttribute("rowspan")
        for (let down = 0; down < height; down += 1)
          for (let across = 0; across < width; across += 1)
            (grid[y + down] ??= [])[x + across] =
              down || across
                ? (cell.cloneNode(true) as HTMLTableCellElement)
                : cell
      }
    }
    rows.forEach((row, y) => row.replaceChildren(...grid[y]!.filter(Boolean)))
  }
  return page.body.innerHTML
}
