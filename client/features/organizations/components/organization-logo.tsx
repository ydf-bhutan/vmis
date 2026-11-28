"use client"
import { useId, useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Building2 } from "lucide-react"
import { Avatar, AvatarImage, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"
import { logoFileError, uploadOrganizationLogo } from "../lib/logo"
import { cn } from "@/lib/utils"

export function OrganizationLogo({
  fileId,
  path,
  className,
  decorative = false,
}: {
  fileId?: string | null
  path?: string
  className?: string
  decorative?: boolean
}) {
  const auth = useCurrentUser()
  const query = useQuery({
    queryKey: ["organization-logo", auth.data?.id, path, fileId],
    queryFn: async ({ signal }) =>
      (
        await authenticatedApiRequest<
          ApiResponse<{ download_url: string; expires_at?: string }>
        >(path ?? `/api/v1/files/${fileId}/download-url`, {
          signal,
          method: path ? "GET" : "POST",
        })
      ).data,
    enabled: Boolean(fileId && auth.data?.id),
    retry: false,
    staleTime: 30_000,
    refetchInterval: (query) =>
      query.state.data?.expires_at
        ? Math.max(
            5_000,
            Date.parse(query.state.data.expires_at) - Date.now() - 30_000
          )
        : false,
  })
  let src: string | undefined
  try {
    const url = new URL(query.data?.download_url ?? "")
    if (
      !url.username &&
      !url.password &&
      (url.protocol === "https:" ||
        (process.env.NODE_ENV === "development" && url.protocol === "http:"))
    )
      src = url.toString()
  } catch {}
  return (
    <Avatar
      className={cn("size-16 rounded-lg after:rounded-lg", className)}
      aria-hidden={decorative || undefined}
    >
      <AvatarImage
        src={src}
        alt={decorative ? "" : "Organization / Institution logo"}
        className="rounded-lg object-contain"
        referrerPolicy="no-referrer"
      />
      <AvatarFallback className="rounded-lg">
        <Building2 aria-hidden="true" />
      </AvatarFallback>
    </Avatar>
  )
}

export function OrganizationLogoUpload({
  value,
  onChange,
  disabled,
  onBusyChange,
  path,
}: {
  value?: string | null
  onChange: (id: string) => void
  disabled?: boolean
  onBusyChange?: (busy: boolean) => void
  path?: string
}) {
  const id = useId(),
    lock = useRef(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("")
  return (
    <div className="space-y-3">
      <Label htmlFor={id}>Organization / Institution logo (optional)</Label>
      <div className="flex flex-wrap items-start gap-4">
        <OrganizationLogo fileId={value} path={path} />
        <div className="min-w-0 flex-1 space-y-2">
          <Input
            ref={inputRef}
            className="sr-only"
            id={id}
            type="file"
            accept="image/png,image/jpeg,.png,.jpg,.jpeg"
            disabled={disabled || busy}
            aria-describedby={`${id}-help${error ? ` ${id}-error` : ""}`}
            onChange={async (event) => {
              const file = event.target.files?.[0]
              event.target.value = ""
              if (!file || lock.current) return
              const invalid = logoFileError(file)
              setError(invalid ?? "")
              if (invalid) return
              lock.current = true
              setBusy(true)
              onBusyChange?.(true)
              try {
                onChange(await uploadOrganizationLogo(file))
              } catch (cause) {
                setError(
                  cause instanceof Error
                    ? cause.message
                    : "Logo upload failed. Try again."
                )
              } finally {
                lock.current = false
                setBusy(false)
                onBusyChange?.(false)
              }
            }}
          />
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={disabled || busy}
            onClick={() => inputRef.current?.click()}
          >
            {value ? "Replace logo" : "Choose logo"}
          </Button>
          <p id={`${id}-help`} className="text-xs text-muted-foreground">
            Static JPEG or PNG, up to 2 MB and 2048 × 2048 pixels. Your logo
            stays private until the organization is approved.
          </p>
          {busy && (
            <p role="status" className="text-sm">
              Uploading and verifying logo…
            </p>
          )}
          {error && (
            <p
              id={`${id}-error`}
              role="alert"
              className="text-sm text-destructive"
            >
              {error}
            </p>
          )}
          {value && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={disabled || busy}
              onClick={() => onChange("")}
            >
              Remove logo
            </Button>
          )}
        </div>
      </div>
    </div>
  )
}
