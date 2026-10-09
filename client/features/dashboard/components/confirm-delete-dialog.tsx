"use client"

import { Button } from "@/components/ui/button"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"

type ConfirmDeleteDialogProps = {
  target: { id: string; name: string } | null
  onCancel: () => void
  onConfirm: () => void
  busy?: boolean
  description?: string
}

export function ConfirmDeleteDialog({
  target,
  onCancel,
  onConfirm,
  busy = false,
  description,
}: ConfirmDeleteDialogProps) {
  return (
    <AlertDialog
      open={Boolean(target)}
      onOpenChange={(open) => {
        if (!open && !busy) onCancel()
      }}
    >
      <AlertDialogPortal>
        <AlertDialogBackdrop />
        <AlertDialogPopup>
          <AlertDialogTitle>Delete this record?</AlertDialogTitle>

          <AlertDialogDescription>
            {description ??
              `“${target?.name}” will be removed from your demo records.`}
          </AlertDialogDescription>

          <div className="flex justify-end gap-2">
            <AlertDialogCancel
              render={
                <Button
                  type="button"
                  variant="outline"
                  disabled={busy}
                  onClick={onCancel}
                />
              }
            >
              Cancel
            </AlertDialogCancel>

            <Button
              type="button"
              variant="destructive"
              disabled={busy}
              onClick={onConfirm}
            >
              {busy ? "Deleting..." : "Delete"}
            </Button>
          </div>
        </AlertDialogPopup>
      </AlertDialogPortal>
    </AlertDialog>
  )
}