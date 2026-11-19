"use client"

import { useRef, useState, type DragEvent } from "react"
import { FileText, Upload, X } from "lucide-react"

import { Button } from "@/components/ui/button"

export function FileUploadPicker({
  files,
  onChange,
  progress,
  disabled,
  maxSizeBytes = 10 * 1024 * 1024,
  maxFiles = 20,
  mimeTypes,
  accept,
  typeDescription,
}: {
  files: File[]
  onChange: (files: File[]) => void
  progress?: Record<string, number>
  disabled?: boolean
  maxSizeBytes?: number
  maxFiles?: number
  mimeTypes: string[]
  accept: string
  typeDescription: string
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
        `Attachments must be ${typeDescription} files no larger than ${Math.floor(maxSizeBytes / 1024 / 1024)} MB each.`
      )
      return
    }
    setError("")
    const unique = [...files]
    for (const file of next) {
      if (
        !unique.some(
          (item) => item.name === file.name && item.size === file.size
        )
      ) {
        unique.push(file)
      }
    }
    if (unique.length > maxFiles) {
      setError(`Choose no more than ${maxFiles} files.`)
      return
    }
    onChange(unique)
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
          {typeDescription} up to {Math.floor(maxSizeBytes / 1024 / 1024)} MB
          each; up to {maxFiles} files
        </p>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="mt-3"
          disabled={disabled || files.length >= maxFiles}
          onClick={() => input.current?.click()}
        >
          Upload Files
        </Button>
        <input
          ref={input}
          className="sr-only"
          type="file"
          multiple
          accept={accept}
          disabled={disabled || files.length >= maxFiles}
          onChange={(event) => {
            if (event.target.files) add(event.target.files)
            event.currentTarget.value = ""
          }}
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
