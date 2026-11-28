"use client"

import { useState } from "react"
import { Download } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

type Format = "csv" | "xlsx"

export function FeedbackExportMenu({
  download,
  filename,
  disabled,
}: {
  download: (format: Format) => Promise<Blob>
  filename: (format: Format) => string
  disabled?: boolean
}) {
  const [exporting, setExporting] = useState(false)

  async function exportFeedback(format: Format) {
    setExporting(true)
    try {
      const blob = await download(format)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement("a")
      anchor.href = url
      anchor.download = filename(format)
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      toast.success("Feedback export downloaded.")
    } catch (error) {
      toast.error(
        error instanceof Error ? error.message : "Feedback export failed."
      )
    } finally {
      setExporting(false)
    }
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            type="button"
            variant="outline"
            className="bg-white"
            disabled={disabled || exporting}
          />
        }
      >
        <Download aria-hidden="true" /> {exporting ? "Exporting..." : "Export"}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem onClick={() => void exportFeedback("csv")}>
          Export as CSV
        </DropdownMenuItem>
        <DropdownMenuItem onClick={() => void exportFeedback("xlsx")}>
          Export as XLSX
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
