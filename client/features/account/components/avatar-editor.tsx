"use client"

import { useEffect, useId, useRef, useState } from "react"
import { useMutation } from "@tanstack/react-query"
import { Camera, Loader2, Trash2 } from "lucide-react"
import { toast } from "sonner"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Progress } from "@/components/ui/progress"
import {
  AlertDialog,
  AlertDialogPortal,
  AlertDialogBackdrop,
  AlertDialogPopup,
  AlertDialogTitle,
  AlertDialogDescription,
} from "@/components/ui/alert-dialog"
import { RecordPage } from "@/features/management/components/record-page"
import { managementError } from "@/features/management/lib/workflow"
import { UserAvatar } from "@/features/users/components/user-avatar"
import {
  userDisplayName,
  userInitials,
} from "@/features/users/lib/user-identity"
import { ApiError } from "@/lib/api/http"
import {
  avatarFileError,
  uploadMyAvatar,
  type AvatarUploadProgress,
  setMyAvatar,
  removeMyAvatar,
} from "../api/account-api"
import { useRefreshAccount } from "../hooks/use-account"
import type { AccountSettings } from "../types/account"

type PhotoProgress = AvatarUploadProgress | { stage: "saving"; percent: null }

/**
 * One bar for the whole save: each stage owns a slice, so the bar only moves
 * forward instead of switching between a guess and the upload percentage.
 */
function overallPercent(progress: PhotoProgress) {
  switch (progress.stage) {
    case "preparing":
      return 5
    case "uploading":
      return 5 + Math.round((progress.percent ?? 0) * 0.8)
    case "verifying":
      return 90
    case "saving":
      return 96
  }
}

