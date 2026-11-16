"use client"

import { useRef, useState } from "react"
import { FileText, Loader2, UploadCloud, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Card, CardContent } from "@/components/ui/card"
import {
  Field,
  FieldDescription,
  FieldError,
  FieldLabel,
} from "@/components/ui/field"
import { cn } from "@/lib/utils"

type DocumentUploadProps = {
  id: string
  label: string
  required?: boolean
  file: File | null
  error?: string
  onChange: (file: File | null) => void
  disabled?: boolean
  savedFileName?: string
  onRemoveSaved?: () => void
  helpText?: string
}

export function DocumentUpload({
  id,
  label,
  required = false,
  file,
  error,
  onChange,
  disabled = false,
  savedFileName,
  onRemoveSaved,
  helpText = "Your document will be uploaded privately when you submit the form.",
}: DocumentUploadProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const selectionId = useRef(0)
  const [dragging, setDragging] = useState(false)
  const [checking, setChecking] = useState(false)
  const [fileError, setFileError] = useState<string>()
  const message = fileError ?? error
  const describedBy =
    [message && `${id}-error`, helpText && `${id}-help`]
      .filter(Boolean)
      .join(" ") || undefined

  async function selectFile(files: FileList | null) {
    if (disabled) return
    const selectedFiles = Array.from(files ?? [])
    if (!selectedFiles.length) return
    const id = ++selectionId.current
    setFileError(undefined)
    setChecking(false)
    onChange(null)
    if (inputRef.current) inputRef.current.value = ""
    if (selectedFiles.length !== 1) {
      setFileError("Please select one document.")
      return
    }
    const selected = selectedFiles[0]
    if (
      !selected.name.toLowerCase().endsWith(".pdf") ||
      selected.size === 0 ||
      selected.size > 10 * 1024 * 1024
    ) {
      setFileError("Choose a PDF file no larger than 10 MB.")
      return
    }
    setChecking(true)
    try {
      const header = new TextDecoder().decode(
        await selected.slice(0, 5).arrayBuffer()
      )
      if (id !== selectionId.current) return
      if (header !== "%PDF-") {
        setFileError("This file does not appear to be a valid PDF.")
        return
      }
      onChange(selected)
    } catch {
      if (id === selectionId.current)
        setFileError("We could not read this file. Please select it again.")
    } finally {
      if (id === selectionId.current) setChecking(false)
    }
  }

  return (
    <Field
      data-field-name={
        id.includes("registration-certificate") ||
        id === "organizationSupporting"
          ? "registrationCertificate"
          : id
      }
      data-invalid={Boolean(message)}
    >
      <FieldLabel htmlFor={id}>
        {label} {required && <span aria-hidden="true">*</span>}
      </FieldLabel>
      <Card
        className={cn(
          "border border-dashed text-center transition-colors",
          dragging
            ? "border-primary-text bg-accent"
            : "border-input bg-muted/20",
          message && "border-destructive"
        )}
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault()
          setDragging(false)
          void selectFile(event.dataTransfer.files)
        }}
      >
        <CardContent>
          <UploadCloud
            aria-hidden="true"
            className="mx-auto mb-3 size-7 text-muted-foreground"
          />
          <p className="text-sm font-medium">Upload a file or drag and drop</p>
          <p className="mt-1 text-xs text-muted-foreground">
            One PDF, up to 10 MB
          </p>
          <Input
            ref={inputRef}
            id={id}
            type="file"
            tabIndex={-1}
            aria-required={required}
            accept="application/pdf,.pdf"
            aria-invalid={Boolean(message)}
            aria-describedby={describedBy}
            className="hidden"
            onChange={(event) => {
              void selectFile(event.target.files)
            }}
          />
          <Button
            id={`${id}-button`}
            type="button"
            aria-invalid={Boolean(message)}
            aria-describedby={describedBy}
            variant="outline"
            disabled={checking || disabled}
            onClick={() => inputRef.current?.click()}
            className="mt-4"
          >
            {checking ? (
              <>
                <Loader2 className="animate-spin" aria-hidden="true" /> Checking
                file…
              </>
            ) : (
              "Choose PDF"
            )}
          </Button>
        </CardContent>
      </Card>
      {(file || savedFileName) && (
        <div className="flex items-center gap-3 rounded-lg border bg-card px-3 py-2">
          <FileText
            aria-hidden="true"
            className="size-5 shrink-0 text-primary-text"
          />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm" title={file?.name ?? savedFileName}>
              {file?.name ?? savedFileName}
            </p>
            <p className="text-xs text-muted-foreground">
              {file
                ? `${(file.size / 1024 / 1024).toFixed(2)} MB · Ready to save`
                : "Saved privately with your draft"}
            </p>
          </div>
          <Button
            type="button"
            size="icon"
            variant="ghost"
            aria-label={`Remove ${label.toLowerCase()}`}
            disabled={disabled}
            onClick={() => {
              ++selectionId.current
              setChecking(false)
              setFileError(undefined)
              onChange(null)
              onRemoveSaved?.()
            }}
          >
            <X aria-hidden="true" />
          </Button>
        </div>
      )}
      {helpText && (
        <FieldDescription id={`${id}-help`}>{helpText}</FieldDescription>
      )}
      {message && <FieldError id={`${id}-error`}>{message}</FieldError>}
    </Field>
  )
}
