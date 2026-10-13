"use client"

import { FileUploadPicker } from "@/components/file-upload-picker"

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
  return (
    <FileUploadPicker
      files={files}
      onChange={onChange}
      progress={progress}
      disabled={disabled}
      maxSizeBytes={maxSizeBytes}
      mimeTypes={mimeTypes}
      accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
      typeDescription="PDF, JPG, or PNG"
    />
  )
}
