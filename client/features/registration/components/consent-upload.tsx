"use client"

import { DocumentUpload } from "@/features/registration/components/document-upload"

type ConsentUploadProps = {
  file: File | null
  error?: string
  onChange: (file: File | null) => void
  required?: boolean
  disabled?: boolean
}

export function ConsentUpload(props: ConsentUploadProps) {
  return (
    <DocumentUpload id="consent" label="Consent form" required {...props} />
  )
}