export function AvatarEditor({
  data,
  onClose,
}: {
  data: Pick<AccountSettings, "account">
  onClose: () => void
}) {
  const id = useId(),
    lock = useRef(false)
  const uploaded = useRef<{ file: File; id: string } | null>(null)
  const [selection, setSelection] = useState<{
    file: File
    url: string
  } | null>(null)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [uploadProgress, setUploadProgress] = useState<PhotoProgress | null>(
    null
  )
  const [confirm, setConfirm] = useState<"discard" | "remove" | null>(null)
  const refresh = useRefreshAccount()
  const name = userDisplayName(data.account)
  useEffect(
    () => () => {
      if (selection) URL.revokeObjectURL(selection.url)
    },
    [selection]
  )
  useEffect(() => {
    if (!selection) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener("beforeunload", warn)
    return () => window.removeEventListener("beforeunload", warn)
  }, [selection])
  const mutation = useMutation({
    mutationFn: async (action: "save" | "remove") => {
      if (action === "remove") return removeMyAvatar()
      if (!selection) throw new Error("Choose a photo first.")
      const fileId =
        uploaded.current?.file === selection.file
          ? uploaded.current.id
          : await uploadMyAvatar(selection.file, setUploadProgress)
      uploaded.current = { file: selection.file, id: fileId }
      setUploadProgress({ stage: "saving", percent: null })
      try {
        return await setMyAvatar(fileId)
      } catch (cause) {
        if (cause instanceof ApiError && [404, 409].includes(cause.status))
          uploaded.current = null
        throw cause
      }
    },
  })
  async function save(action: "save" | "remove") {
    if (lock.current || mutation.isPending) return
    lock.current = true
    setBusy(true)
    setUploadProgress(
      action === "save" ? { stage: "preparing", percent: null } : null
    )
    setError("")
    try {
      await mutation.mutateAsync(action)
      await refresh()
      toast.success(
        action === "save"
          ? "Your profile photo has been updated."
          : "Your profile photo has been removed."
      )
      onClose()
    } catch (cause) {
      setError(managementError(cause))
      setConfirm(null)
    } finally {
      lock.current = false
      setBusy(false)
      setUploadProgress(null)
    }
  }
  function close() {
    if (mutation.isPending || lock.current) return
    if (selection) setConfirm("discard")
    else onClose()
  }
  return (
    <>
      <RecordPage
        title="Profile photo"
        description="Add a photo so your account is easier to recognize."
        onClose={close}
        pending={busy}
      >
        <form
          className="space-y-6"
          onSubmit={(event) => {
            event.preventDefault()
            void save("save")
          }}
        >
          <div className="flex flex-col gap-6 sm:flex-row sm:items-center">
            {selection ? (
              <Avatar className="size-28 shrink-0">
                <AvatarImage
                  src={selection.url}
                  alt="Selected photo preview"
                  className="object-cover"
                />
                <AvatarFallback>{userInitials(name)}</AvatarFallback>
              </Avatar>
            ) : (
              <UserAvatar
                user={data.account}
                className="size-28 shrink-0"
                fallbackClassName="text-3xl"
              />
            )}
            <div className="min-w-0 flex-1 space-y-3">
              <Label htmlFor={id}>Choose image</Label>
              <Input
                id={id}
                type="file"
                accept="image/jpeg,image/png,.jpg,.jpeg,.png"
                disabled={busy}
                aria-describedby={`${id}-help`}
                onChange={(event) => {
                  const file = event.target.files?.[0]
                  if (!file) return
                  const problem = avatarFileError(file)
                  if (problem) {
                    setError(problem)
                    event.target.value = ""
                    return
                  }
                  uploaded.current = null
                  setSelection({ file, url: URL.createObjectURL(file) })
                  setError("")
                }}
              />
              <p id={`${id}-help`} className="text-sm text-muted-foreground">
                JPEG or PNG, up to 5 MB and 4096 × 4096 pixels. Your photo
                displays as a circle; square images work best.
              </p>
              {selection && (
                <p className="text-sm break-words">
                  Selected: {selection.file.name}
                </p>
              )}
            </div>
          </div>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          {busy && uploadProgress && (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <span role="status" aria-live="polite">
                  {uploadProgress.stage === "preparing"
                    ? "Preparing photo…"
                    : uploadProgress.stage === "uploading"
                      ? "Uploading photo"
                      : uploadProgress.stage === "verifying"
                        ? "Checking photo…"
                        : "Saving photo to your profile…"}
                </span>
                {uploadProgress.stage === "uploading" &&
                  uploadProgress.percent !== null && (
                    <span>{uploadProgress.percent}%</span>
                  )}
              </div>
              <Progress
                aria-label="Profile photo upload progress"
                aria-valuetext={
                  uploadProgress.stage === "uploading" &&
                  uploadProgress.percent !== null
                    ? `${uploadProgress.percent}% uploaded`
                    : undefined
                }
                value={overallPercent(uploadProgress)}
              />
            </div>
          )}
          <div className="flex flex-wrap justify-between gap-3 border-t pt-5">
            {data.account.avatar_file_id ? (
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => setConfirm("remove")}
              >
                <Trash2 /> Remove photo
              </Button>
            ) : (
              <span />
            )}
            <div className="flex gap-3">
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={close}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={!selection || busy}>
                {busy ? <Loader2 className="animate-spin" /> : <Camera />}
                {busy ? "Saving photo…" : "Save photo"}
              </Button>
            </div>
          </div>
        </form>
      </RecordPage>
      <AlertDialog
        open={confirm !== null}
        onOpenChange={(open) => {
          if (!open && !busy) setConfirm(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              {confirm === "remove"
                ? "Remove your profile photo?"
                : "Discard the selected photo?"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {confirm === "remove"
                ? "Your account will show your initials. You can upload another photo later."
                : "This photo has not been saved to your profile."}
            </AlertDialogDescription>
            <div className="flex justify-end gap-3">
              <Button
                variant="outline"
                disabled={busy}
                onClick={() => setConfirm(null)}
              >
                Keep editing
              </Button>
              <Button
                variant="destructive"
                disabled={busy}
                onClick={() =>
                  confirm === "remove" ? void save("remove") : onClose()
                }
              >
                {confirm === "remove" ? "Remove photo" : "Discard photo"}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </>
  )
}
