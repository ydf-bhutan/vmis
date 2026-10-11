"use client"

import { useRef, useState, type DragEvent } from "react"
import { FileText, Upload, X } from "lucide-react"
import { Button } from "@/components/ui/button"

export function AttachmentPicker({
  files,
  onChange,
  progress,
  disabled,
  maxSizeBytes = 10 * 1024 * 1024,
  mimeTypes = ["application/pdf", "image/jpeg", "image/png"],
}: {
  files: File[]
  onChange: (files: File[]) => void
  progress?: Record<string, number>
  disabled?: boolean
  maxSizeBytes?: number
  mimeTypes?: string[]
}) {
  const input = useRef<HTMLInputElement>(null)
  const [error, setError] = useState("")
  function add(incoming: FileList | File[]) {
    const next = Array.from(incoming)
    const allowed = new Set(mimeTypes)
    const invalid = next.find(
      (file) => !allowed.has(file.type) || file.size > maxSizeBytes
    )
    if (invalid) {
      setError(
        `Attachments must be PDF, JPG, JPEG, or PNG files no larger than ${Math.floor(maxSizeBytes / 1024 / 1024)} MB.`
      )
      return
    }
    setError("")
    const unique = [...files]
    for (const file of next)
      if (
        !unique.some(
          (item) => item.name === file.name && item.size === file.size
        )
      )
        unique.push(file)
    onChange(unique.slice(0, 20))
  }
  function drop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    if (!disabled) add(event.dataTransfer.files)
  }
  return (
    <div className="space-y-3">
      <div
        onDragOver={(event) => event.preventDefault()}
        onDrop={drop}
        className="flex min-h-36 flex-col items-center justify-center rounded-lg border border-dashed bg-card px-5 py-7 text-center"
      >
        <Upload className="mb-2 size-5" />
        <p className="text-sm">
          <span className="font-medium text-primary-button">Upload files</span>{" "}
          or drag and drop
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          PDF, JPG, or PNG up to {Math.floor(maxSizeBytes / 1024 / 1024)} MB
          each
        </p>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="mt-3"
          disabled={disabled}
          onClick={() => input.current?.click()}
        >
          Upload Files
        </Button>
        <input
          ref={input}
          className="sr-only"
          type="file"
          multiple
          accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
          onChange={(event) => event.target.files && add(event.target.files)}
        />
      </div>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {files.length > 0 && (
        <ul className="space-y-2">
          {files.map((file, index) => {
            const key = `${file.name}:${file.size}`
            return (
              <li
                key={key}
                className="flex items-center gap-3 rounded-lg border bg-card px-3 py-2 text-sm"
              >
                <FileText className="size-4 shrink-0" />
                <span className="min-w-0 flex-1 truncate">{file.name}</span>
                <span className="text-xs text-muted-foreground">
                  {(file.size / 1024).toFixed(0)} KB
                  {progress?.[key] != null ? ` · ${progress[key]}%` : ""}
                </span>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Remove ${file.name}`}
                  disabled={disabled}
                  onClick={() =>
                    onChange(files.filter((_, item) => item !== index))
                  }
                >
                  <X className="size-4" />
                </Button>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
