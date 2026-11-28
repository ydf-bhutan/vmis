"use client"

import { useEffect, useRef, useState } from "react"
import { ImageIcon, Upload, X } from "lucide-react"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { artworkError, safeArtworkUrl } from "../api/artwork-upload"
import { useBadgeArtwork } from "../hooks/use-badges"

export function ArtworkInput({
  ruleId,
  fileId,
  selected,
  maxBytes,
  disabled,
  canUpload,
  onSelect,
  onRemove,
}: {
  ruleId?: string
  fileId: string | null
  selected: File | null
  maxBytes: number
  disabled: boolean
  canUpload: boolean
  onSelect: (file: File) => void
  onRemove: () => void
}) {
  const input = useRef<HTMLInputElement>(null)
  const [error, setError] = useState("")
  const [preview, setPreview] = useState<string>()
  const existing = useBadgeArtwork(ruleId ?? "", fileId)
  useEffect(() => {
    return () => {
      if (preview) URL.revokeObjectURL(preview)
    }
  }, [preview])
  const validatedUrl = existing.data?.download_url
  let serverUrl: string | undefined
  if (validatedUrl) {
    try {
      serverUrl = safeArtworkUrl(validatedUrl)
    } catch {
      serverUrl = undefined
    }
  }
  function select(files: FileList | null) {
    if (disabled || !canUpload || !files?.length) return
    if (files.length !== 1) {
      setError("Select one artwork file.")
      return
    }
    const file = files[0],
      message = artworkError(file, maxBytes)
    setError(message ?? "")
    if (!message) {
      setPreview(
        file.type === "image/png" ? URL.createObjectURL(file) : undefined
      )
      onSelect(file)
    }
    if (input.current) input.current.value = ""
  }
  return (
    <div className="space-y-2">
      <Label htmlFor="badge-artwork">Badge Artwork or Icon</Label>
      <div
        className="rounded-lg border border-dashed bg-card p-5 text-center sm:p-7"
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault()
          select(event.dataTransfer.files)
        }}
      >
        {selected || fileId ? (
          <div className="mb-4 flex min-w-0 items-center justify-center gap-3">
            <Avatar className="size-16 rounded-lg">
              <AvatarImage
                src={
                  selected
                    ? selected.type === "image/png"
                      ? preview
                      : undefined
                    : serverUrl
                }
                alt="Badge artwork"
                className="object-contain"
              />
              <AvatarFallback className="rounded-lg">
                <ImageIcon className="size-6" />
              </AvatarFallback>
            </Avatar>
            <span className="min-w-0 truncate text-sm">
              {selected?.name ?? "Current artwork"}
            </span>
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label="Remove artwork"
              disabled={disabled}
              onClick={() => {
                onRemove()
                setPreview(undefined)
                setError("")
              }}
            >
              <X className="size-4" />
            </Button>
          </div>
        ) : (
          <Upload className="mx-auto mb-3 size-6 text-muted-foreground" />
        )}
        <p className="text-sm">
          <span className="font-medium text-primary">Upload Icon</span> or drag
          and drop
        </p>
        <p
          id="badge-artwork-help"
          className="mt-1 text-xs text-muted-foreground"
        >
          SVG/PNG, up to {Math.floor(maxBytes / 1024 / 1024)} MB. Artwork is
          optional.
        </p>
        <Input
          ref={input}
          id="badge-artwork"
          type="file"
          accept="image/png,image/svg+xml,.png,.svg"
          className="hidden"
          tabIndex={-1}
          disabled={disabled || !canUpload}
          aria-describedby="badge-artwork-help"
          onChange={(event) => select(event.target.files)}
        />
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="mt-4"
          disabled={disabled || !canUpload}
          onClick={() => input.current?.click()}
        >
          {selected || fileId ? "Replace Icon" : "Upload Icon"}
        </Button>
        {!canUpload && (
          <p className="mt-2 text-xs text-muted-foreground">
            File upload permission is required to add artwork.
          </p>
        )}
        {error && (
          <p role="alert" className="mt-2 text-sm text-destructive">
            {error}
          </p>
        )}
        {existing.isError && !selected && fileId && (
          <p className="mt-2 text-xs text-muted-foreground">
            The saved artwork preview could not be loaded.
          </p>
        )}
      </div>
    </div>
  )
}
